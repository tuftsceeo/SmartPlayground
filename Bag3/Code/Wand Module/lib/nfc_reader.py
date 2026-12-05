"""
NFC Reader — Tag scanning and command extraction (Mock Wand)
==============================================================
Ported verbatim from Bag2/Code/lib/nfc_reader.py. Cards carry plain NDEF
text, matching what card_writer.py on the Box actually writes and what
Bag2/Utilities/writetoNFCcards.py has always written. The 4-byte opcode
card scheme was never used on this device and its module is gone from this
lib/; game_tags.py now declares the tag names directly.

Supports two-phase reading: detect tag presence first, then read
data. This lets the caller animate during the slow read phase.

Supported tag types:
  • MIFARE Classic 1K (SAK 0x08 / 0x18)  — auth + block read (sectors 1-2)
  • NTAG / MIFARE Ultralight             — unauthenticated page read (4-19)

Usage:
    # For game code that only needs the text and UID of any tag:
    from nfc_reader import read_ndef_text
    text, uid = read_ndef_text(nfc)

    # For the main command-dispatch loop:
    from nfc_reader import NfcReader
    reader = NfcReader(nfc, commands)
    cmd, uid = reader.read_command(
        on_detect=my_start_fn,
        on_progress=my_frame_fn,
        on_complete=my_done_fn,
    )
"""

import sys
import time
from pn532 import MIFARE_AUTH_A, MIFARE_AUTH_B

COMMON_KEYS = [
    b'\xFF\xFF\xFF\xFF\xFF\xFF',
    b'\xD3\xF7\xD3\xF7\xD3\xF7',
    b'\xA0\xA1\xA2\xA3\xA4\xA5',
    b'\xB0\xB1\xB2\xB3\xB4\xB5',
    b'\x00\x00\x00\x00\x00\x00',
]


# ─────────────────────────────────────────────
# TOP-LEVEL HELPER: read any supported tag type
# ─────────────────────────────────────────────

def read_ndef_text(nfc, timeout=500, resel_timeout=150):
    """
    Tag-type-agnostic NDEF text read. Returns (text, uid_hex) or (None, None).

    Branches on SAK to pick the right low-level protocol:
      • MIFARE Classic (SAK 0x08 / 0x18): auth + block read of sectors 1 & 2
      • NTAG / Ultralight (anything else): unauthenticated read of pages 4-19

    Intended for callers that only need the NDEF text and don't need the
    full NfcReader command-lookup pipeline (i.e. game code looking for
    control tags like "stop" or "color_quest_scan").

    Args:
        nfc:            PN532 instance
        timeout:        initial detect timeout in ms
        resel_timeout:  per-auth-attempt re-select timeout in ms (Classic only)

    Returns:
        (text, uid_hex) if a tag was detected. text may be None if the tag
        was detected but no readable NDEF text was found.
        (None, None) if no tag was detected within `timeout`.
    """
    tag = nfc.read_passive_target(timeout=timeout)
    if tag is None:
        return None, None

    uid_hex = tag['uid_hex']
    sak = tag['sak']
    ndef_data = bytearray()

    try:
        if sak in (0x08, 0x18):
            ndef_data = _read_classic_ndef(nfc, resel_timeout)
        else:
            ndef_data = _read_ntag_ndef(nfc)
    except Exception as e:
        sys.print_exception(e)

    if not ndef_data:
        return None, uid_hex

    text = _decode_ndef_text(ndef_data)
    # Games that read tags here (jumpin, colorquest, ...) still pass a Splat
    # sticker to main.py's hook, as NfcReader.read_command does.
    if on_splat is not None and parse_splat_card(text):
        on_splat(parse_splat_card(text))
    return text, uid_hex


