"""Serial link: python3 tests/test_link.py"""
from fakes import Random, check, clock, done, uart_pair
import bar_config as cfg
import bar_link as L


class Pair:
    def __init__(self):
        self.ua, self.ub = uart_pair()
        self.a, self.b = L.Link(self.ua), L.Link(self.ub, limit=4)
        self.at_a, self.at_b = [], []

    def run(self, ms, a=True, b=True):
        for _ in range(ms):
            if a:
                self.at_a += self.a.poll()
            if b:
                self.at_b += self.b.poll()
            clock.sleep_ms(1)
        return self

    def fresh(self):
        self.at_a, self.at_b = [], []


def noise(seed, percent, how):
    r = Random(seed)

    def hurt(d):
        if r.below(100) >= percent:
            return d
        if how == "lose":
            return b""
        i = r.below(len(d))
        if how == "cut":
            return d[:i]
        return d[:i] + bytes([d[i] ^ (1 << r.below(8))]) + d[i + 1:]
    return hurt


check(L.crc16(b"123456789") == 0x29B1, "CRC matches the published check value")
f = L.frame(L.CMD, 7, b"\xA5\x5A\xA5")
p = L.Parser()
got = []
for byte in b"\xA5\xA5" + f + b"\xA5" + f + b"ESP-ROM:esp32c6-20220919\r\n" + f:
    got += p.feed(bytes([byte]))
check(got == [(L.CMD, 7, b"\xA5\x5A\xA5")] * 3, "frames survive junk, boot text and byte-by-byte arrival")
p = L.Parser()
got = p.feed(b"\xA5\x5A\x04\x01\x20" + f + f)
got += p.feed(b"x" * 40)
check(len(got) == 2, "a broken header does not swallow the frames after it")
r = Random(5)
p = L.Parser()
got = p.feed(bytes([r.below(256) for _ in range(50_000)]))
check(not got and len(p._buf) < 140, "50,000 random bytes give no message")

t = Pair().run(20)
check(t.a.up and t.b.up and ("up", b"") in t.at_a and ("up", b"") in t.at_b, "both ends come up")
check(t.a.peer_limit == 4, "main learns how many Splats the other board can hold")
t.fresh()
for i in range(40):
    t.a.send(L.CMD, bytes([i]))
    t.b.send(L.EVENT, L.pack_event(i % 12, True, i))
t.run(200)
check([d[0] for k, d in t.at_b] == list(range(40)) and len(t.at_a) == 40 and not t.a.resends, "messages arrive in order, none repeated")

for how in ("lose", "flip", "cut"):
    t = Pair().run(20)
    t.fresh()
    t.ua.tx.hurt, t.ub.tx.hurt = noise(1, 20, how), noise(2, 20, how)
    for i in range(300):
        while not t.a.send(L.CMD, bytes([i & 255, i >> 8])):
            t.run(1)
        while not t.b.send(L.EVENT, L.pack_event(i % 12, i & 1, i)):
            t.run(1)
        t.run(5)
    t.ua.tx.hurt = t.ub.tx.hurt = None
    t.run(1500)
    cmds = [d[0] | d[1] << 8 for k, d in t.at_b if k == L.CMD]
    evs = [d[2] for k, d in t.at_a if k == L.EVENT]
    check(cmds == list(range(300)) and evs == [i & 255 for i in range(300)],
          f"20% {how}: 300 commands and 300 presses arrive once each, in order ({t.a.resends} resent)")

t = Pair().run(20)
t.fresh()
for i in range(12):
    t.b.send(L.EVENT, L.pack_event(i, True, 1))
n = 0
while len(t.at_a) < 12:
    t.run(1)
    n += 1
check(n <= 5, f"12 presses at once arrive in {n} ms")

t = Pair().run(20)
t.fresh()
for i in range(50):
    t.a.send(L.CMD, bytes([0, i]), key="color0")
    t.a.send(L.CMD, bytes([1, i]), key="color1")
check(t.a.waiting() == 2, "a newer color replaces one that has not left")
t.run(50)
check([bytes(d) for k, d in t.at_b] == [b"\x00\x31", b"\x01\x31"], "and only the newest arrives")
full = [t.a.send(L.CMD, b"x") for _ in range(cfg.LINK_QUEUE_MAX + 5)]
check(full.count(False) == 5, "a full queue says so")

