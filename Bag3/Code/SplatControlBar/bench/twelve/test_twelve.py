"""The 12 Splat Test's own programs against each other over a made-up radio:
python3 test_twelve.py. Shows that each kind of loss is sorted right, not what a real C6 does."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE + "/../../tests")
import fakes  # noqa: E402
from fakes import check, clock, done  # noqa: E402
import fake_ble  # noqa: E402
from fake_ble import BLE, RECV, Splat, UUID  # noqa: E402

sys.path.insert(0, HERE + "/..")
sys.path.insert(0, HERE)
import bar_config as cfg  # noqa: E402
import c6_hour  # noqa: E402
import stand_in  # noqa: E402
from judge import judge, summary  # noqa: E402

c6_hour.KEPT = os.devnull
cfg.SPLAT_LIMIT = 12


class Air(BLE):
    def setup(self):
        super().setup()
        self.limit = 12

    def advert(self, s):
        if self.pending or not hasattr(s, "board"):
            super().advert(s)
        elif s.board.advertising and self.scan and self.rnd.below(self.scan[0]) < self.scan[1]:
            self.tell(5, (0, memoryview(s.addr), 0, -50, memoryview(s.board.advertising)))

    def join(self, s):
        super().join(s)
        if hasattr(s, "board"):
            s.board.advertising = None
            s.board.handler(1, (s.conn, 0, s.addr))

    def part(self, s, ms):
        conn = s.conn
        super().part(s, ms)
        if hasattr(s, "board") and s.board.handler:
            s.board.handler(2, (conn, 0, s.addr))

    def gattc_write(self, conn, handle, data, mode=0):
        s = self.of(conn)
        if s and hasattr(s, "board") and handle != RECV + 1:
            if s.here:
                s.board.value = bytes(data)
                s.board.handler(3, (conn, 1))
        else:
            super().gattc_write(conn, handle, data, mode)


class Board:
    """One stand-in's Bluetooth, and its power."""

    def __init__(self, air, number):
        self.air, self.number, self.starts = air, number, 0
        self.splat = Splat(100 + number)
        self.splat.board, self.splat.sleeps = self, False
        air.splats.append(self.splat)
        self.start()

    def start(self):
        self.starts += 1
        self.advertising, self.handler, self.value = None, None, b""
        self.splat.here = True
        self.app = stand_in.StandIn(self, UUID, self.number, self.starts)

    def off(self):
        self.app = self.handler = self.advertising = None
        self.air.leave(self.splat)

    def irq(self, handler):
        self.handler = handler

    def gatts_register_services(self, services):
        return ((1, 2),)

    def gap_advertise(self, us, payload):
        assert len(payload) <= 31
        self.advertising = payload

    def gatts_read(self, handle):
        return self.value

    def gatts_notify(self, conn, handle, data):
        assert len(data) <= 20
        if self.splat.conn is None:
            raise OSError(128)
        if self.splat.listening:
            self.air.later(20 + self.air.rnd.below(30), 18, (conn, RECV, bytes(data)))


class Bench:
    def __init__(self, stand_ins=10, real=2, only=None):
        BLE.one = None
        self.air = Air()
        self.reals = [Splat(i + 1) for i in range(real)]
        for s in self.reals:
            s.sleeps = False
        self.air.splats += self.reals
        self.boards = [Board(self.air, i + 1) for i in range(stand_ins)]
        self.out, self.inn, self.plan = [], [], []
        self.c6 = c6_hour.HourTester(self)
        self.inn.append("only " + " ".join(str(n) for n in (only or list(range(11)))))

    def read(self):
        return self.inn.pop(0) if self.inn else None

    def write(self, s):
        self.out.append(s)

    def at(self, s, what):
        self.plan.append((clock.ticks_ms() + s * 1000, what))
        self.plan.sort(key=lambda p: p[0])

    def run(self, s):
        for _ in range(s * 200):
            clock.sleep_ms(5)
            while self.plan and clock.ticks_ms() >= self.plan[0][0]:
                self.plan.pop(0)[1]()
            self.air.run()
            for b in self.boards:
                if b.app:
                    b.app.step()
            self.c6.step()

    def result(self, minutes=1, **k):
        return judge(self.out, minutes=minutes, **k)