def _read_classic_ndef(nfc, resel_timeout=150):
    """Read NDEF bytes from a MIFARE Classic 1K — sectors 1 & 2, blocks 4-6
    and 8-10. Rotates through COMMON_KEYS and both A/B key types. Re-selects
    the card before each auth attempt because Classic drops state on failure."""
    nd = bytearray()
    for sector in (1, 2):
        fb = sector * 4
        authed = False
        for key in COMMON_KEYS:
            for kt in (MIFARE_AUTH_A, MIFARE_AUTH_B):
                try:
                    resel = nfc.read_passive_target(timeout=resel_timeout)
                except Exception:
                    resel = None
                if resel is None:
                    continue
                try:
                    if nfc.mifare_auth_block(resel['uid'], fb, key, kt):
                        for blk in range(fb, fb + 3):
                            try:
                                nd.extend(nfc.mifare_read_block(blk))
                            except Exception:
                                nd.extend(b'\x00' * 16)
                        authed = True
                        break
                except Exception:
                    continue
            if authed:
                break
        if not authed:
            nd.extend(b'\x00' * 48)
    return nd


def _read_ntag_ndef(nfc):
    """Read NDEF bytes from an NTAG / Ultralight. No auth; pages 4-19 (64 B).
    Enough for NTAG213's user memory and the short NDEF records we use."""
    nd = bytearray()
    for page in range(4, 20):
        try:
            nd.extend(nfc.ntag_read_page(page))
        except Exception:
            break
    return nd


# ─────────────────────────────────────────────
# SLUG VALIDATION
# ─────────────────────────────────────────────
# Kept in lockstep with ChatBroadcast/js/gameName.js slugify()/isValidSlug():
# lowercase, starts with a letter, [a-z0-9_] only, max 16 chars. A slug is a
# MicroPython module name on this device, so anything else is unimportable.

SLUG_MAX = 16


def is_valid_slug(slug):
    if not slug or len(slug) > SLUG_MAX:
        return False
    first = slug[0]
    if not ('a' <= first <= 'z'):
        return False
    for ch in slug:
        if not (('a' <= ch <= 'z') or ('0' <= ch <= '9') or ch == '_'):
            return False
    return True


# ─────────────────────────────────────────────
# PER-HOST IDENTITY ("<prefix>[:<slug>]@<host_id>")
# ─────────────────────────────────────────────
# Several Broadcast hosts (Dial/Box) can be live in one room. A getcode card
# names one by appending "@<id>", the writing host's code_link.HOST_ID. A
# card with no "@<id>" takes whichever host answers first.

HOST_ID_MAX = 8


def is_valid_host_id(host_id):
    if not host_id or len(host_id) > HOST_ID_MAX:
        return False
    for ch in host_id:
        if not (('a' <= ch <= 'z') or ('0' <= ch <= '9')):
            return False
    return True


def split_prefixed(text):
    """("getcode:jumpin@7a3f") -> ("getcode", "jumpin", "7a3f").

    Any part may be "": "getcode" -> ("getcode", "", ""); "getcode@7a3f"
    (host id, no slug) -> ("getcode", "", "7a3f"); "getcode:jumpin" (old
    card, no host id) -> ("getcode", "jumpin", ""). The "@<id>" suffix is
    split off before the ":slug" split, so it applies independently of
    whether a slug is present.
    """
    if not text:
        return "", "", ""
    body, _, host_id = text.partition('@')
    head, colon, slug = body.partition(':')
    if not colon:
        slug = ""
    return head, slug, host_id


# ─────────────────────────────────────────────
# SPLAT CARDS ("splat-<12 hex>")
# ─────────────────────────────────────────────
# Imported ahead of the radio (main.py module scope): no docstring or
# constant here. "splat-AB4200007EB6" -> "AB:42:00:00:7E:B6"; anything else,
# including a ":slug" or "@id" suffix, -> None.

def parse_splat_card(text):
    if not text or len(text) != 18 or text[:6].lower() != "splat-":
        return None
    h = text[6:].upper()
    for ch in h:
        if ch not in "0123456789ABCDEF":
            return None
    return ":".join([h[i:i + 2] for i in range(0, 12, 2)])


