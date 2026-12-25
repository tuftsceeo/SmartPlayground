"""link_limit.py, c6_limit.py and pretend_splats.py against each other, over a made-up
radio: python3 tests/test_limit.py. CPython only, like the script. It shows that the bench
notices each kind of failure, not what a real C6 does."""
import subprocess      # these need the real clock, so before fakes
import statistics
import tempfile
import threading
import types
import fakes
from fakes import check as _check, clock, done
import fake_ble
from fake_ble import BLE, RECV, Splat, UUID
import contextlib
import io
import sys

sys.path.insert(0, fakes.HERE + "/../bench")
import bar_config as cfg
import c6_limit
import link_limit
from splat_api import COLOR_RGB
import pretend_splats


def check(what, ok, detail=""):
    _check(ok, what)
    if not ok:
        print(detail)


WHITE = tuple(COLOR_RGB["turnwhite"])
link_limit.HOLD_MARK_S, link_limit.HOLD_S = 8, 3      # shorter, for the test only
link_limit.JOIN_S = 15


class Air(BLE):
    """The C6's side, with pretend boards on the other end."""

    def setup(self):
        super().setup()
        self.limit = 12
        self.named = self.unnamed = 0
        self.drop_at = self.drop_held = self.lose_at = None
        self.stuck_at = None
        self.buffers = None                  # send buffers all Splats share; None = plenty
        self.stuck = 0                       # those waiting for a Splat out of range

    def config(self, addr_mode):
        assert not self.scan and not self.pending, "address changed while the radio was busy"
        self.named += 1

    def live(self):
        return sum(1 for s in self.splats if s.conn is not None)

    def advert(self, s):
        if self.pending or not hasattr(s, "board"):
            if self.stuck_at and self.live() >= self.stuck_at:
                return                       # heard, but the connect never completes
            super().advert(s)
        elif self.scan and self.rnd.below(self.scan[0]) < self.scan[1]:
            self.tell(5, (1, memoryview(s.addr), 0, -50, memoryview(s.payload)))

    def join(self, s):
        super().join(s)
        if hasattr(s, "board"):
            s.board.advertising = None
            s.board.handler(1, (s.conn, 0, s.addr))

    def part(self, s, ms):
        conn = s.conn
        self.stuck = 0
        super().part(s, ms)
        if hasattr(s, "board"):
            s.board.handler(2, (conn, 0, s.addr))
            self.splats.remove(s)

    def gattc_write(self, conn, handle, data, mode=0):
        s = self.of(conn)
        if self.buffers and self.stuck >= self.buffers:
            raise OSError(12)
        if s and not s.here:
            self.stuck += 1
        if s and hasattr(s, "board") and handle != RECV + 1:
            s.board.value = bytes(data)
            s.board.handler(3, (conn, 1))
        else:
            super().gattc_write(conn, handle, data, mode)


class Board:
    """The Bluetooth of one pretend board."""
    made = 0

    def __init__(self, air, holds):
        self.air, self.holds = air, holds
        self.advertising = None
        self.value = b""
        self.addr = None

    def active(self, on):
        pass

    def irq(self, handler):
        self.handler = handler

    def gatts_register_services(self, services):
        (uuid, chars), = services
        assert uuid == UUID(0xFFF0) and [c[0].v for c in chars] == [0xFFF3, 0xFFF4]
        return ((1, 2),)

    def config(self, addr_mode):
        assert self.advertising is None
        Board.made += 1
        self.addr = bytes([0xC0, 9, 9, 9, Board.made >> 8, Board.made & 255])

    def mine(self):
        return [s for s in self.air.splats if getattr(s, "board", None) is self and s.conn is not None]

    def gap_advertise(self, us, payload):
        assert len(payload) <= 31
        if len(self.mine()) >= self.holds:
            raise OSError(12)
        s = Splat(1)
        s.addr, s.board, s.payload, s.sleeps = self.addr, self, payload, False
        self.advertising = s
        self.air.splats.append(s)

    def gatts_read(self, handle):
        return self.value

    def gatts_notify(self, conn, handle, data):
        s = self.air.of(conn)
        assert s in self.mine()
        if data[0] == 3 and self.air.lose_at and self.air.live() >= self.air.lose_at:
            self.air.lose_at = None
            return
        if s.listening:
            self.air.later(20 + self.air.rnd.below(30), 18, (conn, RECV, bytes(data)))


