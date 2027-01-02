"""The two-board bench and both boot files, without boards: python3 tests/test_two_boards.py"""
import subprocess            # these need the real clock, so before fakes
from fake_boards import World, game, tmp
import fakes
from fakes import check, clock, done, machine
import contextlib
import io
import json
import os
import sys
import bar_config as cfg

sys.path.insert(0, fakes.HERE + "/../bench")
machine.reset_cause = lambda: 1
sys.modules["esp32"] = type(sys)("esp32")
import bar_bench
clock.strftime = lambda f: "made_up"
import two_boards
from two_boards import Test, files_for

with open(fakes.HERE + "/../bench/barbench.py") as f:
    game("barbench", f.read())


bar_bench.memory = lambda: {"py": 90000, "idf": 80000, "block": 40000, "least": 70000}


class Bench(bar_bench.Bench):
    """The other board runs inside the main board's sleep here, so it can't hang by itself."""
    world = None

    def command(self, line):
        if not self.main and line == "hang":
            self.world.bt_hangs = True
        elif not self.main and line == "quiet":
            self.board.step = self.board.dog.feed
        else:
            super().command(line)


class FakePort:
    def __init__(self):
        self.out, self.inn = [], []

    def lines(self):
        got, self.out = self.out, []
        return got

    def send(self, s):
        self.inn.append(s)
        return True


