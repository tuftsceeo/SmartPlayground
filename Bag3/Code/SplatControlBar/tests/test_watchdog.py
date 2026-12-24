"""Watchdog and crash restart: python3 tests/test_watchdog.py"""
import fakes
from fakes import Reset, WDT, check, clock, done
import bar_config as cfg
import bar_watchdog as W

W.CRASH_LOG = fakes.HERE + "/_crash_test.txt"
W.NO_WDT = fakes.HERE + "/_no_wdt_test"
calls = []


def started():
    d = W.Watchdog()
    d.start()
    return d


def ends(main):
    """How run() ended: 'reset' or 'prompt'."""
    try:
        W.run(main, started(), lambda: calls.append("drop splats"))
    except Reset:
        return "reset"
    except KeyboardInterrupt:
        return "prompt"


def crash(dog):
    raise ValueError("boom")


def busy(dog):
    for _ in range(100):
        clock.sleep_ms(500)
        dog.feed()
        if WDT.now.expired():
            raise AssertionError("reset while being fed")


def ctrl_c(dog):
    raise KeyboardInterrupt


check(ends(crash) == "reset" and calls == ["drop splats"], "a crash drops the Splats, then restarts the board")
with open(W.CRASH_LOG) as f:
    text = f.read()
check("ValueError: boom" in text, "and leaves the reason in a file")
opened = []
real_open = open


def spy(path, mode="r"):
    opened.append(mode)
    return real_open(path, mode)


W.open = spy
ends(crash)
check("w" not in opened, "the same crash again is not written again")
calls.clear()
check(ends(busy) == "reset", "a main loop that returns restarts the board")
calls.clear()


def full(e):
    raise MemoryError


keep, W._log = W._log, full
check(ends(crash) == "reset" and calls == ["drop splats"], "no memory for the crash log: still drops the Splats and restarts")
W._log = keep
d = started()
clock.sleep_ms(cfg.WATCHDOG_MS - 100)
check(not WDT.now.expired(), "the watchdog waits 8 s")
clock.sleep_ms(200)
check(WDT.now.expired(), "a hang runs it out")
check(ends(ctrl_c) == "prompt" and WDT.now.timeout == W.BENCH_MS, "Ctrl-C gives 30 minutes at the prompt")
with real_open(W.NO_WDT, "w") as f:
    f.write("")
WDT.now = None
d = started()
d.feed()
check(WDT.now is None, "/no_wdt turns it off")
import os
os.remove(W.NO_WDT)
os.remove(W.CRASH_LOG)
done("watchdog")