# ─────────────────────────────────────────────
# NFC READER CLASS (command dispatch)
# ─────────────────────────────────────────────

# fn(splat address) called when any reader decodes a Splat sticker; main.py
# sets it while a game runs (joint plan section 8, splat_join).
on_splat = None

class NfcReader:
    def __init__(self, nfc, commands, prefixes=()):
        """
        Args:
            nfc: PN532 driver instance
            commands: set of all valid command strings to recognize
            prefixes: command names that may carry a ":<slug>" argument, e.g.
                {"getcode"}. A card reading "getcode:jumping_frogs" is returned
                whole, for the caller to split -- see _match_prefixed().
        """
        self.nfc = nfc
        self.commands = commands
        self.prefixes = prefixes
        self.last_text = None   # decoded text of the last tag, known or not

    def detect_tag(self, timeout=250):
        """
        Quick check for tag presence. Returns (uid_hex, sak) or (None, None).
        Does NOT read NDEF data.
        """
        tag = self.nfc.read_passive_target(timeout=timeout)
        if tag is None:
            return None, None
        return tag['uid_hex'], tag['sak']

    def read_command(self, timeout=250, on_detect=None, on_progress=None, on_complete=None):
        """
        Scan for a tag and try to extract a command string.

        Recognition order:
          1. Exact match against self.commands
          2. "<prefix>:<slug>" where prefix is in self.prefixes
          3. Raw bytes fallback -- ONLY when the NDEF text could not be
             decoded at all. A decoded-but-unknown text returns None rather
             than being substring-matched against a command (that fallback
             used to turn "getcode:jump_in_puddles" into either "getcode" or
             "jump", depending on set iteration order).

        Returns:
            (command, uid_hex) if tag found.
            command is a string from self.commands, or None if unrecognized.
            uid_hex is None if no tag detected.
        """
        # Phase 1: Detect tag presence (fast)
        self.last_text = None
        tag = self.nfc.read_passive_target(timeout=timeout)
        if tag is None:
            return None, None

        sak = tag['sak']
        uid_hex = tag['uid_hex']

        # Notify: tag detected
        if on_detect:
            on_detect(uid_hex, sak)

        # Phase 2: Read NDEF data (slow — animate during this)
        ndef_data = bytearray()
        try:
            if sak in (0x08, 0x18):
                ndef_data = self._read_mifare_classic(tag, on_progress)
            else:
                ndef_data = self._read_ntag(on_progress)
        except Exception as e:
            sys.print_exception(e)

        # ── Decode NDEF text ──
        text = _decode_ndef_text(ndef_data)
        self.last_text = text
        if on_splat is not None and parse_splat_card(text):
            on_splat(parse_splat_card(text))

        # ── Standard command lookup ──
        command = None
        if text:
            if text in self.commands or parse_splat_card(text):
                command = text
            else:
                command = self._match_prefixed(text)
        else:
            # NDEF decode failed outright -- salvage what we can from the raw
            # bytes. Deliberately NOT reached for a decoded-but-unknown text.
            command = self._find_in_raw(ndef_data)

        # Notify: read complete
        if on_complete:
            on_complete(command)

        return command, uid_hex

    # ── MIFARE Classic reading ──

    def _read_mifare_classic(self, tag, on_progress=None):
        ndef_data = bytearray()
        frame = 0
        for sector in (1, 2):
            first_block = sector * 4
            authed = False
            for key in COMMON_KEYS:
                for key_type in [MIFARE_AUTH_A, MIFARE_AUTH_B]:
                    if on_progress:
                        on_progress(frame); frame += 1

                    resel = self.nfc.read_passive_target(timeout=150)
                    if resel is None:
                        continue
                    if self.nfc.mifare_auth_block(resel['uid'], first_block, key, key_type):
                        for blk in range(first_block, first_block + 3):
                            if on_progress:
                                on_progress(frame); frame += 1
                            try:
                                ndef_data.extend(self.nfc.mifare_read_block(blk))
                            except Exception:
                                ndef_data.extend(b'\x00' * 16)
                        authed = True
                        break
                if authed:
                    break
            if not authed:
                ndef_data.extend(b'\x00' * 48)
        return ndef_data

    # ── NTAG / Ultralight reading ──

    def _read_ntag(self, on_progress=None):
        ndef_data = bytearray()
        frame = 0
        for page in range(4, 20):
            if on_progress:
                on_progress(frame); frame += 1
            try:
                ndef_data.extend(self.nfc.ntag_read_page(page))
            except Exception:
                break
        return ndef_data

    # ── Prefixed commands ("<prefix>:<slug>") ──

    def _match_prefixed(self, text):
        """Return the full text for a valid "<prefix>[:<slug>][@<id>]" card,
        else None.

        The slug must be a legal Python identifier because it doubles as the
        module name of a pulled game (/games/<slug>.py, imported by name in
        main.py). The host id, when present, is validated the same way
        (see is_valid_host_id()) -- either rejecting anything else here
        keeps a malformed card from ever reaching the filesystem or __import__.

        A bare prefix with neither part ("getcode") is not matched here --
        read_command()'s direct membership check against self.commands
        already handles it.
        """
        if not text:
            return None
        if ':' not in text and '@' not in text:
            return None
        head, slug, host_id = split_prefixed(text)
        if head not in self.prefixes:
            return None
        if slug and not is_valid_slug(slug):
            return None
        if host_id and not is_valid_host_id(host_id):
            return None
        return text

    # ── Raw bytes fallback ──

    def _find_in_raw(self, data):
        if not data:
            return None
        try:
            raw_str = bytes(data).decode('ascii', 'replace').lower()
        except Exception:
            return None

        for cmd in self.commands:
            if cmd in raw_str:
                return cmd
        return None


