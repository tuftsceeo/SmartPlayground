"""Splat companion off-device test: the command queue and the button events
(lib/splat_link.py), on the real main.py, a fake radio and a fake Splat.

Run: python3 Bag3/Code/SplatCompanions/tests/test_queue.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compboot  # noqa: E402
from compboot import SPLAT_A, boot  # noqa: E402
import wandsim  # noqa: E402

check = wandsim.Checker()
NOISE = ("readSwitches", "keepAlive")
SET_LEDS, NOTE_ON, NOTE_OFF, ASK = b"\x01\x50", b"\x00\x40", b"\x01\x40", b"\x05\x00"

GAME = """
SPLATS_LOCAL = 1
import time
LOG = []

def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    while True:
        mt, d, mac = enow.poll()
        if mt in ("stop", "start_game"):
            END
            return
        ev = splats.poll()
        if ev:
            print("ev", ev[0])
        REACT
        time.sleep_ms(LOOP)
"""


def game(react="pass", loop=1, end="pass"):
    b = boot(games={"g": GAME.replace("REACT", react).replace("LOOP", str(loop)).replace("END", end)})
    b.run(6500)                        # past the ID code
    b.send({"type": "start_game", "name": "g"})
    b.run(500)
    return b, b.m.splat.group.unit(0), len(b.splat().writes)


def sent(b, q, noise=False):
    return [(t, n, bytes(d)) for t, n, d in b.splat().writes[q:] if noise or n not in NOISE]


def events(b):
    return [ln.split()[1] for ln in b.out().splitlines() if ln.startswith("ev ")]


def refuse(b, code, times):
    real, left, at = b.comp.ble.gattc_write, [times], []

    def write(conn, handle, data, mode=0):
        if bytes(data[:2]).startswith(code) and left[0] > 0:
            left[0] -= 1
            at.append(b.sim.now)
            raise OSError(12)
        return real(conn, handle, data, mode)
    b.comp.ble.gattc_write = write
    return at


def tap(b, ms, gap):
    b.comp.ble.button(SPLAT_A, True)
    b.run(ms)
    b.comp.ble.button(SPLAT_A, False)
    b.run(gap)


# ── Buttons: every change, in order ──
b, u, q = game("if ev and ev[0] == 'press': time.sleep_ms(400)")
for _ in range(6):
    tap(b, 60, 140)                    # several whole taps while the game sleeps
b.run(3000)
check("taps between two polls are all reported, in order",
      events(b) == ["press", "release"] * 6, str(events(b)))
b, u, q = game("if ev and not LOG: LOG.append(1); time.sleep_ms(6000)")
for _ in range(25):
    tap(b, 100, 100)
b.run(5000)
ev = events(b)
st = u.link.stats
check("more changes than the lists hold: never a press without its release",
      ev == ["press", "release"] * (len(ev) // 2) and 0 < len(ev) < 50
      and not u.link.splat_pressed, "%s %s" % (len(ev), st))

b, u, q = game()
link = u.link
del link._events[:]
for k in range(20):                    # nobody takes the events
    link._change(k % 2 == 0)
check("a full event list drops the oldest press with its release",
      link._events == [True, False] * 8 and link.stats["events_dropped"] == 2, str(link._events))
link._change(True)
link._events.pop(0)                    # the game took the press: its release must stay
while len(link._events) < 16:
    link._change(not link._events[-1])
link._change(not link._events[-1])
check("a release whose press was handed out is kept", link._events[0] is False, str(link._events))

# ── The queue: at once, in order, paced ──
b, u, q = game()
t0 = b.sim.now
oks = [u.color("turnred"), u.sound("cat"), u.color("turnblue", "outer"), u.note("note_c"),
       u.color("turngreen")]
check("commands return at once, True for queued", oks == [True] * 5 and b.sim.now == t0)
b.run(300)
w = sent(b, q)
check("commands go out in the order they were given",
      [n for t, n, d in w] == ["setLEDs", "playSound", "setLEDs", "noteOn", "setLEDs"], str(w))
b.run(2000)
w = sent(b, q, noise=True)
gaps = [t2 - t1 for (t1, _, _), (t2, _, _) in zip(w, w[1:])]
pace = sys.modules["splat_link"].WRITE_PACE_MS
check("at least WRITE_PACE_MS (50) between any two", pace == 50 and min(gaps) >= pace, str(min(gaps)))

b, u, q = game()
at = refuse(b, SET_LEDS, 2)
u.color("turnred")
u.sound("cat")
b.run(400)
w = [n for t, n, d in sent(b, q)]
check("a refused command is tried again, and keeps its place", len(at) == 2 and w == ["setLEDs", "playSound"], str(w))
at = refuse(b, SET_LEDS, 1000)
q = len(b.splat().writes)
u.color("turnred")
u.sound("dog")
b.run(400)
check("a command refused again and again is given up; the next one goes out",
      len(at) == 4 and [n for t, n, d in sent(b, q)] == ["playSound"] and u.link.stats["failed"] == 1,
      "%s %s" % (at, u.link.stats))

b, u, q = game()
names = ("turnred", "turngreen", "turnblue", "turnwhite", "turnpink")
for k in range(30):                    # 30 colours and a sound in the middle
    u.color(names[k % 5])
    if k == 15:
        u.sound("cat")
check("a backlog of colours is shortened", len(u.link._queue) <= 6, str(len(u.link._queue)))
b.run(1500)
w = sent(b, q)
rgb = sys.modules["splat_api"].COLOR_RGB
check("a backlog keeps the sound and ends on the last colour", [n for t, n, d in w].count("playSound") == 1
      and tuple(w[-1][2][4:7]) == rgb["turnpink"] and u.link.stats["replaced"] > 0, str(w))
q = len(b.splat().writes)
for part in ("inner", "outer") * 4:
    u.color("turnred" if part == "inner" else "turnblue", part)
b.run(1000)
masks = [d[2] | d[3] << 8 for t, n, d in sent(b, q)]
check("only a colour that a later one covers is skipped", masks[-2:] == [0x1555, 0x2AAA], str(masks))
oks = [u.sound("cat") for _ in range(40)]
check("the queue is bounded; False when it is full",
      oks.count(False) > 0 and len(u.link._queue) <= sys.modules["splat_link"].QUEUE_MAX, str(oks.count(True)))

# ── Notes ──
b, u, q = game()
for name in ("turnred", "turngreen", "turnblue"):
    u.color(name)
u.note("note_c")                       # leaves the queue about 150 ms later
b.run(1500)
w = {n: t for t, n, d in sent(b, q)}
check("a short note's time starts when it is sent", abs(w["noteOff"] - w["noteOn"] - 400) <= 60, str(w))
q = len(b.splat().writes)
for _ in range(5):
    u.note("note_d")
b.run(3000)
w = [n for t, n, d in sent(b, q)]
check("each note is stopped before the next starts", w == ["noteOn", "noteOff"] * 5, str(w))

b, u, q = game()
u.note("note_c")
b.run(100)
b.comp.ble.drop(SPLAT_A)
b.run(20)
check("link down: commands are refused, note_off() is not lost",
      u.color("turnred") is False and u.note_off() is True)
b.run(4000)
w = [n for t, n, d in sent(b, q)]
check("the stop goes out first after a reconnect", w[:2] == ["noteOn", "noteOff"] and w.count("noteOff") == 1, str(w))

# A held note under heavy colour traffic.
b, u, q = game("if ev and ev[0] == 'press': pad.note('note_c', hold=True)\n"
               "        pad.color('turnred'); pad.color('turnblue', 'inner'); pad.color('turngreen', 'outer')", loop=20)
b.comp.ble.button(SPLAT_A, True)
b.run(8000)
w = sent(b, q, noise=True)
asks = [t for t, n, d in w if n == "readSwitches"]
gap = max(t2 - t1 for t1, t2 in zip(asks, asks[1:]))
check("held note under heavy colour traffic: still sounding after 8 s",
      [n for t, n, d in w if n.startswith("note")] == ["noteOn"], str(gap))
check("...the button is still asked at least every 500 ms", gap <= 500, str(gap))
t0 = b.sim.now
b.comp.ble.button(SPLAT_A, False)
b.run(1500)
off = [t for t, n, d in sent(b, q) if n == "noteOff"]
check("...and it stops soon after the release", len(off) == 1 and off[0] - t0 <= 500, "%s from %d" % (off, t0))

# ── Game end ──
b, u, q = game(end="pad.note('note_e')\n            for _ in range(9): pad.sound('dog')")
u.note("note_c")
b.run(100)
b.bcast({"type": "stop"})
b.run(1500)
w = sent(b, q)
i = [n for t, n, d in w].index("noteOff")
check("game end: waiting commands are dropped, the note stops, then lights out",
      [n for t, n, d in w].count("noteOn") == [n for t, n, d in w].count("noteOff")
      and "playSound" not in [n for t, n, d in w] and bytes(w[i + 1][2][2:]) == b"\xff\x3f\0\0\0", str(w))
b, u, q = game()
u.note("note_c")
b.run(100)
b._cap(b.sim.run, b.sim.now)           # settle
real = b.m.splat.poll
b.m.splat.poll = lambda: []            # as during a code pull: nobody polls after the game
b.bcast({"type": "stop"})
b.run(1500)
b.m.splat.poll = real
w = [n for t, n, d in sent(b, q)]
check("game end: flush() sends the stop, the lights and the ID code by itself",
      w == ["noteOn", "noteOff", "setLEDs"] + ["setLEDs"] * 3, str(w))
b, u, q = game()
u.color("turnred")
u.sound("cat")
b._cap(b.sim.spawn, "closer", b.m.splat.close, b.comp)
b.run(500)
check("close(): what waits is sent first", [n for t, n, d in sent(b, q)] == ["setLEDs", "playSound"],
      str(sent(b, q)))

# ── Fast taps with Splat Piano ──
b = boot()
b.run(6500)
b.send({"type": "start_game", "name": "splat_piano"})
b.run(1000)
q = len(b.splat().writes)
for k in range(40):
    tap(b, 60, 150 + 37 * k % 300)
b.run(1000)
w = [n for t, n, d in sent(b, q) if n.startswith("note")]
check("piano: 40 fast taps (60 ms) give 40 notes", w == ["noteOn", "noteOff"] * 40, "%d notes" % w.count("noteOn"))
check("counters: presses seen and events handed out agree",
      b.m.splat.group.unit(0).link.stats["presses"] == 40
      and b.m.splat.group.unit(0).link.stats["delivered"] == 80, str(b.m.splat.group.unit(0).link.stats))

check.finish("queue tests passed")
