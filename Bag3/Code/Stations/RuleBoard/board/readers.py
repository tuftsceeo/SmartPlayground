"""
Slider reader.

Each slider stop has an NTAG coin holding "rbi:<input>" or "rbo:<output>".
The text goes on the coin that is over the reader when the handle is at that
stop's picture. The coins move and the reader does not, so their order is
reversed; the text makes that no concern of the code.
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