# ─────────────────────────────────────────────
# NDEF TEXT DECODE (module-level)
# ─────────────────────────────────────────────

def _decode_ndef_text(data):
    """Parse NDEF TLV data and extract text or URI payload as lowercase string."""
    if not data or len(data) < 4:
        return None
    i = 0
    while i < len(data):
        t = data[i]
        if t == 0x00:
            i += 1; continue
        if t == 0xFE:
            break
        if t == 0x03:
            if i + 1 >= len(data): break
            length = data[i + 1]
            off = i + 2
            if length == 0xFF:
                if i + 3 >= len(data): break
                length = (data[i + 2] << 8) | data[i + 3]
                off = i + 4
            ndef = data[off:off + length]
            if len(ndef) > 3:
                flags = ndef[0]; type_len = ndef[1]
                sr = flags & 0x10
                if sr:
                    pl = ndef[2]; ho = 3
                else:
                    if len(ndef) < 6: break
                    pl = (ndef[2] << 24) | (ndef[3] << 16) | (ndef[4] << 8) | ndef[5]
                    ho = 6
                rec_type = ndef[ho:ho + type_len]
                payload = ndef[ho + type_len:ho + type_len + pl]
                if bytes(rec_type) == b'T' and len(payload) > 1:
                    lang_len = payload[0] & 0x3F
                    return bytes(payload[1 + lang_len:]).decode('utf-8', 'replace').strip().lower()
                elif bytes(rec_type) == b'U' and len(payload) > 1:
                    prefixes = [
                        "", "http://www.", "https://www.", "http://",
                        "https://", "tel:", "mailto:",
                    ]
                    pre = prefixes[payload[0]] if payload[0] < len(prefixes) else ""
                    return (pre + bytes(payload[1:]).decode('utf-8', 'replace')).strip().lower()
            break
        else:
            if i + 1 < len(data):
                i += 2 + data[i + 1]
            else:
                break

    return None


# Backward-compatible alias for code that imported the opcode-era name.
read_tag_command = read_ndef_text