t = Pair().run(20)
t.a.send(L.CMD, b"old")
t.b = L.Link(t.ub, limit=4)      # the Bluetooth board restarts
t.ub.tx.put(b"ESP-ROM:esp32c6-20220919\r\nboot:0x6c\r\n\x03\xA5")
t.fresh()
t.run(60)
check(t.a.up and t.b.up and t.a.restarts == 1, "Bluetooth board restarts: the link returns within 60 ms")
check(("up", b"") in t.at_a and not [k for k, d in t.at_b if k == L.CMD], "main is told to send everything again, old commands are dropped")
t.a.send(L.SPOTS, L.pack_spots([b"\xABB\x00\x00~\xB6"] + [None] * 11))
t.run(20)
sp = [L.unpack_spots(d) for k, d in t.at_b if k == L.SPOTS][0]
check(sp == [b"\xABB\x00\x00~\xB6"] + [None] * 11, "the 12 addresses fit one message")

t.a = L.Link(t.ua)               # main restarts
t.fresh()
t.run(60)
for i in range(3):
    t.b.send(L.EVENT, L.pack_event(i, True, i))
t.run(50)
check(t.b.restarts == 1 and [d[0] for k, d in t.at_a if k == L.EVENT] == [0, 1, 2], "main restarts: presses flow again")

t.ub.tx.cut = True
t.run(cfg.LINK_SILENT_MS - 300)
check(t.a.up, "a short silence is no fault")
t.run(400)
check(not t.a.up and not t.a.send(L.CMD, b"x"), "3 s of silence takes the link down")
t.ub.tx.cut = False
t.fresh()
t.run(400)
check(t.a.up and ("up", b"") in t.at_a and t.a.restarts == 0, "and it recovers without a restart")
t.a.send(L.CMD, b"after")
t.run(50)
check([d for k, d in t.at_b if k == L.CMD] == [b"after"], "with nothing repeated")
t.run(cfg.LINK_SILENT_MS + 500, b=False)
check(not t.a.up, "a hung board is noticed")

leds = bytes(range(42))


def busy_pair(ms, t, a=True, b=True):
    """Both boards keep sending, as they do in play. Sends come before poll()."""
    for i in range(ms // 5):
        if a:
            t.a.send(L.CMD, b"c", key="c")
        if b:
            t.b.send(L.EVENT, L.pack_event(0, True, i))
            t.b.send_now(L.STATE, L.pack_state(i % 4, "ready", False, 0, leds))
        t.run(5, a, b)


stuck = []
long = cfg.LINK_SILENT_MS + 500
for how in ("from bluetooth", "from main", "both ways", "main hangs", "bluetooth hangs"):
    for ms in (300, long):
        for shift in range(0, 250, 50):
            t = Pair().run(20)
            busy_pair(500 + shift, t)
            t.ub.tx.cut = how in ("from bluetooth", "both ways")
            t.ua.tx.cut = how in ("from main", "both ways")
            busy_pair(ms, t, how != "main hangs", how != "bluetooth hangs")
            t.ua.tx.cut = t.ub.tx.cut = False
            busy_pair(600, t)
            t.fresh()
            busy_pair(100, t)
            if not (t.a.up and t.b.up and [k for k, d in t.at_a if k == L.EVENT] and [k for k, d in t.at_b if k == L.CMD]):
                stuck.append((how, ms, shift))
check(not stuck, f"after 50 cuts and hangs with both boards sending, the link is back within 0.6 s {stuck[:2] or ''}")
t = Pair().run(20)
t.fresh()
for i in range(20):              # GAMES.md: a game may tick only once a second
    t.run(1000, a=False)
    t.a.send(L.CMD, bytes([i]))
    t.run(30)
check(len([k for k, d in t.at_b if k == L.CMD]) == 20, "a loop that comes by once a second loses no color")
for spot, state, pressed, count, l in [L.unpack_state(L.pack_state(11, "ready", True, 300, leds))]:
    check((spot, state, pressed, count, l) == (11, "ready", True, 44, leds), "STATE carries one spot and its 14 LEDs")
t = Pair().run(20)
before = t.ub.tx.sent
for _ in range(4):
    for s in range(12):
        t.b.send_now(L.STATE, L.pack_state(s, "ready", False, 0, leds))
        t.run(20)
rate = (t.ub.tx.sent - before) / 0.96
check(rate < 92_160 * 0.05, f"12 spots of STATE four times a second use {rate / 921.6:.1f}% of the wire")
other, L.VERSION = L.VERSION, 2
t.b = L.Link(t.ub)
t.b._hello()
L.VERSION = other
t.a.poll()
check(not t.a.up and t.a.peer_version == 2, "boards with different versions do not talk")
done("link")
