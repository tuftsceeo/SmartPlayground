"""start_delay.py and start_traffic.py against a made-up wand: python3 tests/test_start.py
CPython only, like the script. The wand here follows its idle loop (Wand Module/main.py): one
message per 450 ms awake and per 100 ms asleep, from a 4096-byte store that drops what does not
fit. It shows that the bench tells a slow wand from a quick one, not what a real wand does."""
import subprocess      # these need the real clock, so before fakes
import statistics
import tempfile
import threading
import types
import fakes
from fakes import check, clock, done
import contextlib
import io
import json
import sys

sys.path.insert(0, fakes.HERE + "/../bench")
# The board's side brings the radio up as it is imported.
sent = []


class Now:
    """The spare board's ESP-NOW, with the wand at the other end."""
    wands = []

    def active(self, on):
        pass

    def config(self, rxbuf):
        pass

    def add_peer(self, mac):
        pass

    def send(self, mac, msg, sync=True):
        msg = msg.encode() if isinstance(msg, str) else msg
        sent.append(msg)
        for w in self.wands:
            if mac in (w.mac, b"\xff" * 6):
                w.hear(msg)
        return not sync or any(w.mac == mac for w in self.wands)

    def recv(self, ms):
        for w in self.wands:
            if w.says:
                return w.mac, w.says.pop(0)
        return None, None


sys.modules["network"] = types.SimpleNamespace(
    STA_IF=0, WLAN=lambda i: types.SimpleNamespace(active=lambda on: None))
sys.modules["espnow"] = types.SimpleNamespace(ESPNow=Now)
import start_delay
import start_traffic
from start_delay import BenchError, Delay

Delay.now = lambda self: clock.ticks_ms() / 1000


class Wand:
    def __init__(self, n=1, games=("rainbow",), filters=False):
        self.mac = bytes([2, 0, 0, 0, 0, n])
        self.games, self.filters = games, filters
        self.store, self.says, self.lines = [], [], []
        self.game = None
        self.next = 0
        self.active_at = clock.ticks_ms()
        self.asleep = False
        self.dropped = 0

    def hear(self, msg):
        if sum(len(m) + 9 for m in self.store) + len(msg) + 9 > 4096:
            self.dropped += 1
        else:
            self.store.append(msg)

    def emit(self, d):
        self.lines.append(json.dumps(d))

    def run(self):
        now = clock.ticks_ms()
        if now < self.next:
            return
        self.next = now + (40 if self.game else 100 if self.asleep else 450)
        if self.filters:                 # the firmware change D1 asks for
            self.store = [m for m in self.store if b"bench_traffic" not in m]
        d = json.loads(self.store.pop(0)) if self.store else {}
        kind = d.get("type")
        if kind == "status_poll":
            self.says.append(json.dumps({"type": "status_report", "kind": "wand"}).encode())
        elif self.game:
            if kind == "stop":
                self.emit({"type": "game_end", "slug": self.game})
                self.game, self.asleep, self.active_at = None, False, now
        elif kind == "start_game":
            if d["name"] in self.games:
                self.game = d["name"]
                self.next = now + 2300
                self.emit({"type": "game_start", "slug": self.game})
            else:
                self.lines.append("  ESP-NOW: ignoring unknown start_game name: 'x'")
        elif not self.asleep and now - self.active_at > 30000:
            self.asleep = True
            self.lines.append("  NFC sleeping (30s idle) -- move or press button to wake")


class Usb:
    def __init__(self, lines=None):
        self.out, self.inn = [] if lines is None else lines, []

    def lines(self):
        got = self.out[:]
        self.out.clear()
        return got

    def send(self, s):
        self.inn.append(s)

    def ask(self, text):
        for w in Now.wands:              # the Dial's own Start, unicast with its class label
            w.hear(b'{"type": "start_game", "name": "rainbow", "cls": "x"}')

    def nap(self):
        for _ in range(50):
            clock.sleep_ms(1)
            self.board.step()
            for w in Now.wands:
                w.run()


def play(wands, rates=(0, 7), tries=6, dial=False, game="rainbow"):
    Now.wands = wands
    usb = Usb()
    usb.board = start_traffic.Traffic(Now(), lambda: usb.inn.pop(0) if usb.inn else ".", usb.out.append)
    t = Delay(usb, Usb(wands[0].lines if wands else []), game, dial=dial)
    why = ""
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            t.run(rates, tries)
        except BenchError as e:
            why = str(e)
    return t, why


SHOW = "-v" in sys.argv
w = Wand()
t, why = play([w])
if SHOW:
    print(t.summary("test"))
d = t.by_rate()
check(not why and len(t.rows) == 12, f"the run ends by itself {why}")
check(d[0]["lost"] == 0 and d[0]["slowest"] < 1, f"without messages Start is quick: {d[0]}")
check(w.dropped > 0 and t.verdict()[0] is False, f"with 7 a second it is late or lost: {d[7]}")
rate = [r["sent"] / ((r["took"] or 35) + 1.5) for r in t.rows if r["rate"] == 7]
check(all(6 < r < 8 for r in rate), f"about 7 a second were sent: {min(rate):.1f} to {max(rate):.1f}")
check(len(start_traffic.TRAFFIC) == 125, f"a message is {len(start_traffic.TRAFFIC)} bytes")
check(not [m for m in sent if b"splat" in m.lower()], "nothing for a Splat is ever sent")
t, why = play([Wand(filters=True)])
check(not why and t.verdict()[0] is True, "a wand that skips the messages passes")
t, why = play([Wand()], dial=True, tries=3)
check(not why and len(t.rows) == 6 and t.by_rate()[0]["lost"] == 0, f"Start pressed by hand on the Dial {why}")
t, why = play([Wand(), Wand(2)])
check("2 wands answered" in why, "two wands: it stops and says so")
check("No wands answered" in play([])[1], "no wand: it stops and says so")
check("no game 'nogame'" in play([Wand()], game="nogame")[1], "a game the wand lacks: it says so")
now = Now()
Now.wands = []
b = start_traffic.Traffic(now, lambda: None, lambda s: None)
for _ in range(25000):
    clock.sleep_ms(1)
    if not b.step():
        break
check(clock.ticks_diff(clock.ticks_ms(), b.heard) == 20000, "the board stops when the laptop is gone")
done("test_start")
