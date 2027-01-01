#!/usr/bin/env python3
"""drop_alarm.py HOUR_OUTPUT PID -- reads what hour.py prints and makes the laptop chime and
say which device was lost, again every 30 s until it is back (5 times), and when the run
ends. Only listens: it never touches the bar or the run."""
import os
import subprocess
import sys
import time

SOUNDS = "/System/Library/Sounds/"


def sound(name, times=1, words=None):
    for _ in range(times):
        subprocess.run(["afplay", SOUNDS + name + ".aiff"])
    if words:
        subprocess.run(["say", words])


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


path, pid = sys.argv[1], int(sys.argv[2])
sound("Glass", 1, "Drop alarm is on")
print(time.strftime("%H:%M:%S"), "alarm on", flush=True)
gone = {}                                # name -> [next reminder, reminders left]
with open(path, encoding="utf-8") as f:
    f.seek(0, 2)
    rest = ""
    while alive(pid):
        rest += f.read()
        *lines, rest = rest.split("\n")
        for line in lines:
            who = line[9:].split(" lost,")[0].split(" back,")[0]
            said = who if who.startswith("stand-in") else "real Splat " + " ".join(who[-4:])
            if " lost," in line:
                gone[who] = [time.monotonic() + 30, 5, said]
                sound("Sosumi", 3, said + " lost")
            elif " back," in line:
                gone.pop(who, None)
                sound("Glass", 1, said + " is back")
            else:
                continue
            print(line, "-> sounded", flush=True)
        for g in gone.values():
            if g[1] and time.monotonic() > g[0]:
                g[0], g[1] = time.monotonic() + 30, g[1] - 1
                sound("Sosumi", 2, g[2] + " still missing")
        time.sleep(0.5)
sound("Hero", 2, "The Splat test has ended")
print(time.strftime("%H:%M:%S"), "run ended", flush=True)
