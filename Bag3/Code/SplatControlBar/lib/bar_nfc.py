"""
bar_nfc.py -- card reading that does not hold up the lights and knob
====================================================================
NOT VERIFIED ON HARDWARE. Uses SplatCompanions/lib/pn532.py and nfc_reader.py
unchanged; deploy those two files next to this one.

read_passive_target() waits for a card. Here the search is started once, and
each loop pass only asks "ready?" (1 byte). A found card is then read by the
normal NfcReader, which calls on_progress between pages.
"""

import time
import bar_config as cfg
from pn532 import PN532, CMD_INLISTPASSIVETARGET
from nfc_reader import NfcReader


class BarPN532(PN532):
    """PN532 whose search can be started and collected separately."""

    def __init__(self, i2c, addr=0x24):
        super().__init__(i2c, addr)
        self._found = None

    def start_search(self):
        self._found = None
        self._write_command(CMD_INLISTPASSIVETARGET, b"\x01\x00")

    def ready(self):
        return self.i2c.readfrom(self.addr, 1)[0] == 0x01

    def found(self):
        """The finished search's answer, unparsed."""
        resp = self._read_response(timeout=0)
        if len(resp) < 3 or resp[1] != CMD_INLISTPASSIVETARGET + 1:
            raise RuntimeError("Bad response")
        return resp[2:]

    def keep(self, found):
        """The next read_passive_target() returns this answer without searching."""
        self._found = found

    def _send_command(self, cmd, params=b"", timeout=1000):
        if cmd == CMD_INLISTPASSIVETARGET and self._found is not None:
            found, self._found = self._found, None
            return found
        return super()._send_command(cmd, params, timeout)


class CardReader:
    """on_progress() runs between pages of a card: draw, feed the watchdog,
    poll the knob and the link there, but never this reader. on_card() runs once
    per tap, before the card is read: Lights.card. on_bad() runs once when that
    card can't be read or is not known: Lights.failed."""

    def __init__(self, nfc, commands, prefixes=(), on_progress=None, on_card=None,
                 on_bad=None):
        self.nfc = nfc
        self.reader = NfcReader(nfc, commands, prefixes)
        self.ok = False
        self._progress = (lambda frame: on_progress()) if on_progress else None
        self._on_card = on_card
        self._on_bad = on_bad
        self._step = "off"       # off, pause, ack, search
        self._at = None
        self._uid = None
        self._seen_at = 0
        self._tries = 0          # reads left for the card on the reader
        self._fails = 0          # failures since the reader last answered

    def _go(self, step):
        self._step = step
        self._at = time.ticks_ms()

    def poll(self):
        """(text, uid) once per tap, else None. text is None for a card with no
        known command, or one taken away too soon. Call every loop pass."""
        now = time.ticks_ms()
        if self._tries and time.ticks_diff(now, self._seen_at) >= cfg.CARD_LOST_MS:
            uid, self._uid, self._tries = self._uid, None, 0   # its next tap counts at once
            return self._bad(uid)
        waited = 0 if self._at is None else time.ticks_diff(now, self._at)
        try:
            return self._poll(now, waited)
        except (OSError, RuntimeError) as e:
            if self.ok:
                print(f"nfc: reader failed: {e}")
            self.ok = False
            self._fails += 1
            self._go("off")
            return None

    def _bad(self, uid):
        if self._on_bad:
            self._on_bad()
        return None, uid

    def _poll(self, now, waited):
        nfc = self.nfc
        if self._step == "off":
            if self._fails > 1 and waited < cfg.READER_RETRY_MS:
                return None
            nfc.begin()
            self.ok = True
            nfc.start_search()
            self._go("ack")
        elif self._step == "pause":
            if waited >= cfg.CARD_LOOK_MS:
                nfc.start_search()
                self._go("ack")
        elif self._step == "ack":
            if nfc.ready():
                nfc._read_ack(timeout=0)
                self._fails = 0
                self._go("search")
            elif waited > 500:
                raise RuntimeError("no ACK")
        elif nfc.ready():
            return self._card(nfc.found(), now)
        elif waited >= cfg.READER_REFRESH_MS:
            nfc.start_search()
            self._go("ack")
        return None

    def _card(self, found, now):
        nfc = self.nfc
        nfc.keep(found)
        tag = nfc.read_passive_target()
        if tag is None:
            self._go("pause")
            return None
        uid = tag["uid_hex"]
        same = uid == self._uid and time.ticks_diff(now, self._seen_at) < cfg.CARD_AGAIN_MS
        self._uid = uid
        self._seen_at = now
        if not same:
            self._tries = cfg.CARD_TRIES
            if self._on_card:
                self._on_card()
        if not self._tries:
            self._go("pause")
            return None
        nfc.keep(found)
        text, uid = self.reader.read_command(on_progress=self._progress)
        self._seen_at = time.ticks_ms()
        self._go("pause")
        # A card still moving often fails its first read.
        self._tries = 0 if text else self._tries - 1
        if self._tries:
            return None
        return (text, uid) if text else self._bad(uid)
