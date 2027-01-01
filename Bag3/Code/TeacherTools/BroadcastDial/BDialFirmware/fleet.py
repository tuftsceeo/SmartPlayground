"""
fleet.py -- status scan, find-device and staggered code distribution to
wands and stations over the Dial's ESP-NOW radio (code_link.NativeManager).

Imported on the first fleet.* command, after the radio is up
(docs_and_design/2026-09-23-ap-memory-order.md).

Serial events (to the app):
    {"type":"status_report","mac","kind","battery","rssi"[,"role","g","cls","nk","sh","co","r","v"]}  per reply
    {"type":"status_done","n"}                                scan window over
    {"type":"dist_progress","done","total","mac","ok","why"}  per device
    {"type":"dist_done","done","total","ok"}                  distribution over

ESP-NOW messages (to devices):
    status_poll, find_device {mac, cls}, set_config {mac, cls, nk/sh/co/gm},
    start_game {name, cls}, stop {cls}, code_push {mac, slug, host, cls[, replace]} (replace: str, or {mac: str} per device)

A device answers code_push with the normal getcode pull (code_req ...
code_done); its code_done is the completion signal, reported by
CodeLink as last_result and passed in through on_pull().
"""

import gc
import json
import time
from code_link import HOST_ID

SCAN_MS = 6000           # status replies are slotted over ~0.4-3.1 s
POLL_REPEAT = 3          # status_poll / find_device sends, POLL_GAP_MS apart
POLL_GAP_MS = 60
STAGGER_MS = 2500        # minimum gap between code_push sends
MAX_INFLIGHT = 3         # pushed but not finished; half of MAX_SESSIONS
PUSH_TIMEOUT_MS = 30000  # no code_done by then -> failed
PROGRESS_HOLD_MS = 3000  # final count stays on screen this long
GM_MAX = 8               # set_config gm: start buttons on a Paper remote
SLUG_MAX = 16            # the wand's nfc_reader.SLUG_MAX
ICON_WAIT_MS = 12000     # a display that asks for no more icons for this long has stopped

# The backup send (send_mode.py): what is left goes to JOB, then FLAG, which
# main.py removes at the next start.
JOB = "/flash/send.job"
FLAG = "/flash/send.flag"
# First sends on the bench, Dec 30 to Jan 1: with the radio's block whole, all
# that failed had 1,312 bytes or less as Python's largest free piece, and all
# with 1,712 or more arrived. A whole block reads 23,552 to 25,600, a used one
# 1,536 or less.
NEED_PIECE = 1536
NEED_BLOCK = 20000


def _norm(mac):
    return (mac or "").replace(":", "").upper()