def bench(splats=12, want=12, minutes=1, each=None, wire=True, **more):
    w = World(splats=splats, bare=True, step_ms=3)
    Bench.world = w
    ports = {"main": FakePort(), "bt": FakePort()}

    def boot(board):
        p = ports["main" if hasattr(board, "far") else "bt"]
        p.inn.clear()
        Bench(board, lambda: p.inn.pop(0) if p.inn else None, lambda s: p.out.append(s))
    w.on_boot = boot
    if not wire:
        w.pin.value = lambda v: None
    next_tap = [0, 0]

    def taps(now):
        if w.bt and w.main and w.main.running and now >= next_tap[0]:
            next_tap[0] = now + 150
            next_tap[1] += 1
            i = next_tap[1]
            w.ble.press(w.ble.splats[i // 2 % splats], i % 2 == 0)
    w.every_ms.append(taps)
    if each:
        w.every_ms.append(lambda now: each(w, now))
    talk = io.StringIO()
    with contextlib.redirect_stdout(talk):
        t = Test(ports, want, minutes, 4, now=lambda: clock.ticks_ms() / 1000, nap=lambda: w.run(20), **more)
        t.run()
    return w, t, {name: ok for name, ok, _ in t.parts}, talk.getvalue()


print("# The boot files")
for board, name in (("main", "bar_main"), ("bt", "bar_bluetooth")):
    names = [os.path.basename(p) for p in files_for(board)]
    check(name + ".py" in names and len(set(names)) == len(names) and "stdin_drain.py" in names,
          f"{two_boards.NAME[board]}: {len(names)} files are copied")
code = """
import sys
sys.path.insert(0, 'tests')
import types
import select
import fakes, fake_air, fake_ble
from fakes import *
class Pin:
    IN, OUT, PULL_UP, OPEN_DRAIN = 0, 1, 2, 7
    log = []
    def __init__(self, n, *a, **k): self.n = n; Pin.log.append((n, a, k))
    def value(self, v=None): Pin.log.append((self.n, v))
machine.Pin = Pin
machine.PWRON_RESET, machine.reset_cause = 1, lambda: 1
class RTC:
    kept = b''
    def memory(self, d=None):
        if d is None: return RTC.kept
        RTC.kept = d
machine.RTC = RTC
machine.SoftI2C = lambda **k: Bus()
machine.UART = lambda *a, **k: uart_pair()[0]
sys.modules['neopixel'] = types.SimpleNamespace(NeoPixel=lambda pin, n: Pixels(n))
sys.modules['espnow'].ESPNow = lambda: E()
class E:
    def active(self, *a): return True
    def config(self, *a, **k): pass
    def add_peer(self, *a): pass
    def send(self, *a): return True
    def irecv(self, t): return None, None
fake_air.WLAN.mac = b'123456'
fake_air.WLAN.disconnect = lambda self: None
sys.modules['stdin_drain'] = types.SimpleNamespace(Drainer=lambda: types.SimpleNamespace(tick=lambda: None))
import game_store, bar_watchdog, tempfile
game_store.GAMES_DIR = sys.argv[2]
n = [0]
real = clock.sleep_ms
def sleep_ms(ms):
    n[0] += 1
    real(ms)
    if n[0] == 300: raise KeyboardInterrupt
clock.sleep_ms = sleep_ms
src = open(sys.argv[1]).read()
try:
    exec(compile(src, sys.argv[1], 'exec'), {})
except KeyboardInterrupt:
    print('RAN', bool(WDT.now), Pin.log[:4])
"""
for board in ("main", "bluetooth"):
    p = subprocess.run([sys.executable, "-c", code, f"boards/{board}/main.py", tmp + "/games"],
                       cwd=fakes.HERE + "/..", capture_output=True, text=True)
    check("RAN True" in p.stdout and "WARN" not in p.stdout, f"boards/{board}/main.py starts the program and its watchdog"
          + ("" if "RAN True" in p.stdout else "\n" + p.stdout[-800:] + p.stderr[-800:]))

print("# The reset wire is quiet while the script works")


class Boards:
    """mpremote's end: when the main board's program runs, and what is done to the other meanwhile."""

    def __init__(self, programs):
        self.main_py = {"M": programs, "B": programs}
        self.runs = dict(self.main_py)
        self.log, self.bad = [], []

    def mpremote(self, port, *args, resume=True, timeout=60):
        text = " ".join(args)
        if port == "B" and self.runs["M"]:
            self.bad.append(text[:60])
        self.log.append((port, args[0], text))
        if args[0] == "exec":
            self.runs[port] = False      # Ctrl-C
            if "remove('/main.py')" in text or "'/main.py', " in text:
                self.main_py[port] = False
            if "uname" in text:
                name = "Splat bar BT 12-link with ESP32-C6" if port == "B" else "Seeed XIAO ESP32C6 ESP32-C6"
                return f"SB 1.28.0 | {name} | {two_boards.OURS if self.main_py[port] else ''}\n"
        elif args[-1] == ":/main.py":
            self.main_py[port] = True
        elif args[0] == "reset":
            self.runs[port] = self.main_py[port]
        return ""


class NoTest:
    def __init__(self, ports, *a):
        self.ports, self.parts = ports, []
        self.run = lambda: None
        self.save = lambda runs, facts: runs


real = two_boards.mpremote, two_boards.Test, sys.argv
two_boards.Test = NoTest
for programs in (False, True):
    for more in ([], ["--keep"], ["--remove"]):
        b = Boards(programs)
        two_boards.mpremote = b.mpremote
        sys.argv = ["two_boards.py", "--main", "M", "--bt", "B"] + more
        with contextlib.redirect_stdout(io.StringIO()):
            code = two_boards.main()
        want = programs if more == ["--keep"] else not more
        check(code == 0 and not b.bad and b.runs == {"M": want, "B": want},
              f"{'the program is there' if programs else 'empty boards'} {' '.join(more)}: "
              f"the main board's program never runs while the Bluetooth board is worked on {b.bad}")
check("Pin(1, machine.Pin.IN)" in b.log[0][2] and b.log[0][0] == "M", "and the first thing is to let go of the wire")
two_boards.mpremote, two_boards.Test, sys.argv = real

print("# A good run")
w, t, ok, text = bench()
check(len(ok) == 13 and all(ok.values()), f"all 13 parts pass: {[k for k in ok if not ok[k]]}")
if not all(ok.values()):
    print(text[-3000:])
check(w.bt_boots == 3 and w.main_boots == 2 and len(w.pin.pulses) == 1, "two watchdog restarts and one by the reset wire")
n = sum(e[2] == "press" and e[1] == "main" for e in t.events)
check(n > 150, f"{n} presses are in the results")
facts = ["made up"]
d = t.save(tmp + "/runs", facts)
with open(d + "/results.json") as f:
    check(len(json.load(f)["seconds"]) > 100, "results are saved")
with open(d + "/summary.md") as f:
    check("| PASS | Reset wire |" in f.read(), "and a summary")

print("# It finds what is wrong")


def leave(w, now):
    if w.main and w.main.running and not w.ble.splats[3].conn is None and not hasattr(w, "left"):
        w.left = now
        w.ble.leave(w.ble.splats[3])
    elif hasattr(w, "left") and now - w.left > 8000:
        w.ble.come_back(w.ble.splats[3])
        w.left = 1 << 60


w, t, ok, text = bench(each=leave, restarts=False)
check([k for k in ok if not ok[k]] == ["No drops"] and "a Splat is GONE" in text, "a drop, with its time")


def crash(w, now):
    if w.main and w.main.running and w.main_boots == 1:
        w.main_reset_at = now


w, t, ok, text = bench(each=crash, restarts=False)
check(not ok["No restarts"], "a restart nobody asked for")
w, t, ok, text = bench(splats=4, want=4, wire=False)
check([k for k in ok if not ok[k]] == ["Reset wire"], "a missing reset wire")
check(ok["Joining"], "it runs with 4 Splats too")


def cut(w, now):
    w.u_bt.tx.cut = True


w, t, ok, text = bench(each=cut)
check(ok == {"Start": False} and "D6, D7 and GND" in text, "a broken serial cable")

done("two boards")
