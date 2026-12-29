"""
Slider reader.

Each slider stop has an NTAG coin holding "rbi:<input>" or "rbo:<output>".
The text goes on the coin that is over the reader when the handle is at that
stop's picture. The coins move and the reader does not, so their order is
reversed; the text makes that no concern of the code.
"""

import time

IN_TAG = "rbi:"
OUT_TAG = "rbo:"
RETRY_MS = 5000           # between tries to start a reader that failed
FAILS = 10                # this many failed reads running: start it again
SILENT_MS = 15000         # no coin at all for this long: start it again, in case


class SliderReader:
    def __init__(self, nfc, read_text, coins=None):
        """read_text is nfc_reader.read_ndef_text. coins: {uid: text} for blank coins."""
        self.nfc, self.read_text = nfc, read_text
        self.known = dict(coins or {})     # uid -> text, so a place is read once
        self.uid = None
        self.ok = False
        self.fails = 0
        self.start()

    def start(self):
        self.seen_at = self.try_at = time.ticks_ms()
        try:
            self.nfc.start()
            self.ok, self.fails = True, 0
        except Exception as e:
            if self.fails < FAILS:           # said once, not at every try
                print(f"slider reader: {e}")
            self.ok, self.fails = False, FAILS

    def poll(self):
        """(name, "in" or "out") each time a place is seen twice running, else None.
        Between places nothing is read and the last pick stands."""
        now = time.ticks_ms()
        if not self.ok:
            if time.ticks_diff(now, self.try_at) >= RETRY_MS:
                self.start()
            return None
        try:
            tag = self.nfc.read_passive_target(timeout=40)
            self.fails = 0
        except Exception:
            self.fails += 1
            self.ok = self.fails < FAILS
            return None
        if tag:
            self.seen_at = now
        elif time.ticks_diff(now, self.seen_at) >= SILENT_MS:
            self.start()
        uid = tag["uid_hex"] if tag else None
        same = uid is not None and uid == self.uid
        self.uid = uid
        if not same:
            return None
        text = self.known.get(uid)
        if text is None:
            text, _ = self.read_text(self.nfc, timeout=40)
            if not text:
                return None
            self.known[uid] = text
        if text.startswith(IN_TAG):
            return text[len(IN_TAG):], "in"
        if text.startswith(OUT_TAG):
            return text[len(OUT_TAG):], "out"
        return None
