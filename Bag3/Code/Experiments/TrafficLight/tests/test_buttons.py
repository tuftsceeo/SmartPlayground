"""Buttons, simulated. Run: python3 tests/test_buttons.py"""
import time

import tlsim
from tlsim import Pin, wandsim

import buttons as B
import lights as L

check = wandsim.Checker()
RED, YELLOW, GREEN = 1, 2, 18


def new():
    sim, _ = tlsim.fresh()
    return sim, B.Buttons()


def push(n, ms=100, bounce=0):
    """One press with `bounce` extra on/off pairs, 2 ms apart, at each end."""
    for _ in range(bounce):
        Pin.drive(n, 0); time.sleep_ms(2)
        Pin.drive(n, 1); time.sleep_ms(2)
    Pin.drive(n, 0)
    time.sleep_ms(ms)
    for _ in range(bounce):
        Pin.drive(n, 1); time.sleep_ms(2)
        Pin.drive(n, 0); time.sleep_ms(2)
    Pin.drive(n, 1)
    time.sleep_ms(60)


sim, b = new()
check("pins are GPIO 1, 2 and 18", Pin.used == {1, 2, 18}, str(Pin.used))
check("no press at rest", b.take() == [])
for n, name in ((RED, "red"), (YELLOW, "yellow"), (GREEN, "green")):
    push(n)
    check("%s: one press" % name, b.take() == [name])
    push(n, bounce=5)
    check("%s with bounce at both ends: one press" % name, b.take() == [name])
check("each press is reported once", b.take() == [])

Pin.drive(RED, 0)
got = []
for _ in range(200):
    got += b.take()
    time.sleep_ms(50)
check("held for 10 s: one press", got == ["red"] and b.held("red"), str(got))
Pin.drive(RED, 1)
time.sleep_ms(5)
Pin.drive(RED, 0)
time.sleep_ms(5)
check("a 5 ms gap while held (the other switch takes over): no new press", b.take() == [])
Pin.drive(RED, 1)
time.sleep_ms(40)
b.take()
check("released", not b.held("red"))

for _ in range(6):
    push(GREEN, 40)
check("6 quick presses while nobody asks: all 6 kept", b.take() == ["green"] * 6)

Pin.drive(RED, 0); time.sleep_ms(3)
Pin.drive(GREEN, 0); time.sleep_ms(3)
Pin.drive(YELLOW, 0); time.sleep_ms(50)
check("three at once: all three, in order", b.take() == ["red", "green", "yellow"])
for n in (RED, YELLOW, GREEN):
    Pin.drive(n, 1)
time.sleep_ms(50)
b.take()

Pin.drive(RED, 0, irq=False)
check("a dropped interrupt is caught at the next look", b.take() + b.take() == ["red"])
Pin.drive(RED, 1, irq=False)
b.take(); time.sleep_ms(40); b.take()
push(RED)
check("...also a dropped release", b.take() == ["red"])

for _ in range(50):
    push(RED, 5)
check("nobody asks for a long time: the newest 32 are kept", len(b.take()) == 32)

# A card read: the main loop is blocked while a button goes down and up.
sim, b = new()
leds = L.Lights(b)
sim.at(120, lambda: Pin.drive(YELLOW, 0))
sim.at(170, lambda: Pin.drive(YELLOW, 1))
time.sleep_ms(500)
check("a 50 ms press inside a 500 ms blocked loop is not lost", leds.presses() == ["yellow"])
check.finish("all button checks passed (simulated)")
