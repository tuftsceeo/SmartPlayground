"""
Slider reader and knob.

Each slider place has an NTAG sticker holding "rbi:<input>" or "rbo:<output>".
The text says what the place is, so the pictures and stickers can be moved
together without a firmware change.
"""

IN_TAG = "rbi:"
OUT_TAG = "rbo:"


class SliderReader:
    def __init__(self, nfc, read_text):
        """read_text is nfc_reader.read_ndef_text."""
        self.nfc, self.read_text = nfc, read_text
        self.known = {}           # uid -> text, so a place is read once
        self.uid = None
        self.ok = True

    def poll(self):
        """(name, "in" or "out") each time a place is seen twice running, else None.
        Between places nothing is read and the last pick stands."""
        try:
            tag = self.nfc.read_passive_target(timeout=40)
            self.ok = True
        except Exception:
            self.ok = False
            return None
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


class Twist:
    """SparkFun Qwiic Twist: steps turned, and one push per press however long."""

    STATUS = 0x01             # bit 2: clicked, stays set until cleared
    COLOR = 0x0D
    JUMP = 24                 # more steps than this between reads: it restarted

    def __init__(self, i2c, addr=0x3F):
        self.i2c, self.addr = i2c, addr
        self.count = None
        self.shown = None

    def poll(self):
        """(steps, pushed)."""
        try:
            self.i2c.writeto(self.addr, bytes([self.STATUS]))
            d = self.i2c.readfrom(self.addr, 6)
            pushed = bool(d[0] & 4)
            if pushed:
                self.i2c.writeto(self.addr, bytes([self.STATUS, 0]))
        except OSError:
            self.count = self.shown = None
            return 0, False
        count = d[4] | d[5] << 8
        last, self.count = self.count, count
        if last is None:
            return 0, False
        steps = ((count - last + 0x8000) & 0xFFFF) - 0x8000
        return (0 if abs(steps) > self.JUMP else steps), pushed

    def light(self, rgb):
        if rgb != self.shown:
            try:
                self.i2c.writeto(self.addr, bytes([self.COLOR]) + bytes(rgb))
                self.shown = rgb
            except OSError:
                pass
