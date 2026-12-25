"""
bbox_server.py — JSON serial dispatcher + NFC card flow + TCP server poll.

One user-facing state: the tag menus. The invariant this file holds:

    at most one of {radio, NFC RF field} is energized at any instant.

    WRITE  A game on flash.  IDLE  None.  In both, ESP-NOW serves
           (code_link.py) whenever the reader field is off; the radio goes
           down only while a card is being scanned or written (W_SCAN).

There is deliberately no RECEIVING mode: the app pushes code over the raw
REPL, which interrupts this program and soft-resets the board
(ChatBroadcast's boxFirmwareInstaller.pushPayload), so an upload is not a
state this firmware is ever in. It comes back from that reset, finds a game
on flash, and starts in WRITE.

See serial_protocol_notes.md for connection/identify/recovery rules, and
design/phase-a-box-power-modes.plan.md for the state diagram.
"""

import gc
import time
import machine
import os

import reset_log
from buttons import Buttons
from json_link import JsonLink
from code_link import CodeLink, HOST_ID, GAMES_DIR, ACTIVE_PATH, prewarm
from card_writer import NfcWriter, existing_text, write_text
from bbox_ui import BboxUI

VERSION = "0.1.0"
HEARTBEAT_MS = 5000
# Seconds of countdown before the firmware takes the board, so a Ctrl-C
# can land and leave you at the REPL. ZERO by default: Ctrl-C is never
# disabled here (json_link.py leaves micropython.kbd_intr() at its
# default), so it lands whenever the board is running Python -- the
# countdown buys nothing. Set it on a test rig whose REPL is hard to
# catch; that is the only thing it is for.
GRACE_S = 0

# Grove HY2.0-4P on StickS3, sda=9/scl=10 (same pins as the PN532 it
# replaces). Reader chip is the WS1850S (addr 0x28, MFRC522-register-
# compatible) instead of the PN532 (addr 0x24) -- the PN532's ~150 mA
# read/write burst coincided with the SoftAP's own power spikes; the
# WS1850S bursts at ~30 mA. See card_writer.py / ws1850s.py.
I2C_SDA = 9
I2C_SCL = 10
NFC_ADDR = 0x28
I2C_FREQ = 100_000

INDEX_PATH = GAMES_DIR + '/index.json'

# Legacy single-game tags — replaced at boot by _rebuild_entries() from the
# games index. Kept as a fallback if the index is empty.
TAG_LIST = ("getcode", "jumpin")

# PEER: BBoxFirmware/bbox_server.py, BDialFirmware/bdial_server.py.
# Every non-wand ROLE_FILES suffix (in code_sender.py) goes here too,
# so _boot_scan_games() never enrols another device's staged file.
STAGING_SUFFIXES = ('_icon.py', '_splat.py')
BACK_ENTRY = "< back"

# Writable no matter which games are loaded. "stop" exits any running game;
# "battery" asks the wand to report its charge; "claim" is written as
# claim@<HOST_ID> (_card_text) and assigns a device to this controller. These are plain NDEF card
# text, like every other entry -- card_writer.py does not use opcodes.
UTILITY_TAGS = ("stop", "battery", "claim")
UTILITY_GROUP = "Utilities"

# Not a write target -- a sentinel _scan_step() special-cases before it is
# ever treated as NDEF text. Lets a teacher check what's already on a card
# without writing anything to it, and read several cards back to back (see
# the SCAN sub-state note above) rather than one-at-a-time. Lives in the
# utility group alongside the real write tags so it shows up in the same
# menu.
READ_ENTRY = "Read Card"

# Also a sentinel, not card text. Label Splat: ESP-NOW off, BLE listen for
# the one Splat next to the Box (splat_label.py, imported on first use),
# BLE off, then write "splat-<MAC>" onto the sticker tapped. Loops until
# BtnB; a Splat already labelled is written again.
SPLAT_ENTRY = "Label Splat"

# The radio serves whenever the reader field is off (_serve), in WRITE and
# IDLE; it goes down only while scanning or writing a card.
SHARE_RETRY_MS = 2000        # wait after a failed CodeLink.radio_on()
# Radio TX power. Full power resets the Box on USB mid-transfer (PWRON);
# wands are held next to it.
TX_POWER_DBM = 8

MODE_IDLE = "IDLE"
MODE_WRITE = "WRITE"

# WRITE-mode sub-states. BtnA acts, BtnB scrolls or backs out; no holds.
#   MENU      list of groups   A = open (or serve on DONE)  B = next
#   GROUP     one group's tags A = scan (or back)           B = next
#   SCAN      RF field on      A = -                        B = group
#
# SCAN also covers the Utilities -> Read Card entry (READ_ENTRY above),
# a read-only "NFC Reader" utility -- see _scan_step()'s READ_ENTRY branch
# and bbox_ui.paint_reader(). It never triggers a write result screen: each
# card read just repaints the same SCAN screen in place, so a teacher can
# read several cards back to back without re-entering the menu between
# them. BtnB still exits it to GROUP like any other scan.
#
# No overwrite confirmation: a card holding different text is overwritten
# the same as a blank one (_scan_step()). A teacher who wants to check a
# card before writing uses the read utility for that, rather than this
# menu prompting on every write.
#
# The menu is two-level because a single game can contribute a dozen tags
# (melody alone has eleven) and BtnB only moves forward.
#
# A write result (success/already/failure) is not its own sub-state -- the
# result screen is painted, held on screen for a fixed delay below, and
# then _write_card()/_scan_step() transition on their own (success/already
# back to GROUP, failure back into a fresh SCAN of the same target). A
# "press any button" SPLASH state used to sit between the result and that
# transition; testing showed the extra press was a nuisance given the
# screen+beep already say what happened, so it was removed -- these are
# the only holds left standing in for it.
RESULT_HOLD_OK_MS = 1000
RESULT_HOLD_FAIL_MS = 500
W_MENU = "menu"
W_GROUP = "group"
W_SCAN = "scan"


# Chatty tracing (button presses, state transitions, antenna toggles).
# Off by default. Failures, card events and write outcomes are NOT gated by
# this -- they always print.
VERBOSE = False


def _log(msg):
    if reset_log.LOG_ENABLED:
        print("# [box] %s" % msg)