def lose(b, board, back_after=0):
    """The connection ends though the board runs on."""
    s = board.splat
    b.air.part(s, 1)
    if back_after:
        s.here = False
        b.at(back_after, lambda: setattr(s, "here", True))


def told(r):
    return f"{r['verdict']} {r['why']} " + str([(x["number"], x["kind"], x["gone"]) for x in r["losses"]])


def expect(what, b, ok, **k):
    r = b.result(**k)
    good = ok(r)
    check(good, what)
    if not good:
        print(told(r), b.out[-5:])
    return r


b = Bench()
b.run(100)
r = expect("12 devices, nothing happens: pass", b, lambda r: r["verdict"] == "PASS" and r["devices"] == 12
           and r["real"] == 2 and not r["losses"] and not r["missed"] and not r["given_up"])
check(len(r["state"]) == 10 and all(s[3] > 3 and not s[5] for s in r["state"].values()),
      "every stand-in tells its state, with colors taken and no faults")
b.boards[0].app.down = 0
lose(b, b.boards[0])
b.run(20)
r = expect("one drop, quickly back: still a pass", b, lambda r: r["verdict"] == "PASS" and r["drops"] == 1
           and r["losses"][0]["number"] == 1 and r["losses"][0]["gone"] < 10000)
check(r["who"][r["losses"][0]["spot"]]["number"] == 1, "it is back on its own spot")
check(len(r["losses"][0]["others"]) == 11, "the loss says when the other 11 were last heard")
before = len(r["losses"])
b.inn.append("again")
b.run(1)
expect("lines said again change nothing", b, lambda r: len(r["losses"]) == before and not r["bar_restart"])
b.boards[1].off()
b.at(5, b.boards[1].start)
b.run(20)
expect("a stand-in restarts: not a drop", b, lambda r: r["verdict"] == "PASS" and r["drops"] == 1
       and r["restarts"] == 1 and r["losses"][1]["number"] == 2)
lose(b, b.boards[4])
b.run(10)
expect("a second drop: fail", b, lambda r: r["verdict"] == "FAIL" and r["drops"] == 2)
lines = b.out + ["I {}", "R 5 0 0 0 0"]
check(judge(lines, minutes=1)["bar_restart"], "a restart of the bar is noticed")
summary(b.result(), 12, 1)

b = Bench()
b.run(80)
lose(b, b.boards[2], back_after=15)
b.run(30)
expect("one drop, back after 15 s: fail", b, lambda r: r["verdict"] == "FAIL" and r["drops"] == 1)

b = Bench()
b.run(80)
lose(b, b.boards[2])
lose(b, b.boards[3])
b.run(20)
expect("two at the same moment: fail", b, lambda r: r["verdict"] == "FAIL" and r["drops"] == 2)

b = Bench()
b.run(90)
b.boards[5].off()
b.run(20)
expect("never back, cause unknown: counts as a drop", b, lambda r: r["verdict"] == "FAIL"
       and r["losses"][0]["kind"] == "unexplained")
expect("never back, its own count went up: a restart", b, lambda r: r["verdict"] == "PASS"
       and r["restarts"] == 1, counts={6: 2})
expect("a flat battery early leaves the question open", b, lambda r: r["verdict"] == "UNANSWERED",
       counts={6: 2}, minutes=5)

b = Bench()
b.run(80)
lose(b, type("R", (), {"splat": b.reals[0]}))
b.run(10)
expect("a real Splat drops", b, lambda r: r["drops"] == 1 and r["losses"][0]["number"] == 0)

b = Bench(stand_ins=9)
b.run(90)
expect("only 11 devices: unanswered", b, lambda r: r["verdict"] == "UNANSWERED" and r["devices"] == 11)

b = Bench(stand_ins=11, real=3, only=[1, 2, 3])
b.run(30)
expect("only the ones asked for get in", b, lambda r: r["devices"] == 3 and r["real"] == 0)

done("twelve")
