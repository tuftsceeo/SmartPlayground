"""tag_cmds.py -- the app's Make-tags walkthrough (docs_and_design/2026-12-demo/demo-plan.md).

  tags.games   -> ok {games:[{slug, name, tags:[{label, text}]}], mode}
  tags.write   {label, text} -> ok, then tag_write events:
               waiting, then written (verified) / failed (re-armed) /
               showing (Tag 2 Click holds the text)
  tags.cancel  -> ok; back to Home, field off, the radio serves again

The write is station.py's own SCAN (write-and-verify, Already Set, fail
re-arms), started with Station.remote set to this object; Station calls
event() as the scan ends. Imported lazily by bdial_server.do_tags, after
the radio is up.
"""

from station import TEXT_MAX, HOME, SCAN

UTILITY_SLUG = "utility"


class TagCmds:
    def __init__(self, host):
        self.host = host
        self.label = None       # the open tags.write, or None

    def handle(self, cmd, rid):
        name = cmd.get("cmd")
        if name == "tags.games":
            self.games(rid)
        elif name == "tags.write":
            self.write(cmd, rid)
        else:
            self.cancel(rid)

    def _mode(self):
        return "emulate" if self.host.emu is not None else "write"

    def games(self, rid):
        h = self.host
        slugs = getattr(h, "_group_slugs", None) or list(h._index)
        out = []
        for i, (name, rows, _) in enumerate(h.tag_groups()):
            slug = slugs[i] if i < len(slugs) else UTILITY_SLUG
            out.append({"slug": slug, "name": name,
                        "tags": [{"label": l, "text": h.card_text(t)}
                                 for l, t in rows]})
        h.link.send({"type": "ok", "id": rid, "cmd": "tags.games",
                     "games": out, "mode": self._mode()})

    def write(self, cmd, rid):
        h = self.host
        text = cmd.get("text")
        label = cmd.get("label")
        if not isinstance(text, str) or not text or len(text) > TEXT_MAX:
            h.link.send({"type": "error", "id": rid, "cmd": "tags.write",
                         "code": "bad_text", "msg": "text 1..%d letters" % TEXT_MAX})
            return
        if not isinstance(label, str) or not label:
            label = text
        st = h.st
        if st is None or (h.nfc is None and h.emu is None):
            h.link.send({"type": "error", "id": rid, "cmd": "tags.write",
                         "code": "no_reader", "msg": "no NFC reader"})
            return
        self._drop(st)
        self.label = label
        st.remote = self
        st.go_scan(text, label, HOME)
        h.link.send({"type": "ok", "id": rid, "cmd": "tags.write",
                     "label": label, "mode": self._mode()})
        self.event("waiting")

    def cancel(self, rid):
        st = self.host.st
        if st is not None:
            self._drop(st)
            st._wait_until = None
            st.go_home()
        self.host.link.send({"type": "ok", "id": rid, "cmd": "tags.cancel"})

    def _drop(self, st):
        """End an open scan quietly (a new tags.write or tags.cancel)."""
        st.remote = None
        self.label = None
        if st.mode == SCAN and self.host.emu is not None:
            self.host.emu.release()

    def event(self, state, why=None):
        if self.label is None:
            return
        msg = {"type": "tag_write", "label": self.label, "state": state}
        if why:
            msg["why"] = why
        self.host.link.send(msg)
