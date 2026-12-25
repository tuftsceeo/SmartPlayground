"""Checks roomsim's radio one feature at a time. No firmware, no real sleeps.

Run: python3 tools/devtests/test_roomsim.py
"""
import random
import sys

import roomsim

A, B, ALL = b"\xaa" * 6, b"\xbb" * 6, roomsim.BCAST
bad = 0


def check(name, ok, got=""):
    global bad
    bad += not ok
    print("%s  %s %s" % ("ok  " if ok else "FAIL", name, got))


def pair(**kw):
    k = roomsim.Clock()
    air = roomsim.Air(k, random.Random(1), **kw)
    radios = [roomsim.Radio(air, m) for m in (A, B)]
    nows = [roomsim._espnow_module(r).ESPNow() for r in radios]
    for e in nows:
        e.active(True)
    for m in (B, ALL):
        nows[0].add_peer(m)
    return k, air, radios, nows


def send_many(n, dst=ALL, size=100, gap=4, **kw):
    k, air, (ra, rb), (a, b) = pair(**kw)
    oks = 0
    for i in range(n):
        oks += bool(a.send(dst, b"x" * size, dst != ALL))
        k.wait(gap)
        while kw and b.any():
            b.irecv(0)
    k.wait(200)
    while kw and b.any():
        b.irecv(0)
    k.close()
    return ra, rb, oks


_, rb, _ = send_many(2000, loss=0.1)
check("10% loss on broadcasts", 0.88 < rb.got / 2000 < 0.92, rb.got)
_, rb, oks = send_many(500, dst=B, loss=0.1)
check("one-to-one frames are retried", rb.got == oks == 500, rb.got)
_, rb, _ = send_many(2000, dup=0.1)
check("10% duplicates", 1.08 < rb.got / 2000 < 1.12, rb.got)
_, rb, _ = send_many(200, size=250)
check("default buffer holds two 250-byte frames", (len(rb.rx), rb.dropped) == (2, 198), len(rb.rx))
_, rb, oks = send_many(5, dst=B, size=250)
check("a full buffer drops a frame its sender saw acknowledged", oks == 5 and rb.dropped == 3)

k, air, (ra, rb), (a, b) = pair(delay_ms=50)
seen = []
for i in range(40):
    t = k.now
    a.send(ALL, b"%d" % i, False)
    b.irecv(200)
    seen.append(k.now - t)
k.close()
check("delay is spread up to 50 ms", max(seen) < 52 and max(seen) - min(seen) > 30, "%.0f-%.0f ms" % (min(seen), max(seen)))

k, air, (ra, rb), (a, b) = pair()
t = k.now
a.send(B, b"x" * 250)
check("250 bytes take about 2.5 ms on the air", 2.4 < k.now - t < 3.4, "%.1f ms" % (k.now - t))
k.close()

k, air, (ra, rb), (a, b) = pair()
sent = 0
try:
    for i in range(20):
        a.send(ALL, b"x" * 250, False)
        sent += 1
except OSError:
    pass
check("the send queue refuses a ninth waiting frame", sent == 8, sent)
k.close()

k, air, (ra, rb), (a, b) = pair()
b.active(False)
check("no acknowledgement from a radio that is off", a.send(B, b"x") is False)
k.close()


def room_trace():
    room = roomsim.Room(3, loss=0.02)
    room.add_wand("98:A3:16:80:00:04")
    h = room.add_hub("10:51:DB:50:10:20")
    room.wait(8000)
    h.cmd("fleet.scan")
    room.wait(7000)
    out = [(t, str(e)) for t, e in h.events]
    room.close()
    return out


x = room_trace()
check("the same seed gives the same run", x == room_trace(), "%d events" % len(x))
sys.exit(1 if bad else 0)