def _dbg(msg):
    if VERBOSE:
        print("# [box] %s" % msg)


def _card_text(label):
    """Card bytes for a menu row. getcode rows carry this host's id, so a
    wand or icon display can pin to this exact host instead of whichever
    host answers first. Only getcode rows: a bare "<slug>"/"stop"/
    "battery" card is not host-specific and must keep working on any host
    exactly as it read before this change. Called only where a card is
    actually written (_write_card()), never where the menu/group rows
    themselves are built (_rebuild_entries()), so the on-screen label a
    teacher picks stays "getcode:<slug>" and only the written bytes gain
    the suffix.
    """
    if label == 'claim':        # claim@<HOST_ID>: devices that read it join this controller
        return label + '@' + HOST_ID
    if label == 'getcode' or label.startswith('getcode:'):
        return label + '@' + HOST_ID
    return label


def _boot_grace(ui):
    # The booting screen is painted either way -- it is what the teacher sees
    # while the rest of boot runs, not part of the countdown.
    ui.paint_booting()
    if GRACE_S <= 0:
        return
    print("# booting -- Ctrl-C within %ds to stay at the REPL" % GRACE_S)
    for remaining in range(GRACE_S, 0, -1):
        print("# %d..." % remaining)
        time.sleep_ms(1000)