class Bench:
    """The USB link, and time."""

    def __init__(self, boards, real=0, holds=4, crash_at=None, **air):
        BLE.one = None
        self.air = Air()
        for k, v in air.items():
            setattr(self.air, k, v)
        self.plan = []
        self.asleep = [Splat(i + 1, awake=False) for i in range(real)]
        self.air.splats += self.asleep
        self.faults = []
        self.boards = []
        self.usb = []                # what the laptop keeps of each board
        for _ in range(boards):
            keep = types.SimpleNamespace(gaps=[])
            self.usb.append(keep)
            self.boards.append(pretend_splats.Pretend(
                Board(self.air, holds), 4, UUID, lambda line, keep=keep: self.said(line, keep)))
        self.out, self.inn, self.dead, self.crash_at = [], [], False, crash_at
        cfg.SPLAT_LIMIT = 12
        self.c6 = c6_limit.LimitTester(self)

    def read(self):
        return self.inn.pop(0) if self.inn else None

    def write(self, s):
        self.out.append(s)

    def lines(self):
        got, self.out = self.out, []
        return got

    def send(self, s):
        self.inn.append(s)

    def told(self, text):
        if "Tap ONE" in text:
            self.asleep.pop(0).tap()
        elif "Now carry it away" in text and not self.stays:
            self.plan.append((clock.ticks_ms() + 5000, lambda: self.air.leave(self.white)))
        elif "Bring it back" in text:
            self.plan.append((clock.ticks_ms() + 5000, lambda: self.air.come_back(self.white)))

    stays = False

    def said(self, line, keep):
        self.faults.append(line)
        if line.startswith("S "):
            keep.gaps.append(int(line.split()[6]))

    def ask(self, text):
        for _ in range(40):
            self.nap()
        if "WHITE" in text:
            self.white, = [s for s in self.air.splats if s.color == WHITE]
        return ""

    def nap(self):
        for _ in range(50):
            clock.sleep_ms(1)
            while self.plan and clock.ticks_ms() >= self.plan[0][0]:
                self.plan.pop(0)[1]()
            self.air.run()
            for b in self.boards:
                b.step()
            if (self.air.drop_at and self.air.live() >= self.air.drop_at
                    or self.air.drop_held and self.c6.connected() >= self.air.drop_held):
                self.air.drop_at = self.air.drop_held = None
                self.air.part([s for s in self.air.splats if s.conn is not None][2], 1)
            if self.dead:
                continue
            if self.crash_at and self.c6.connected() >= self.crash_at:
                self.dead = True
                continue
            self.c6.heard = clock.ticks_ms()
            self.c6.step()
            if self.c6.done:
                sleep, clock.sleep_ms = clock.sleep_ms, lambda ms: (sleep(ms), self.air.run())
                self.c6.stop()
                clock.sleep_ms = sleep
                self.dead = True


class Heard(io.StringIO):
    def write(self, s):
        self.bench.told(s)
        return super().write(s)


SHOW = "-v" in sys.argv


def play(boards, target, real=0, carry=False, stays=False, **k):
    out = Heard()
    out.bench = usb = Bench(boards, real, **k)
    usb.stays = stays
    t = link_limit.Limit(usb, target - real, target, boards=usb.usb)
    with contextlib.redirect_stdout(out):
        try:
            t.run()
            if carry:
                t.carry()
            t.finish()
        except link_limit.BenchError as e:
            t.failure = str(e)
    text = t.summary("test")
    print(f"--- {boards} boards, {real} real, {k}: {text.splitlines()[4]}")
    if SHOW:
        print(text)
    return t, usb, text


t, usb, text = play(3, 12)
check("12 pretend Splats: held", t.held() == 12 and not t.failure and "**PASS" in text, text)
check("12: judged at 5, 8 and 12", all(f"{n} Splats for" in text for n in (5, 8, 12)))
check("12: presses arrived", sum(r["presses"] for r in t.rows) > 50 and not t.missed)
check("12: the address changed before each connect", usb.air.named >= 12, usb.air.named)
check("12: no fault on the boards", not [f for f in usb.faults if f[0] == "F"], usb.faults[:3])
check("12: one left and one took its place", "a Splat was back on its spot after" in text)

t, usb, text = play(2, 5, limit=4)
check("stock firmware: 4 held, the 5th refused", t.held() == 4 and "ENOMEM" in t.failure, t.failure)

t, usb, text = play(1, 6, real=2)
check("4 pretend and 2 real Splats: held", t.held() == 6 and not t.failure, text)
check("real Splats keep the C6's address", usb.air.named < usb.air.connects, usb.air.connects)

for when in ("drop_at", "drop_held"):        # while the 8th joins, or after
    t, usb, text = play(2, 8, **{when: 8})
    check(f"a dropout at 8 fails ({when})",
          t.failure and "at 8" in t.failure and "1 dropped out" in text, text)
t, usb, text = play(2, 8, drop_held=6)
check("a dropout between the marks fails", t.held() == 5 and "at 6" in t.failure, text)

