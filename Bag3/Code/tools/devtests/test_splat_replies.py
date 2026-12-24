"""Button messages in every live Bag3 Splat driver, off-device.

A Splat sends 03 xx <state> when its button changes and answers the button
question 05 00 with 05 00 <state>. Checks, for each ble_splat.py that handles them itself
and each splat_link.py: joined messages, a stray first reply, replies sampled
before a change, lost changes, malformed messages, and that the two mute
commands (02 00, 04 00) are gone and refused.

Run: python3 tools/devtests/test_splat_replies.py
"""
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "stubs"))

NOW = [100000]
time.ticks_ms = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
time.sleep_ms = lambda ms: NOW.__setitem__(0, NOW[0] + ms)

STATION = "Stations/SplatCompanion/Companion"
# (ble_splat.py folder, splat_link.py folder or None, ble_splat.py has its own handler)
DRIVERS = (
    ("SplatCompanions/lib", "SplatCompanions/lib", False),
    ("lib", None, True),
    (STATION + "/lib", STATION, True),
)
UP, DOWN = b"\x03\x00\x00", b"\x03\x00\x0f"
R_UP, R_DOWN = b"\x05\x00\x00", b"\x05\x00\x0f"
failed = []


def check(name, ok, detail=""):
    print("%-4s %s%s" % ("ok" if ok else "FAIL", name, "" if ok else " -- %s" % (detail,)))
    if not ok:
        failed.append(name)


class Splat:
    """A driver object and what a caller learns from it: [True (press), ...]."""

    def __init__(self, cls, link):
        self.o = cls("AB:42:00:00:7E:B6")
        self.link = link
        self.seen = []
        self.o.on_splat_pressed = lambda: self.seen.append(True)
        self.o.on_splat_released = lambda: self.seen.append(False)

    def after(self, ms, *msgs):
        """Wait ms (servicing a link every ms), then receive msgs."""
        for _ in range(ms):
            NOW[0] += 1
            self._service()
        for m in msgs:
            try:
                self.o._process_notification(memoryview(m))
            except Exception as e:
                self.seen.append(repr(e))
        self._service()
        return self

    def _service(self):
        if self.link:
            self.o._debounce(NOW[0])
            if hasattr(self.o, "take_events"):
                self.seen += [e == 1 for e in self.o.take_events()]
            else:
                ev = self.o.next_event()
                while ev is not None:
                    self.seen.append(ev)
                    ev = self.o.next_event()


def load(ble_dir, link_dir):
    for n in ("ble_splat", "splat_link"):
        sys.modules.pop(n, None)
    dirs = [os.path.join(CODE, d) for d in (ble_dir, link_dir) if d]
    sys.path[:0] = dirs
    try:
        ble = importlib.import_module("ble_splat")
        link = importlib.import_module("splat_link") if link_dir else None
    finally:
        del sys.path[:len(dirs)]
    assert os.path.dirname(ble.__file__) == dirs[0], ble.__file__
    return ble, link


def replies(new, tag):
    def t(name, got, want):
        check("%s: %s" % (tag, name), got.seen == want, got.seen)

    t("change messages", new().after(500, DOWN).after(500, UP).after(100), [True, False])
    t("partial states count as pressed", new().after(500, b"\x03\x00\x02").after(500, UP).after(100), [True, False])
    t("joined 05+03 keeps the press", new().after(500, b"\x05\x00\x02\x03\x00\x02").after(500), [True])
    t("one stray reply after connecting is no press", new().after(500, R_DOWN).after(150, R_UP).after(150, R_UP), [])
    t("a lost press is corrected", new().after(500, R_UP).after(150, R_DOWN).after(150, R_DOWN).after(100), [True])
    t("a lost release is corrected",
      new().after(500, DOWN).after(400, R_DOWN).after(150, R_UP).after(150, R_UP).after(100), [True, False])
    t("two replies sampled before a press make no release",
      new().after(500, DOWN).after(100, R_UP).after(150, R_UP).after(40, R_DOWN).after(300), [True])
    t("two replies sampled before a release make no press",
      new().after(500, DOWN).after(500, UP).after(100, R_DOWN).after(150, R_DOWN).after(40, R_UP).after(300),
      [True, False])
    s = new().after(500, DOWN).after(40, UP)      # released inside the debounce time
    for _ in range(4):
        s.after(150, R_UP)
    t("a tap shorter than the debounce still ends", s, [True, False])
    s = new()
    for m in (b"", b"\x05", b"\x05\x00", b"\x05\x01\x0f", b"\x05\x00\x0f\x05", b"\x00\x20\x13\x00",
              b"\x00\x00\x0f", b"\x05\x00\x0f\x00\x20\x13") * 2:
        s.after(400, m)
    t("malformed and other messages are ignored", s, [])


def mutes(ble, cls, tag):
    o = cls("AB:42:00:00:7E:B6")
    sent = []
    o.state = 3                       # a SplatLink that is ready
    o.connected, o._conn_handle, o._tx_char_handle = True, 1, 13
    o._ble = type("Radio", (), {"gattc_write": lambda self, c, h, d, m=0: sent.append(bytes(d))})()
    check("%s: no soundOff or allTasksOff" % tag,
          not [n for n in ("soundOff", "allTasksOff") if hasattr(o, n)]
          and not hasattr(ble, "SOUND_OFF") and not hasattr(ble, "ALL_TASKS_OFF"))
    ok = [getattr(o, f)(bytearray(x)) for x in (b"\x02\x00", b"\x04\x00")
          for f in ("_write_command", "_send_now") if hasattr(o, f)]
    check("%s: 02 00 and 04 00 are refused" % tag, not any(ok) and sent == [], (ok, sent))
    check("%s: other commands still go out" % tag, o._write_command(bytearray(b"\x04\x20\x01\x00"))
          and sent == [b"\x04\x20\x01\x00"], sent)


for ble_dir, link_dir, own in DRIVERS:
    ble, link = load(ble_dir, link_dir)
    cls = getattr(ble, "SplatDriver", None) or ble.OpenSplat
    if own:
        replies(lambda: Splat(cls, False), ble_dir + "/ble_splat.py")
    mutes(ble, cls if own else link.SplatLink, ble_dir + "/ble_splat.py")
    if link:
        replies(lambda: Splat(link.SplatLink, True), link_dir + "/splat_link.py")
a, b = [open(os.path.join(CODE, d, "ble_splat.py"), "rb").read() for d in ("lib", STATION + "/lib")]
check("lib/ and the Stations/SplatCompanion ble_splat.py are identical", a == b)

if failed:
    print("FAILED: %d" % len(failed))
    sys.exit(1)
print("Splat button message tests passed")
