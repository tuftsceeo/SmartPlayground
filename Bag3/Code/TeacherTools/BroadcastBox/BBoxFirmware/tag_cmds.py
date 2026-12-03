"""tag_cmds.py (Box) -- the app's Make-tags walkthrough
(docs_and_design/2026-12-demo/demo-plan.md). Diverged from the Dial's
BDialFirmware/tag_cmds.py: the Box's write path is bbox_server's own
W_SCAN, not station.py.

  tags.games   -> ok {games:[{slug, name, tags:[{label, text}]}], mode:"write"}
  tags.write   {label, text} -> ok, then tag_write events: waiting, then
               written (verified, or Already Set) / failed (re-armed) /
               failed why=cancelled (BtnB)
  tags.cancel  -> ok; back to the menu, field off, the radio serves again

tags.write sets host._remote to this object: _current_entry() then
answers our entry while scanning and _tag_event() reports the outcome.
Imported lazily by bbox_server.do_tags, after the radio is up.
"""

import bbox_server as B

MAX_TEXT = 54           # 64-byte read-back window less NDEF overhead (station.TEXT_MAX)


class TagCmds:
    def __init__(self, host):
        self.host = host
        self.label = None
        self.entry = None       # label form: _card_text() re-adds @HOST_ID

    def handle(self, cmd, rid):
        name = cmd.get("cmd")
        if name == "tags.games":
            self.games(rid)
        elif name == "tags.write":
            self.write(cmd, rid)
        else:
            self.cancel(rid)

    def games(self, rid):
        h = self.host
        out = []
        slugs = getattr(h, "_group_slugs", None) or list(h._index)
        for i, (title, tags) in enumerate(h._groups):
            if title == B.UTILITY_GROUP:
                slug = "utility"
            elif i < len(slugs) and slugs[i]:
                slug = slugs[i]
            else:
                continue            # "Games" placeholder with nothing loaded
            rows = []
            for t in tags:
                if t in (B.READ_ENTRY, B.SPLAT_ENTRY):
                    continue
                label = "Code" if t == "getcode:" + slug else ("Play" if t == slug else t)
                rows.append({"label": label, "text": B._card_text(t)})
            out.append({"slug": slug, "name": title, "tags": rows})
        h.link.send({"type": "ok", "id": rid, "cmd": "tags.games",
                     "games": out, "mode": "write"})

    def write(self, cmd, rid):
        h = self.host
        text = cmd.get("text")
        label = cmd.get("label")
        if not isinstance(text, str) or not text or len(text) > MAX_TEXT:
            h.link.send({"type": "error", "id": rid, "cmd": "tags.write",
                         "code": "bad_text", "msg": "text 1..%d letters" % MAX_TEXT})
            return
        if h.nfc is None:
            h.link.send({"type": "error", "id": rid, "cmd": "tags.write",
                         "code": "no_reader", "msg": "no NFC reader"})
            return
        if not isinstance(label, str) or not label:
            label = text
        # tags.games hands out getcode/claim text with @HOST_ID; the write
        # path adds it again, so strip ours here.
        suffix = "@" + B.HOST_ID
        entry = text[:-len(suffix)] if text.endswith(suffix) else text
        h._remote = None
        if h._mode != B.MODE_WRITE:
            h._set_mode(B.MODE_WRITE)   # IDLE does not poll the reader
        self.label = label
        self.entry = entry
        h._remote = self
        h._to_scan()
        h.link.send({"type": "ok", "id": rid, "cmd": "tags.write",
                     "label": label, "mode": "write"})
        self.event("waiting")

    def paint(self):
        self.host.ui._status("Tap a tag", self.label, "Tap Tag Now")

    def cancel(self, rid):
        h = self.host
        h._remote = None
        self.label = None
        if h._mode == B.MODE_WRITE:
            h._to_menu()
            if not h._payload_ready():
                h._set_mode(B.MODE_IDLE)
        h.link.send({"type": "ok", "id": rid, "cmd": "tags.cancel"})

    def event(self, state, why=None):
        if self.label is None:
            return
        msg = {"type": "tag_write", "label": self.label, "state": state}
        if why:
            msg["why"] = why
        self.host.link.send(msg)