t, usb, text = play(2, 8, lose_at=8)
check("one press message missing fails", t.failure and "at 8" in t.failure and "1 press messages" in text, text)

t, usb, text = play(3, 9, stuck_at=6)
check("connects that never complete", t.held() == 6 and "none completed" in t.failure, t.failure)

t, usb, text = play(2, 8, holds=3)
check("too few pretend Splats is not blamed on the C6",
      t.held() == 6 and "not the C6's limit" in t.failure, t.failure)
check("the boards say so", any("advert refused with 3 links" in f for f in usb.faults))

t, usb, text = play(2, 8, crash_at=7)
check("a C6 that dies is noticed", "silent" in t.failure and "**FAIL" in text, t.failure)

# The light show while one real Splat is carried away.
for boards, real in ((0, 2), (0, 4), (2, 4)):
    n = boards * 4 + real
    t, usb, text = play(boards, n, real=real, carry=True)
    check(f"light show, {n} Splats: nothing missed with plenty of buffers",
          "**PASS" in text and len(t.phases) == 5 and not any(p["missed"] for p in t.phases), text)
    check(f"light show, {n}: a color every 200 ms", all(200 <= p["gap"] < 300 for p in t.phases), t.phases)
    t, usb, text = play(boards, n, real=real, carry=True, buffers=10)
    p = {p["name"]: p for p in t.phases}
    check(f"light show, {n}: shared buffers that fill up are noticed",
          "**FAIL" in text and p["being carried away"]["missed"] and p["being carried away"]["refused"]
          and not p["all in range"]["missed"] and not p["all in range"]["refused"], text)
t, usb, text = play(0, 2, real=2, carry=True, stays=True)
check("light show: a Splat that never leaves is said", "never lost" in text or "FAIL**: the carried" in text, text)

# The real main(), with mpremote, the boards and the USB link made up.
import os
import four_splats
said, root = [], tempfile.mkdtemp()


def mpremote(port, *args, resume=True, timeout=60):
    said.append((port, *args))
    if args[0] == "exec" and "uname" in args[1]:
        return "SB 1.28.0 | Splat bar BT 12-link with ESP32C6 | ['boot.py', 'lib']\n"
    if args[0] == "fs":
        assert args[-1] == ":/barbench/" and all(os.path.isfile(f) for f in args[2:-1]), args
        said.append(sorted(os.path.basename(f) for f in args[2:-1]))
    if args[0] == "run":
        said.append(open(args[-1]).read())
    return ""


class FakeBoard:
    def __init__(self, port, count, path, folder, number):
        boards.append((port, count))

    def started(self):
        pass

    def stop(self):
        boards.append("stopped")


boards = []
four_splats.mpremote = link_limit.mpremote = mpremote
four_splats.time = types.SimpleNamespace(sleep=lambda s: None)
link_limit.time = types.SimpleNamespace(strftime=lambda f: "test")
link_limit.HERE, here = root, link_limit.HERE
link_limit.Board = FakeBoard
usb = Bench(2)
usb.close = lambda: None
link_limit.Usb = lambda port: usb
sys.argv = ["link_limit.py", "--port", "UNDER", "--pretend", "A", "B", "--target", "5", "--interval", "75"]
with contextlib.redirect_stdout(io.StringIO()) as out:
    link_limit.HERE = here
    os_makedirs, os.makedirs = os.makedirs, lambda p: None
    real_open = open
    link_limit.open = lambda p, *a, **k: real_open(os.path.join(root, os.path.basename(p)), *a, **k)
    try:
        code = link_limit.main()
    finally:
        os.makedirs = os_makedirs
files = next(x for x in said if isinstance(x, list))
start = next(x for x in said if isinstance(x, str))
check("main: 5 held, exit code 0", code == 0, out.getvalue())
check("main: the right files go to the C6", files == sorted(
    ["bar_config.py", "bar_splats.py", "c6_four.py", "c6_limit.py", "ble_splat.py",
     "splat_link.py", "splat_api.py"]), files)
check("main: the C6 starts c6_limit", start.endswith("import c6_limit\nc6_limit.run(12, 75)\n")
      and "c6_four" not in start.split("sys.path")[1], start)
check("main: each board acts as its share, and is reset", boards == [("A", 4), ("B", 1), "stopped", "stopped"], boards)
check("main: the C6 is reset at the end", said[-1] == ("UNDER", "reset"), said[-1])
check("main: results are saved", {"summary.md", "results.json", "raw.txt"} <= set(os.listdir(root)))
said.clear()
with contextlib.redirect_stdout(io.StringIO()):
    four_splats.prepare("P", False)
check("four_splats still copies its 6 files", len(next(x for x in said if isinstance(x, list))) == 6, said)
done("test_limit")