class BboxServer:
    def __init__(self, debug=False):
        self.ui = BboxUI()
        self.link = JsonLink(self.dispatch, debug=debug)
        self.code = CodeLink(tx_power=TX_POWER_DBM)
        self.nfc = None
        self.running = True
        self.linked = True

        self._mode = MODE_IDLE
        self._nfc_ok = False  # real _init_nfc() result -- reported in identity
        self._nfc_field_on = False
        self._nfc_fail_count = 0  # consecutive detect_tag errors -- see _scan_step
        self._write_state = W_MENU  # WRITE sub-state; see W_* above
        self._reader_last_uid = None  # debounce for READ_ENTRY; see _scan_step()
        self._splat_mac = None  # SPLAT_ENTRY: Splat heard, waiting for its sticker
        self._share_retry_at = 0

        # (title, [tag, ...]) per game, then the utility group. Top-level
        # rows are these titles plus DONE; _group_cursor indexes into the
        # open group's tags, which are followed by a "< back" row.
        self._groups = [(UTILITY_GROUP, list(UTILITY_TAGS) + [READ_ENTRY, SPLAT_ENTRY])]
        self._entries = [UTILITY_GROUP]
        self._cursor = 0
        self._group_cursor = 0
        # entry label -> cumulative successful writes, seeded from
        # stats_log at boot by _load_stats() and incremented in memory.
        self._written = {}
        # slug -> wands that pulled it since boot. A new game arrives by a
        # reset (module docstring), so this restarts with each code update.
        self._pulls = {}
        self._index = {}  # slug -> {name, added}
        self._active = None

        self.fleet = None       # fleet.Fleet, built on the first fleet.* cmd
        self._buttons = Buttons()
        self._b1_was_down = False  # for deriving a press edge

        self.handlers = {
            "identify": self.do_identify,
            "info": self.do_info,
            "mode": self.do_mode,
            "repl": self.do_repl,
            "arm": self.do_arm,
            "disarm": self.do_disarm,
            "fleet.scan": self.do_fleet_scan,
            "fleet.find": self.do_fleet_find,
            "fleet.set": self.do_fleet_set,
            "fleet.start": self.do_fleet_start,
            "fleet.stop": self.do_fleet_stop,
            "fleet.distribute": self.do_fleet_distribute,
            "fleet.cancel": self.do_fleet_cancel,
            "card.exit": self.do_card_exit,
            "reboot": self.do_reboot,
            "games.list": self.do_games_list,
            "games.select": self.do_games_select,
            "games.delete": self.do_games_delete,
            "games.clear": self.do_games_clear,
            "stats.get": self.do_stats_get,
            "stats.reset": self.do_stats_reset,
            "tags.games": self.do_tags,
            "tags.write": self.do_tags,
            "tags.cancel": self.do_tags,
        }
        self._tags = None       # tag_cmds.TagCmds, built on the first tags.* cmd
        self._remote = None     # the TagCmds while an app tags.write is open

    # ─────────────────────────────────────────────
    # HARDWARE INIT
    # ─────────────────────────────────────────────

    def _init_nfc(self):
        i2c = machine.SoftI2C(
            sda=machine.Pin(I2C_SDA), scl=machine.Pin(I2C_SCL), freq=I2C_FREQ)
        self.nfc = NfcWriter(i2c, NFC_ADDR)
        self.nfc.init()
        # WS1850S.__init__ leaves the antenna on; idle until B1 says otherwise.
        self.nfc.antenna_off()
        self._nfc_field_on = False

    # ─────────────────────────────────────────────
    # BUTTONS
    # ─────────────────────────────────────────────
    # B1 = BtnA (front button), B2 = BtnB (side button) -- see buttons.py.
    # No fallback path: if the buttons are broken, that must be visible as
    # a crash or a print, not as a silently-degraded input mode.

    def _b1_held_ms(self):
        return self._buttons.b1_held_ms()

    def _b1_press_edge(self):
        """Rising edge on B1, derived here so buttons.py stays as reviewed."""
        down = self._buttons.b1_down()
        edge = down and not self._b1_was_down
        self._b1_was_down = down
        return edge

    # ─────────────────────────────────────────────
    # MODES
    # ─────────────────────────────────────────────

    def _set_mode(self, new_mode, announce=True):
        """IDLE <-> WRITE. Leaving WRITE drops the field; the radio is
        left to _serve(), which runs in both modes."""
        if new_mode == self._mode:
            return
        old = self._mode
        if old == MODE_WRITE:
            self._nfc_field(False)
            self._clear_reader()
        self._mode = new_mode
        reset_log.note_mode(new_mode)
        self._buttons.clear()
        self._b1_was_down = self._buttons.b1_down()
        self._write_state = W_MENU
        self._nfc_fail_count = 0
        print("# mode %s -> %s" % (old, new_mode))
        self._emit_mode()
        self._repaint()

    def _mode_payload(self, rid=None):
        """JSON for mode event / cmd reply."""
        return {
            "type": "mode",
            "id": rid,
            "mode": self._mode,
            "games": len(self._index),
            "active": self._active,
            "ssid": None,
        }

    def _emit_mode(self, rid=None):
        self.link.send(self._mode_payload(rid))

    def _repaint(self):
        # The menu shows in both modes: Utilities and the built-in games
        # need no loaded game. The mode still reports to the app unchanged.
        if self._write_state == W_GROUP:
            group = self._current_group()
            self.ui.paint_tag_group(
                group[0] if group else "", self._group_rows(),
                self._group_cursor, self._written,
                read_only=(self._current_entry() == READ_ENTRY))
        else:
            self.ui.paint_tag_list(self._entries, self._cursor,
                                  self._pulls.get(self._active, 0))

    # tags.* -- the app's Make-tags walkthrough; tag_cmds.py has the steps.
    def do_tags(self, cmd, rid):
        if self._tags is None:
            from tag_cmds import TagCmds
            self._tags = TagCmds(self)
        self._tags.handle(cmd, rid)

    def _tag_event(self, state, why=None, end=True):
        r = self._remote
        if r is not None:
            if end:
                self._remote = None
            r.event(state, why)

    def _current_entry(self):
        """The label the write path acts on.

        Every state except W_MENU is reached from inside a group, and they all
        act on the selected tag -- _to_scan() paints it, _scan_step() compares
        the card against it, _write_card() writes it -- so only the top-level
        menu resolves to a group title.
        """
        if self._remote is not None and self._write_state == W_SCAN:
            return self._remote.entry
        if self._write_state != W_MENU:
            rows = self._group_rows()
            if self._group_cursor < len(rows):
                return rows[self._group_cursor]
            return BACK_ENTRY
        return self._entries[self._cursor]

    # ─────────────────────────────────────────────
    # JSON API
    # ─────────────────────────────────────────────

    def dispatch(self, cmd):
        name = cmd.get("cmd")
        rid = cmd.get("id")
        handler = self.handlers.get(name)
        if handler is None:
            self.link.send({"type": "error", "id": rid, "code": "unknown_cmd", "cmd": name})
            return
        handler(cmd, rid)

    def _identity_payload(self, rid=None):
        """Who and what this device is -- NOT a status report and NOT a
        connection handshake.

        Every field here is fixed for the life of a boot: device kind,
        firmware version, screen size, and whether the reader initialized.
        Live status (memory, mode, radio, counters) belongs to `info` and
        `mode`; do not add changing values here.

        The host must never treat this as the signal that a link is up --
        `heartbeat` is what proves the box is alive, because this is only
        volunteered once per boot and a host that connects afterwards will
        never see it. See do_identify() for the request form.
        """
        return {
            "type": "identity", "id": rid,
            "device": "broadcast_box", "version": VERSION,
            # Report what _init_nfc() actually did. This used to be a hard
            # True even when init raised ETIMEDOUT, so the app was told a
            # reader was present when it was not (known_issue.md).
            "w": 240, "h": 135, "nfc": self._nfc_ok,
            # Fixed for the life of the boot (see code_link.HOST_ID).
            "host_id": HOST_ID,
            # fleet.scan/find/distribute/cancel (S12); the app shows
            # Distribute for a Box only when this is present.
            "fleet": 1,
            # What this firmware can do that older ones cannot; names are in
            # docs_and_design/2026-12-24-parallel/hub-firmware.md.
            "features": ["start_stop", "replace_map", "no_wand_games"],
        }

    def _send_identity(self, rid=None):
        self.link.send(self._identity_payload(rid))

    def do_identify(self, cmd, rid):
        """Answer {"cmd":"identify"} with this boot's identity payload.

        Safe to call at any time and as often as the host likes: it reads
        no hardware and changes no state.
        """
        self._send_identity(rid)

    def do_mode(self, cmd, rid):
        self._emit_mode(rid)

    def do_info(self, cmd, rid):
        self.link.send({
            "type": "info", "id": rid,
            "version": VERSION, "mem": gc.mem_free(),
            "radio": self.code.is_on, "linked": self.linked,
            "payload_ready": self._payload_ready(),
            "written": sum(self._written.values()), "up": time.ticks_ms(),
        })

    def do_repl(self, cmd, rid):
        self.link.send({"type": "bye", "id": rid, "reboot": "soft"})
        self.running = False

    def do_reboot(self, cmd, rid):
        hard = bool(cmd.get("hard"))
        self.link.send({"type": "bye", "id": rid, "reboot": "hard" if hard else "soft"})
        self.running = False
        if hard:
            machine.reset()

    def do_games_list(self, cmd, rid):
        lst = []
        for slug, meta in self._index.items():
            path = GAMES_DIR + '/' + slug + '.py'
            try:
                nbytes = os.stat(path)[6]
            except OSError:
                nbytes = 0
            lst.append({
                "slug": slug,
                "name": meta.get("name", slug),
                "bytes": nbytes,
                "pulls": self._pulls.get(slug, 0),
                # From <slug>.tags.json. The app shows this as the game's
                # expected-card list, so a box holding a game the laptop
                # never sent still reports the right tags.
                "tags": meta.get("tags") or [],
            })
        self.link.send({
            "type": "games", "id": rid,
            "list": lst, "active": self._active,
        })

    def do_games_select(self, cmd, rid):
        slug = cmd.get("slug")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug",
                             "msg": "no such game"})
            return
        self._set_active(slug)
        self.code.set_game(slug)
        self.link.send({"type": "ok", "id": rid, "cmd": "games.select", "active": slug})
        self._emit_mode()

    def do_games_delete(self, cmd, rid):
        slug = cmd.get("slug")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        for suf in ('', '_icon', '_splat'):
            for ext in ('.py', '.tags.json'):
                try:
                    os.remove(GAMES_DIR + '/' + slug + suf + ext)
                except OSError:
                    pass
        try:
            del self._index[slug]
        except KeyError:
            pass
        self._save_index()
        if self._active == slug:
            self._active = None
            self._pick_active_fallback()
        self._rebuild_entries()
        self.link.send({"type": "ok", "id": rid, "cmd": "games.delete", "slug": slug})
        # Drop to IDLE if nothing left; otherwise stay / re-emit mode.
        if not self._index:
            self._set_mode(MODE_IDLE)
        else:
            self._emit_mode()
            if self._mode == MODE_IDLE:
                self._set_mode(MODE_WRITE)

    def do_games_clear(self, cmd, rid):
        try:
            for name in os.listdir(GAMES_DIR):
                if name.endswith('.py') or name.endswith('.tags.json'):
                    try:
                        os.remove(GAMES_DIR + '/' + name)
                    except OSError:
                        pass
        except OSError:
            pass
        self._index = {}
        self._active = None
        self._save_index()
        self._write_active('')
        self._rebuild_entries()
        self.link.send({"type": "ok", "id": rid, "cmd": "games.clear"})
        self._set_mode(MODE_IDLE)

    def do_stats_get(self, cmd, rid):
        try:
            import stats_log
            agg = stats_log.aggregate()
        except Exception as e:
            agg = {"pulls": {}, "writes": {}, "since": 0}
            print("# stats.get failed: %s" % str(e))
        self.link.send({
            "type": "stats", "id": rid,
            "pulls": agg.get("pulls") or {},
            "writes": agg.get("writes") or {},
            "since": agg.get("since") or 0,
        })

    def do_stats_reset(self, cmd, rid):
        try:
            import stats_log
            stats_log.reset()
        except Exception as e:
            self.link.send({"type": "error", "id": rid, "code": "stats_reset_failed",
                             "msg": str(e)})
            return
        self._written = {}
        self._pulls = {}
        self._repaint()
        self.link.send({"type": "ok", "id": rid, "cmd": "stats.reset"})

    def _payload_ready(self):
        return len(self._index) > 0

    # ─────────────────────────────────────────────
    # GAME LIBRARY (boot-scan + index)
    # ─────────────────────────────────────────────

    def _ensure_games_dir(self):
        try:
            os.mkdir(GAMES_DIR)
        except OSError:
            pass

    def _load_index(self):
        try:
            import json
            with open(INDEX_PATH, 'r') as f:
                data = json.loads(f.read() or '{}')
            if isinstance(data, dict):
                self._index = data
            else:
                self._index = {}
        except Exception:
            self._index = {}

    def _save_index(self):
        try:
            import json
            self._ensure_games_dir()
            with open(INDEX_PATH, 'w') as f:
                f.write(json.dumps(self._index))
        except Exception as e:
            print("# save index failed: %s" % str(e))

    def _read_active(self):
        try:
            with open(ACTIVE_PATH, 'r') as f:
                return f.read().strip()
        except OSError:
            return ''

    def _write_active(self, slug):
        try:
            with open(ACTIVE_PATH, 'w') as f:
                f.write(slug or '')
        except Exception as e:
            print("# write active failed: %s" % str(e))

    def _set_active(self, slug):
        self._active = slug
        self._write_active(slug or '')

    def _read_tags(self, slug):
        """Tags the game needs, from /flash/games/<slug>.tags.json.

        Written by ChatBroadcast in the same REPL session as the .py. A game
        pushed by other means has no sidecar and simply contributes no extra
        tags -- but a file that exists and will not parse is a real fault and
        says so, because the symptom otherwise is a menu quietly missing the
        cards the game cannot run without.
        """
        f = None
        for suf in ('', '_icon', '_splat'):
            try:
                f = open(GAMES_DIR + '/' + slug + suf + '.tags.json', 'r')
                break
            except OSError:
                pass
        if f is None:
            return []
        try:
            import json
            data = json.loads(f.read() or '[]')
        except Exception as e:
            print("# tags for %s unreadable: %s" % (slug, str(e)))
            return []
        finally:
            f.close()
        if not isinstance(data, list):
            print("# tags for %s: expected a list, got %s" % (slug, type(data)))
            return []
        return [t for t in data if isinstance(t, str) and t]

    def _pretty_from_slug(self, slug):
        parts = slug.replace('_', '-').split('-')
        return ' '.join(p[:1].upper() + p[1:] for p in parts if p)

    def _load_stats(self):
        """Seed the on-screen counters from the persistent stats log.

        The screen used to show per-session counts, which reset to zero on
        every reboot -- a teacher who power-cycled the Box saw "(0)" next to
        a tag they had already written a dozen of, and "pickups: 0" on a box
        that had served all morning. stats_log is the durable record.

        Read once here and incremented in memory afterwards, so a repaint
        (which happens on every cursor move) never touches flash.
        """
        try:
            import stats_log
            agg = stats_log.aggregate()
            self._written = agg.get('writes', {})
        except Exception as e:
            # Counters are cosmetic; a corrupt log must not stop the boot.
            print("# stats load failed: %s" % str(e))
            self._written = {}

    def _boot_scan_games(self):
        """Merge /flash/games/*.py into index.json; pick active.

        New-this-boot files (not in previous index) become active; if several,
        latest mtime wins. Otherwise keep active.txt if still present.

        A name ending in a staging suffix (STAGING_SUFFIXES below) is another
        device's game, staged under the suffix ROLE_FILES uses to pick it
        out for that device's pull (see code_sender.py). It is listed under
        its base slug, so a game with no wand file (icon/splat only) still
        gets a menu entry.
        """
        self._ensure_games_dir()
        self._load_index()
        prev = dict(self._index)

        files = []
        try:
            names = os.listdir(GAMES_DIR)
        except OSError:
            names = []
        seen = set()
        for name in names:
            if not name.endswith('.py'):
                continue
            slug = name[:-3]
            for suf in STAGING_SUFFIXES:
                if name.endswith(suf):
                    slug = name[:-len(suf)]
            if slug in seen:
                continue
            path = GAMES_DIR + '/' + name
            try:
                st = os.stat(path)
                size = st[6]
                mtime = st[8] if len(st) > 8 else 0
            except OSError:
                continue
            if size <= 0:
                continue
            seen.add(slug)
            files.append((slug, path, mtime))

        new_slugs = []
        next_index = {}
        for slug, path, mtime in files:
            if slug in prev:
                next_index[slug] = prev[slug]
            else:
                next_index[slug] = {
                    "name": self._pretty_from_slug(slug),
                    "added": time.ticks_ms(),
                }
                new_slugs.append((slug, mtime))
            # Re-read every boot: a re-sent game overwrites its sidecar
            # without changing the index entry.
            next_index[slug]["tags"] = self._read_tags(slug)

        self._index = next_index
        self._save_index()

        if new_slugs:
            new_slugs.sort(key=lambda x: x[1], reverse=True)
            self._set_active(new_slugs[0][0])
        else:
            want = self._read_active()
            if want and want in self._index:
                self._active = want
            else:
                self._pick_active_fallback()

        if self._active:
            self.code.set_game(self._active)
        self._rebuild_entries()
        print("# games: %d active=%s" % (len(self._index), self._active))

    def _pick_active_fallback(self):
        if not self._index:
            self._set_active(None)
            return
        # First remaining slug (stable-ish dict order on MicroPython).
        for slug in self._index:
            self._set_active(slug)
            self.code.set_game(slug)
            return

    def _rebuild_entries(self):
        """Group the writable tags: one group per game, then the utilities.

        A game's group is its two pickup tags -- getcode:<slug> pulls the code,
        a bare <slug> plays the copy already on the wand -- followed by the
        tags the game itself needs, as pushed alongside it in <slug>.tags.json.
        The utility group is always present, so "stop" can be written even
        with no games loaded. Top-level rows are the group titles plus DONE.
        """
        groups = []
        for slug in self._index:
            tags = ["getcode:" + slug, slug]
            for t in (self._index[slug].get("tags") or ()):
                if t and t not in tags:
                    tags.append(t)
            groups.append((self._index[slug].get("name") or slug, tags))
        if not groups:
            groups.append(("Games", list(TAG_LIST)))
        slugs = list(self._index) or [None]     # None: the "Games" placeholder
        import builtin_games    # wand built-ins: Play + their cards, no Code
        for slug, name, tags in builtin_games.GAMES:
            if slug not in self._index:
                slugs.append(slug)
                groups.append((name, [slug] + list(tags)))
        groups.append((UTILITY_GROUP, list(UTILITY_TAGS) + [READ_ENTRY, SPLAT_ENTRY]))

        self._groups = groups
        self._group_slugs = slugs   # tag_cmds: slug of each game group, in order
        self._entries = [title for title, _ in groups]
        self._cursor = 0
        self._group_cursor = 0

        # Drop written counts for labels no longer on any group.
        live = set()
        for _, tags in groups:
            for t in tags:
                live.add(t)
        keep = {}
        for k, v in self._written.items():
            if k in live:
                keep[k] = v
        self._written = keep

    def _current_group(self):
        """(title, tags) of the group the cursor is on, or None on DONE."""
        if self._cursor < len(self._groups):
            return self._groups[self._cursor]
        return None

    def _group_rows(self):
        """The open group's tags plus the trailing "< back" row."""
        group = self._current_group()
        tags = list(group[1]) if group else []
        tags.append(BACK_ENTRY)
        return tags

    # ─────────────────────────────────────────────
    # WRITE MODE
    # ─────────────────────────────────────────────

    def _nfc_field(self, on):
        """Energize/de-energize the reader, tracking state to avoid redundant
        I2C writes on every loop iteration."""
        if self.nfc is None or on == self._nfc_field_on:
            return
        # Power rule: the radio is off before the field comes on.
        if on and self.code.is_on:
            self._fleet_cancel("radio_off")
            self.code.radio_off()
        self._nfc_field_on = on
        try:
            if on:
                self.nfc.antenna_on()
            else:
                self.nfc.antenna_off()
                # A MIFARE auth latches MFCrypto1On; clear it with the field.
                self.nfc.stop_crypto1()
            _dbg("field -> %s (chip reports ant=%s crypto=%s)"
                 % ("ON" if on else "off", self.nfc.antenna_is_on(),
                    self.nfc.crypto_on()))
        except Exception as e:
            print("# NFC antenna %s FAILED: %s" % ("on" if on else "off", str(e)))

    def _serve(self):
        """Radio up whenever the reader field is off, game or not (with no
        game, wands that ask are told so). Called every loop, both modes."""
        if self.code.is_on:
            self.code.poll(on_event=self._on_menu_share_event,
                           on_msg=self._on_fleet_msg)
            ref = self.code.sender.last_refused
            if ref is not None:
                self.code.sender.last_refused = None
                if self.fleet is not None:
                    self.fleet.on_refused(*ref)
            if self.fleet is not None:
                self.fleet.step()
            return
        # Power rule: never bring the radio up while the field is on or a
        # scan is in progress.
        if (self._nfc_field_on or self._write_state == W_SCAN
                or time.ticks_diff(self._share_retry_at, time.ticks_ms()) > 0):
            return
        if self._active:
            self.code.set_game(self._active)
        if not self.code.radio_on():
            print("# share: CodeLink.radio_on() failed")
            self._share_retry_at = time.ticks_add(time.ticks_ms(), SHARE_RETRY_MS)

    def _on_menu_share_event(self, event):
        if event in ('ok', 'fail'):
            self._emit_pull()
        r = self.code.last_result
        if event in ('ok', 'fail') and r is not None and self.fleet is not None:
            self.fleet.on_pull(r)
        if event == 'ok' and r is not None and r.get("hub", "wand") == "wand":
            slug = r.get("slug")
            self._pulls[slug] = self._pulls.get(slug, 0) + 1
            if self._write_state == W_MENU and slug == self._active:
                self._repaint()

    # ─────────────────────────────────────────────
    # FLEET (status scan, find, distribute) -- fleet.py, as on the Dial.
    # The Box only relays; ChatBroadcast holds the device list and picker.
    # ─────────────────────────────────────────────

    def _on_fleet_msg(self, data, mac):
        if self.fleet is not None:
            self.fleet.on_msg(data, mac)

    def _fleet_cancel(self, why):
        if self.fleet is not None:
            self.fleet.cancel(why)

    def _fleet_ready(self, rid):
        """The Fleet when the radio is up, else an error reply and None."""
        if not self.code.is_on:
            self.link.send({"type": "error", "id": rid, "code": "not_serving",
                            "msg": "radio is off: the Box is reading or writing a card"})
            return None
        if self.fleet is None:
            from fleet import Fleet
            self.fleet = Fleet(self.link, self.ui)
        return self.fleet

    # Leave a card screen for the menu, as BtnB then "< back" would,
    # and bring the radio back so a retried fleet.* is served. The field
    # goes off in _to_menu() before _serve() raises the radio.
    def do_card_exit(self, cmd, rid):
        if self._write_state == W_SCAN:
            self._tag_event("failed", "cancelled")
        if self._write_state != W_MENU:
            self._to_menu()
        self._serve()
        self.link.send({"type": "ok", "id": rid, "cmd": "card.exit",
                        "radio": self.code.is_on})

    def do_fleet_scan(self, cmd, rid):
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        fl.scan(self.code.mgr)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.scan"})

    def do_fleet_find(self, cmd, rid):
        mac = cmd.get("mac")
        if not mac:
            self.link.send({"type": "error", "id": rid, "code": "no_mac"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        fl.find(self.code.mgr, mac)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.find", "mac": mac})

    def do_fleet_distribute(self, cmd, rid):
        slug = cmd.get("slug")
        macs = cmd.get("macs")
        if not slug or slug not in self._index:
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        if fl.busy:
            self.link.send({"type": "error", "id": rid, "code": "busy"})
            return
        if len(slug) > fl.SLUG_MAX:     # a wand would refuse it and time out
            self.link.send({"type": "error", "id": rid, "code": "slug_too_long",
                            "msg": "game name over %d letters" % fl.SLUG_MAX})
            return
        replace = cmd.get("replace")
        if not (isinstance(replace, (str, dict)) and replace):
            replace = None      # str: one game for all; dict: {mac: game}
        fl.distribute(self.code.mgr, slug, macs, replace)
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.distribute",
                        "slug": slug, "total": len(macs)})

    def do_arm(self, cmd, rid):
        """No-op kept for older hosts: the radio serves by default."""
        self.link.send({"type": "ok", "id": rid, "cmd": "arm", "ssid": None,
                        "armed": self.code.is_on})

    def do_disarm(self, cmd, rid):
        """No-op kept for older hosts: sharing is not user-controlled."""
        self.link.send({"type": "ok", "id": rid, "cmd": "disarm"})

    def do_fleet_set(self, cmd, rid):
        mac = cmd.get("mac")
        fields = {}
        for k in ("nk", "sh", "co"):    # empty string clears on the device
            if isinstance(cmd.get(k), str):
                fields[k] = cmd[k][:16 if k == "sh" else 12]
        if cmd.get("gm") is not None:   # Paper remote's start buttons
            fields["gm"] = cmd["gm"]
        if not mac or not fields:
            self.link.send({"type": "error", "id": rid, "code": "no_mac" if not mac else "no_fields"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        why = fl.bad_fields(fields)
        if why:
            self.link.send({"type": "error", "id": rid, "code": "bad_gm", "msg": why})
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.set", "mac": mac,
                        "acked": fl.set(self.code.mgr, mac, fields)})

    def do_fleet_start(self, cmd, rid):
        slug = cmd.get("slug")
        macs = cmd.get("macs")
        if not slug or not isinstance(slug, str):
            self.link.send({"type": "error", "id": rid, "code": "unknown_slug"})
            return
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.start", "slug": slug,
                        "total": len(macs), "acked": fl.start(self.code.mgr, slug, macs)})

    def do_fleet_stop(self, cmd, rid):
        macs = cmd.get("macs")
        if not isinstance(macs, list) or not macs:
            self.link.send({"type": "error", "id": rid, "code": "no_macs"})
            return
        fl = self._fleet_ready(rid)
        if fl is None:
            return
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.stop",
                        "total": len(macs), "acked": fl.stop(self.code.mgr, macs)})

    def do_fleet_cancel(self, cmd, rid):
        self._fleet_cancel("cancelled")
        self.link.send({"type": "ok", "id": rid, "cmd": "fleet.cancel"})

    def _emit_pull(self):
        r = self.code.last_result
        if r is None:
            return
        path = r["path"] or ""
        self.link.send({"type": "pull", "id": None,
                        "slug": r.get("slug") or (path.rsplit("/", 1)[-1][:-3] if path else None),
                        "role": r.get("hub") or "wand", "wand": r["mac"], "ok": r["ok"],
                        "ms": r["ms"], "why": r["why"] or None})

    def _clear_reader(self):
        self._reader_last_uid = None

    # ─────────────────────────────────────────────
    # WRITE MODE — sub-state machine
    # ─────────────────────────────────────────────

    def _to_menu(self):
        _dbg("state %s -> menu" % self._write_state)
        self._write_state = W_MENU
        self._nfc_field(False)
        self._clear_reader()
        self._repaint()

    def _to_group(self):
        """Back to the open group's tag list.

        Where a write lands when it finishes: a teacher writing eight note
        cards should not have to re-enter the group between each one.
        """
        _dbg("state %s -> group" % self._write_state)
        self._write_state = W_GROUP
        self._nfc_field(False)
        self._clear_reader()
        self._repaint()

    def _to_scan(self):
        _dbg("state %s -> scan (target=%s)"
             % (self._write_state, self._current_entry()))
        self._write_state = W_SCAN
        self._clear_reader()
        # Never begin a scan in encrypted mode: a MIFARE auth from an
        # earlier scan latches MFCrypto1On, and while it is set the reader
        # cannot answer a plain REQA, so nothing is ever detected. Toggling
        # the antenna does not clear it -- only this does (or a reboot,
        # which is why the first scan after boot used to be the only one
        # that worked).
        if self.nfc is not None:
            self.nfc.stop_crypto1()
        self._nfc_field(True)
        entry = self._current_entry()
        if entry == READ_ENTRY:
            self.ui.paint_reader()  # "nothing scanned yet" state
        elif entry == SPLAT_ENTRY:
            self._splat_mac = None
            self._nfc_field(False)
            self.ui.paint_splat("Label Splat", "Listening...")
        elif self._remote is not None:
            self._remote.paint()
        else:
            self.ui.paint_scanning(entry)

    def _poll_write(self):
        """WRITE mode. BtnA acts, BtnB scrolls/backs out. No holds."""
        b1 = self._b1_press_edge()
        b2 = self._buttons.b2_pressed()
        if b1 or b2:
            _dbg("BTN %s in state=%s cursor=%d(%s)"
                 % ("A" if b1 else "B", self._write_state,
                    self._cursor, self._current_entry()))

        if self._write_state == W_MENU:
            if b2:
                self.ui.beep_click()
                self._cursor = (self._cursor + 1) % len(self._entries)
                self._repaint()
            elif b1:
                self.ui.beep_click()
                self._group_cursor = 0
                self._to_group()
            return

        if self._write_state == W_GROUP:
            if b2:
                self.ui.beep_click()
                self._group_cursor = (self._group_cursor + 1) % len(self._group_rows())
                self._repaint()
            elif b1:
                self.ui.beep_click()
                if self._current_entry() == BACK_ENTRY:
                    self._to_menu()
                else:
                    self._to_scan()
            return

        if self._write_state == W_SCAN:
            if b2:
                self.ui.beep_click()
                self._tag_event("failed", "cancelled")
                self._to_group()
                return
            self._scan_step()
            return

    # Consecutive detect_tag() OSErrors before we assume the reader's
    # internal state machine is wedged (not just one bad I2C beat) and
    # try a fresh init() to recover it.
    NFC_REINIT_AFTER = 15

    def _scan_step(self):
        """One polling pass while in W_SCAN. The field is already on.

        Detection ends a write scan straight into SPLASH -- no overwrite
        confirmation, a card with different text is overwritten the same
        as a blank one -- so there is no same-card debounce to keep for
        that case: nothing polls the reader again until the teacher starts
        a new scan from the menu.

        READ_ENTRY (the "NFC Reader" utility) is the exception: it never
        reaches SPLASH, so without a debounce a card just resting on the
        reader would re-trigger a beep/repaint on every ~80ms poll. Guarded
        below by tracking the last UID reported and skipping repeats of it;
        the guard clears the moment the card is lifted (tag is None), so
        the *same* card placed back down still reads again.
        """
        if self.nfc is None:
            return
        entry = self._current_entry()
        if entry == SPLAT_ENTRY and self._splat_mac is None:
            self._splat_listen()
            return
        try:
            tag = self.nfc.detect_tag(timeout=80)
        except OSError as e:
            # The reader over I2C occasionally times out (ETIMEDOUT) on a
            # bad read -- transient, not fatal. Without this catch it took
            # down the whole run() loop (uncaught OSError -> fatal event,
            # server dead until reset).
            self._nfc_fail_count += 1
            # Only print every 5th repeat once we know it's a streak --
            # otherwise a wedged/disconnected reader floods the log with an
            # identical line on every poll forever.
            if self._nfc_fail_count <= 3 or self._nfc_fail_count % 5 == 0:
                print("# NFC detect_tag err (%d in a row): %s" % (self._nfc_fail_count, str(e)))
            if self._nfc_fail_count >= self.NFC_REINIT_AFTER:
                print("# NFC: %d consecutive errors -- attempting re-init" % self._nfc_fail_count)
                self._nfc_fail_count = 0
                try:
                    self._init_nfc()
                    print("# NFC re-init OK")
                    # _init_nfc() leaves the antenna off; we are still in
                    # W_SCAN, so put the field back up or the scan would
                    # sit there polling a de-energized reader forever.
                    self._nfc_field(True)
                except Exception as e2:
                    print("# NFC re-init failed: %s" % str(e2))
                time.sleep_ms(200)  # let the bus settle either way
            return
        self._nfc_fail_count = 0
        if tag is None:
            if (entry == SPLAT_ENTRY and time.ticks_diff(
                    time.ticks_ms(), self._splat_wait_until) > 0):
                _log("SPLAT: no tap in time; listening again")
                self._nfc_field(False)
                self._splat_mac = None
                return
            if entry == READ_ENTRY:
                self._reader_last_uid = None  # lifted -- arm for the next card
            return  # nothing on the reader yet -- keep scanning
        if entry == SPLAT_ENTRY:
            self._splat_write(tag)
            return
        if entry == READ_ENTRY and tag['uid_hex'] == self._reader_last_uid:
            return  # same card still resting -- already reported, stay quiet
        self.ui.beep_scan()
        _log("DETECTED uid=%s sak=0x%02X type=%s"
             % (tag['uid_hex'], tag['sak'], tag['tag_type']))
        existing = existing_text(self.nfc, tag)
        _log("read result: existing=%s target=%s" % (repr(existing), repr(entry)))
        self.link.send({
            "type": "card_present", "uid": tag['uid_hex'], "existing": existing,
        })
        if entry == READ_ENTRY:
            # Utility entry: report what's on the card, write nothing.
            # Stays in W_SCAN afterwards (no splash/dismissal step) so the
            # teacher can read several cards back to back -- see
            # bbox_ui.paint_reader() and the debounce above.
            self._reader_last_uid = tag['uid_hex']
            _log("READ: uid=%s existing=%s" % (tag['uid_hex'], repr(existing)))
            self.ui.paint_reader(existing, scanned=True)
            self.ui.beep_success()
            return
        if existing == _card_text(entry):
            # Already carries the bytes we would write (getcode rows compare
            # against the @<id>-suffixed text, since that's what actually
            # landed on the card -- see _card_text()) -- report, don't rewrite.
            _log("card already carries %s -- no write" % repr(entry))
            self.ui.paint_already(entry)
            self.ui.beep_success()
            self._tag_event("written")
            time.sleep_ms(RESULT_HOLD_OK_MS)
            self._to_group()
            return
        if existing:
            _log("card has %s, want %s -> overwriting" % (repr(existing), repr(entry)))
        self._write_card(tag, entry)

    def _splat_listen(self):
        """SPLAT_ENTRY listen phase: field and ESP-NOW off, one BLE listen.
        W_SCAN keeps _serve() from bringing the radio back meanwhile."""
        self._nfc_field(False)
        if self.code.is_on:
            self._fleet_cancel("radio_off")
            self.code.radio_off()
        import splat_label
        try:
            mac, status, ranked = splat_label.listen()
        except Exception as e:
            _log("SPLAT: BLE listen failed: %s" % str(e))
            self.ui.paint_splat("BLE Failed", str(e)[:20], err=True)
            time.sleep_ms(1000)
            return
        _log("SPLAT: listen %s %s" % (status, ranked))
        if mac is None:
            self.ui.paint_splat("Label Splat", {
                "none": "No Splat Heard",
                "weak": "Bring Splat Closer",
                "many": "One Splat Only"}[status])
            time.sleep_ms(500)
            return
        self._splat_mac = mac
        self.ui.beep_scan()
        self.ui.paint_splat("Splat " + mac[-5:], "Tap Its Sticker")
        if self.nfc is not None:
            self.nfc.stop_crypto1()
        self._nfc_field(True)
        self._splat_wait_until = time.ticks_add(time.ticks_ms(), 20000)

    def _splat_write(self, tag):
        """SPLAT_ENTRY tap phase: write the heard Splat's tag, show the
        result, then listen again (rewrites allowed)."""
        text = __import__("splat_label").tag_text(self._splat_mac)
        _log("SPLAT: WRITE %s uid=%s" % (text, tag['uid_hex']))
        self.ui.paint_writing(text)
        ok = write_text(self.nfc, tag, text)
        _log("SPLAT: WRITE result %s" % ("OK" if ok else "FAILED"))
        if ok:
            self._written[SPLAT_ENTRY] = self._written.get(SPLAT_ENTRY, 0) + 1
            self.ui.paint_written(text, self._written[SPLAT_ENTRY])
            self.ui.beep_success()
            self.link.send({"type": "card_written", "label": text,
                            "uid": tag['uid_hex']})
            time.sleep_ms(RESULT_HOLD_OK_MS * 2)
        else:
            self.ui.paint_write_failed(text)
            self.ui.beep_fail()
            time.sleep_ms(RESULT_HOLD_FAIL_MS * 2)
        self._nfc_field(False)
        self._splat_mac = None
        self.ui.paint_splat("Label Splat", "Listening...")

    def _write_card(self, tag, entry):
        """Write, then hold the result on screen briefly before moving on.

        Success holds RESULT_HOLD_OK_MS and returns to the group's tag
        list -- one write attempt done, ready for the next card. Failure
        holds the shorter RESULT_HOLD_FAIL_MS and goes straight back into
        a fresh scan on the *same* target, since the most likely next step
        is just trying the tap again. Screen + beep already communicate
        the result, so neither case waits on a button press any more (that
        "press any button" step was the original design but testing showed
        it was just a nuisance -- see bbox_ui.py's painters).
        """
        card_text = _card_text(entry)
        _log("WRITE attempt: target=%s (card=%s) uid=%s"
             % (repr(entry), repr(card_text), tag['uid_hex']))
        self.ui.paint_writing(entry)
        ok = write_text(self.nfc, tag, card_text)
        _log("WRITE result: %s" % ("OK" if ok else "FAILED"))
        if ok:
            self._written[entry] = self._written.get(entry, 0) + 1
            self.ui.paint_written(entry, self._written[entry])
            self.ui.beep_success()
            self.link.send({
                "type": "card_written", "label": entry, "uid": tag['uid_hex'],
            })
            self._tag_event("written")
            try:
                import stats_log
                stats_log.record_tag(entry)
            except Exception as e:
                print("# stats tag failed: %s" % str(e))
            time.sleep_ms(RESULT_HOLD_OK_MS)
            self._to_group()
        else:
            self.ui.paint_write_failed(entry)
            self.ui.beep_fail()
            self._tag_event("failed", "write_failed", end=False)
            time.sleep_ms(RESULT_HOLD_FAIL_MS)
            self._to_scan()

    # ─────────────────────────────────────────────
    # RUN
    # ─────────────────────────────────────────────

    def run(self):
        import M5
        M5.begin()
        # The radio's first allocation must precede the UI and NFC
        # allocations (docs_and_design/2026-09-23-ap-memory-order.md).
        try:
            prewarm()
        except Exception as e:
            print("# radio prewarm failed: %s" % str(e))
        self.ui.begin()
        _boot_grace(self.ui)
        try:
            self._init_nfc()
            self._nfc_ok = True
        except Exception as e:
            print("# NFC init failed: %s" % str(e))
            self._nfc_ok = False

        self._load_stats()
        self._boot_scan_games()
        # Unsolicited identity, once, purely informational: it lets an
        # already-attached app fill in version/reader status without asking.
        # It is deliberately NOT an introduction or a readiness signal -- an
        # app that connects after this point never receives it and must be
        # perfectly happy, learning liveness from `heartbeat` instead.
        self._send_identity()
        # Late-connecting apps learn the mode without asking.
        # Emit after scan so games/active are accurate; _set_mode may emit again.
        self._mode = MODE_IDLE
        self._set_mode(MODE_WRITE if self._payload_ready() else MODE_IDLE,
                       announce=False)
        if self._mode == MODE_IDLE:
            self._emit_mode()
        self._repaint()

        last_hb = time.ticks_ms()
        try:
            while self.running:
                self.link.pump(idle_ms=20, drain_ms=40)
                self._buttons.update()
                self._poll_write()     # menu works with no game loaded too
                self._serve()
                now = time.ticks_ms()
                if time.ticks_diff(now, last_hb) > HEARTBEAT_MS:
                    self.link.send({"type": "heartbeat", "up": now, "mem": gc.mem_free()})
                    last_hb = now
                time.sleep_ms(1)
        finally:
            self._shutdown_radios()

    def _shutdown_radios(self):
        """De-energize both radios on the way out of run(), whatever the reason.

        Without this the AP stays up after the program stops: `repl` and a
        soft `reboot` both just clear self.running and return, and an
        uncaught exception unwinds straight past to main.py. In every one of
        those cases the SoftAP was left broadcasting with nothing serving it,
        which breaks the one invariant this file exists to hold. Each half is
        guarded separately so a failure to put the reader down cannot stop
        the AP coming down.
        """
        try:
            if self.code.is_on:
                self._fleet_cancel("shutdown")
                self.code.radio_off()
                _log("shutdown: radio down")
        except Exception as e:
            print("# shutdown: radio off FAILED: %s" % str(e))
        try:
            self._nfc_field(False)
        except Exception as e:
            print("# shutdown: NFC field off FAILED: %s" % str(e))