class Fleet:
    SLUG_MAX = SLUG_MAX
    sender = None                 # CodeSender, set with each distribute
    backup = False                # True: a send the radio refuses can go to send_mode.py

    def __init__(self, link, ui):
        self.link = link          # JsonLink
        self.ui = ui              # StationUI
        self.mgr = None           # NativeManager, set on each command
        self._scan_until = None
        self._seen = {}           # norm mac -> True during a scan
        self._slug = None
        self._replace = None      # game a full device drops: str, or {mac: str}
        self._queue = []          # macs not yet pushed
        self._inflight = {}       # norm mac -> (mac, deadline)
        self._icons = {}          # norm mac -> icons left: game in, icons on their way
        self._next_at = 0
        self._done = 0
        self._ok = 0
        self._total = 0
        self._hide_at = None
        self._expect = {}         # norm mac -> True: set_config sent, reply forwarded

    @property
    def busy(self):
        return self._scan_until is not None or self._total > 0

    @property
    def sending(self):
        return self._total > 0

    def _repeat(self, msg):
        for i in range(POLL_REPEAT):
            if i:
                time.sleep_ms(POLL_GAP_MS)
            self.mgr.broadcast(msg)

    # -- commands ------------------------------------------------------

    def scan(self, mgr):
        self.mgr = mgr
        self._seen = {}
        self._scan_until = time.ticks_add(time.ticks_ms(), SCAN_MS)
        self._repeat({"type": "status_poll"})

    def find(self, mgr, mac):
        self.mgr = mgr
        self._repeat({"type": "find_device", "mac": mac, "cls": HOST_ID})

    def bad_fields(self, fields):
        """Why set_config's gm (game slugs for start buttons) is refused,
        or None: at most GM_MAX slugs of 1..SLUG_MAX letters each."""
        gm = fields.get("gm")
        if gm is None:
            return None
        if not isinstance(gm, list) or len(gm) > GM_MAX:
            return "gm: a list of at most %d games" % GM_MAX
        for g in gm:
            if not isinstance(g, str) or not g or len(g) > SLUG_MAX:
                return "gm: game names 1..%d letters" % SLUG_MAX
        return None

    def set(self, mgr, mac, fields):
        """set_config one-to-one; the device answers with one status_report."""
        self.mgr = mgr
        msg = {"type": "set_config", "mac": mac, "cls": HOST_ID}
        msg.update(fields)
        self._expect[_norm(mac)] = True
        return self._send_one(mac, msg)

    def start(self, mgr, slug, macs):
        """start_game one-to-one to each device. Returns the acked macs."""
        self.mgr = mgr
        msg = {"type": "start_game", "name": slug, "cls": HOST_ID}
        return [m for m in macs if self._send_one(m, msg)]

    def stop(self, mgr, macs):
        """stop one-to-one to each device. Returns the acked macs."""
        self.mgr = mgr
        msg = {"type": "stop", "cls": HOST_ID}
        return [m for m in macs if self._send_one(m, msg)]

    def distribute(self, mgr, slug, macs, replace=None):
        self.mgr = mgr
        self._slug = slug
        if isinstance(replace, dict):       # the app sends every device's entry
            want = [_norm(m) for m in macs]
            replace = {_norm(k): v for k, v in replace.items() if _norm(k) in want}
        self._replace = replace
        self._queue = list(macs)
        self._inflight = {}
        self._icons = {}
        self._next_at = time.ticks_ms()
        self._done = 0
        self._ok = 0
        self._total = len(self._queue)
        self._hide_at = None
        self.ui.show_progress(0, self._total)

    def cancel(self, why="cancelled"):
        """Fail everything not finished. Called when the radio goes down."""
        if self._scan_until is not None:
            self._scan_until = None
            self.link.send({"type": "status_done", "n": len(self._seen)})
        if not self._total:
            return
        for mac, _ in list(self._inflight.values()):
            self._finish(mac, False, why)
        for mac in list(self._queue):
            self._finish(mac, False, why)

    # -- backup send -----------------------------------------------------

    def room(self):
        """True if a send can start. Trying for the piece makes Python take the
        radio's block when it has no such piece left, so look while holding it."""
        import esp32
        gc.collect()
        try:
            piece = bytearray(NEED_PIECE)
        except MemoryError:
            piece = None
        big = max([r[2] for r in esp32.idf_heap_info(esp32.HEAP_DATA)])
        ok = piece is not None and big >= NEED_BLOCK
        piece = None
        gc.collect()
        print("# send room: %s block=%d mem=%d" % (ok, big, gc.mem_free()))
        return ok

    def save(self, identity):
        """Write what is left of this send for send_mode.py: the identity reply,
        the counts, then [mac, already pushed, game to drop] per device."""
        left = [(m, 1) for m, _ in self._inflight.values()] + [(m, 0) for m in self._queue]
        with open(JOB, "w") as f:
            f.write(json.dumps(identity) + "\n")
            f.write(json.dumps([self._slug, self._done, self._total, self._ok, len(left)]) + "\n")
            for mac, pushed in left:
                f.write(json.dumps([mac, pushed, self._drop_for(mac)]) + "\n")
        with open(FLAG, "w") as f:
            f.write("1")

    # -- radio input -----------------------------------------------------

    def on_msg(self, data, mac):
        """Non-code JSON from code_link: status replies during a scan."""
        if data.get("type") != "status_report":
            return
        if self._scan_until is None and self._expect.pop(_norm(mac), None) is None:
            return
        self._seen[_norm(mac)] = True
        out = {"type": "status_report", "mac": mac, "kind": data.get("kind"),
               "battery": data.get("battery"), "rssi": data.get("rssi")}
        for k in ("role", "g", "cls", "nk", "sh", "co", "r", "v"):  # sent by newer devices only
            if k in data:
                out[k] = data[k]
        self.link.send(out)

    def on_pull(self, result):
        """CodeLink last_result for a finished game-file transfer."""
        entry = self._inflight.get(_norm(result.get("mac")))
        if entry is None:
            return
        mac = entry[0]
        left = self.sender.icons_left.get(mac, 0) if self.sender is not None else 0
        if result.get("ok") and result.get("hub") == "icon_display" and left > 0:
            self._icons[_norm(mac)] = left      # a display: not done before its icons
            self._inflight[_norm(mac)] = (mac, time.ticks_add(time.ticks_ms(), ICON_WAIT_MS))
            return
        self._finish(mac, result.get("ok"), result.get("why"))

    def on_refused(self, mac, slug):
        """The Dial has no file of this game for the device's kind.
        Fails a pushed device at once; other refusals (busy) still wait."""
        entry = self._inflight.get(_norm(mac))
        if entry is None or (slug and slug != self._slug):
            return
        self._finish(entry[0], False, "no_file")

    # -- per loop ------------------------------------------------------

    def step(self):
        now = time.ticks_ms()
        if self._hide_at is not None and time.ticks_diff(now, self._hide_at) >= 0:
            self._hide_at = None
            self.ui.show_progress(0, 0)
        if self._scan_until is not None and time.ticks_diff(now, self._scan_until) >= 0:
            self._scan_until = None
            self.link.send({"type": "status_done", "n": len(self._seen)})
        if not self._total:
            return
        for key in list(self._inflight):
            mac, deadline = self._inflight[key]
            if key in self._icons:
                left = self.sender.icons_left.get(mac, 0)
                if left <= 0:
                    self._finish(mac, True, None)
                    continue
                if left != self._icons[key]:
                    self._icons[key] = left
                    self._inflight[key] = (mac, time.ticks_add(now, ICON_WAIT_MS))
                    continue
            if time.ticks_diff(now, deadline) >= 0 and not self._pulling(mac):
                self._finish(mac, False, "icons missing" if key in self._icons else "timeout")
        if (self._queue and len(self._inflight) - len(self._icons) < MAX_INFLIGHT
                and time.ticks_diff(now, self._next_at) >= 0):
            self._push(self._queue.pop(0), now)

    def _pulling(self, mac):
        return self.sender is not None and mac in self.sender.sessions

    def _drop_for(self, mac):
        rep = self._replace
        return rep.get(_norm(mac)) if isinstance(rep, dict) else rep

    def _push_msg(self, mac):
        msg = {"type": "code_push", "mac": mac, "slug": self._slug, "host": HOST_ID,
               "cls": HOST_ID}
        rep = self._drop_for(mac)
        if rep:
            msg["replace"] = rep
        return msg

    def _push(self, mac, now):
        self._next_at = time.ticks_add(now, STAGGER_MS)
        if not self._send_one(mac, self._push_msg(mac)):
            if self.backup and self.mgr.refused:    # the radio, not the device:
                self._queue.insert(0, mac)          # left for the backup send
                return
            self._finish(mac, False, "no_ack")
            return
        self._inflight[_norm(mac)] = (mac, time.ticks_add(now, PUSH_TIMEOUT_MS))
        self.link.send({"type": "dist_progress", "done": self._done,
                        "total": self._total, "mac": mac, "ok": None,
                        "why": "pushed"})

    def _send_one(self, mac, msg):
        # Unicast for a MAC-layer ack; peer added only for this send, and
        # left alone if a code session already holds it.
        temp = mac not in self.mgr._peers
        added = False
        try:
            if temp:
                self.mgr.add_peer(mac)
                added = True
            acked = self.mgr.send_to(mac, msg)
        except ValueError:      # not an AA:BB:.. address from the app
            acked = False
        if added:
            self.mgr.remove_peer(mac)
        return acked

    def _finish(self, mac, ok, why):
        self._inflight.pop(_norm(mac), None)
        self._icons.pop(_norm(mac), None)
        if mac in self._queue:
            self._queue.remove(mac)
        self._done += 1
        if ok:
            self._ok += 1
        self.link.send({"type": "dist_progress", "done": self._done,
                        "total": self._total, "mac": mac, "ok": bool(ok),
                        "why": why or None})
        self.ui.show_progress(self._done, self._total)
        if self._done >= self._total:
            self.link.send({"type": "dist_done", "done": self._done,
                            "total": self._total, "ok": self._ok})
            self._total = 0
            self._hide_at = time.ticks_add(time.ticks_ms(), PROGRESS_HOLD_MS)
