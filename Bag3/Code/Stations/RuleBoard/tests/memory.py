"""What the wand game and one screen cost, in native MicroPython: python3 tests/memory.py

Needs `micropython` on the path (Ubuntu: apt-get install micropython).

That build has 64-bit words and the wand has 32-bit ones, so every figure is an
upper bound. Games the wand runs today are measured the same way for scale.
On a wand, compare gc.mem_free() before and after the game starts.
"""

import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WAND = os.path.join(ROOT, "../../Wand Module/lib")

RUN = """
import sys, gc
sys.path.insert(0, ".")
import world
from machine import Pin
import brightness, hubtype, nfc_reader, pn532, game_tags, leds, opt3002
def used():
    for _ in range(3): gc.collect()
    return gc.mem_alloc()
w = world.World()
w.slide["in"], w.slide["out"] = "rbi:pitch", "rbo:count"
w.run(3000)
a = used()
import ruleboard
b = used()
w.launch(); w.run(1000)
c = used()
g = w.game
for i, o in (("light","count"),("side","color"),("pitch","number"),("roll","bright"),("yaw","tone"),("button","volume")):
    g.rules[o] = ruleboard.Rule({"i":i,"x":(0,1) if i=="button" else (1,6),"o":o,"y":(0,4)})
world.body.noise = 0.02
w.run(2000)
d = used()
gc.disable(); m = gc.mem_alloc()
for _ in range(100): g.step()
e = gc.mem_alloc(); gc.enable()
print("game code loaded     %6d bytes" % (b - a))
print("engine and one rule  %6d bytes" % (c - b))
print("five more rules      %6d bytes" % (d - c))
print("total while running  %6d bytes" % (d - a))
print("garbage per pass     %6d bytes (collected as it goes)" % ((e - m) // 100))
"""


def mpy(code, cwd, heap="8M"):
    return subprocess.run(["micropython", "-X", "heapsize=" + heap, "-c", code],
                          cwd=cwd, capture_output=True, text=True)


tmp = tempfile.mkdtemp()
for n in ("leds", "brightness", "hubtype", "nfc_reader", "pn532", "opt3002", "game_tags"):
    shutil.copy(os.path.join(WAND, n + ".py"), tmp)
for d in ("board", "fakes", "wand"):
    for n in os.listdir(os.path.join(ROOT, d)):
        if n.endswith(".py") and n != "main.py":
            shutil.copy(os.path.join(ROOT, d, n), tmp)
r = mpy(RUN, tmp)
print(r.stdout + r.stderr, end="")

BOARD = """
import sys, gc
sys.path.insert(0, ".")
import world, pn532, nfc_reader
def used():
    for _ in range(3): gc.collect()
    return gc.mem_alloc()
class One(world.World):
    def __init__(self): pass
w = One()
w.slide, w.panels, w.keys, w.amp, w.slider_miss_ms, w.game = {"in": "rbi:pitch", "out": "rbo:count"}, {}, {}, world.I2S(), 0, None
a = used()
import config, rules, pictures, epaper, readers, buttons, speaker, station
b = used()
w.power("out"); w.run(3000)
c = used()
print("one screen: code     %6d bytes" % (b - a))
print("one screen: running  %6d bytes (picture 26928, sounds about 10300)" % (c - b))
"""
r = mpy(BOARD, tmp)
print(r.stdout + r.stderr, end="")


def to_compile(path):
    """Smallest heap, in KB, that can read and compile one file."""
    lo, hi = 8, 600
    while hi - lo > 1:
        k = (lo + hi) // 2
        r = mpy("compile(open(%r).read(), 'g', 'exec'); print('ok')" % path, tmp, "%dK" % k)
        lo, hi = (lo, k) if "ok" in r.stdout else (k, hi)
    return hi


print("\nheap needed to compile")
games = os.path.join(WAND, "../games")
rows = [(n, os.path.join(d, n)) for d in (games, os.path.join(WAND, "..")) for n in os.listdir(d)
        if n.endswith(".py") and n not in ("main.py", "boot.py")]
rows = sorted(rows, key=lambda r: -os.path.getsize(r[1]))[:4]
for n, p in [("ruleboard.py", os.path.join(tmp, "ruleboard.py"))] + rows:
    print("  %-18s %4d KB   file %5.1f KB" % (n, to_compile(p), os.path.getsize(p) / 1024))
shutil.rmtree(tmp)
