"""
bar_watchdog.py -- restart a board that hangs or crashes (both boards)
======================================================================
NOT VERIFIED ON HARDWARE. The case is closed and has no reset button, so each
board must come back by itself. machine.WDT is the chip's watchdog timer: once
started it resets the board unless fed, and cannot be stopped.

Import and start it only after the radio is up (AGENTS.md, memory order).
A file /no_wdt turns it off for bench work.
"""

import os
import sys
import time
import machine
import bar_config as cfg

NO_WDT = "/no_wdt"
CRASH_LOG = "/crash.txt"
BENCH_MS = 1_800_000     # after Ctrl-C: time to work at the prompt


class Watchdog:
    def __init__(self):
        self._wdt = None

    def start(self):
        try:
            os.stat(NO_WDT)
            print("watchdog off: /no_wdt exists")
        except OSError:
            self._wdt = machine.WDT(timeout=cfg.WATCHDOG_MS)

    def feed(self):
        if self._wdt:
            self._wdt.feed()

    def bench(self):
        if self._wdt:
            self._wdt = machine.WDT(timeout=BENCH_MS)


def _log(e):
    """Write the error to CRASH_LOG, unless it is there already: a crash loop
    must not wear out the flash."""
    text = f"{type(e).__name__}: {e}\n"
    try:
        with open(CRASH_LOG) as f:
            if f.readline() == text:
                return
    except OSError:
        pass
    try:
        with open(CRASH_LOG, "w") as f:
            f.write(text)
            sys.print_exception(e, f)
    except OSError:
        pass


def run(main, dog, on_crash=None):
    """Run main(dog) for good. Any error, or main returning, restarts the
    board. on_crash() goes first: the Bluetooth board drops its Splats there,
    since a reset alone leaves them "connected"."""
    try:
        main(dog)
        print("main returned: restarting")
    except KeyboardInterrupt:
        dog.bench()
        raise
    except BaseException as e:
        sys.print_exception(e)
        try:
            _log(e)
        except Exception:        # no memory, for example: restart cleanly all the same
            pass
    try:
        if on_crash:
            on_crash()
    except Exception as e:
        sys.print_exception(e)
    time.sleep_ms(100)
    machine.reset()
