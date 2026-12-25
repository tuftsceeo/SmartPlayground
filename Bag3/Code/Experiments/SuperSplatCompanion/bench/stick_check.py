"""Bag3 experiment: super splat companion bench. Tool 1: check the StickS3 and its colour sensor.

  python3 stick_check.py ports              list USB boards
  python3 stick_check.py mic PORT           firmware and microphone only; colour sensor NOT plugged in
  python3 stick_check.py all PORT           sensor, colours, microphone, then both at once
  python3 stick_check.py live PORT          live colour readings until Ctrl-C
  python3 stick_check.py grove-off PORT     switch the Stick's Grove 5 V off after a crash
  python3 stick_check.py park PORT          stop the Stick's own program (a Broadcast Box) starting
  python3 stick_check.py restore PORT       put its own program back

Needs: pip install mpremote numpy. Results go to bench/runs/.
"""
import argparse
import csv
import json
import os
import sys
import time
import wave

import numpy as np

from benchlib import BenchError, StickSense, list_ports, mpremote, new_run_dir, yes
from splat_bench import mpremote_reset

WARM_UP_S = 1.5         # the ES8311 can return zeros for about 1 s after power-up
GROVE_WARNING = """
BEFORE THE SENSOR IS PLUGGED IN
  Grove supplies 5 V. The Stick's data pins are 3.3 V parts.
  We could not confirm the voltage on the Dexter board's data lines.
  1. Look for a "3.3V/5V" marking on the sensor board, or
  2. power the board from 5 V and GND only, SDA and SCL not connected to the Stick,
     and measure SDA and SCL against GND. Each should read about 3.3 V, not 5 V.
  No marking and no measurement: stop here.
"""


# On the Stick. The stub keeps UIFlow2's normal start and then leaves the prompt free.
PARK = """
import os
os.chdir('/flash')
names = os.listdir()
if 'main_parked.py' in names:
    print('PARK already parked')
elif 'main.py' in names:
    os.rename('main.py', 'main_parked.py')
    with open('main.py', 'w') as f:
        f.write('# Bench stub. The real program is main_parked.py\\n')
    print('PARK parked')
else:
    print('PARK no main.py, nothing to park')
"""
RESTORE = """
import os
os.chdir('/flash')
names = os.listdir()
if 'main_parked.py' in names:
    if 'main.py' in names:
        os.remove('main.py')
    os.rename('main_parked.py', 'main.py')
    print('PARK restored')
else:
    print('PARK nothing parked, nothing changed')
"""


def swap_program(port, code, wait_s=90):
    """Run PARK or RESTORE, then restart the Stick. Nothing but main.py changes."""
    out = mpremote(port, "exec", code, timeout=180)     # breaking into a busy M5 board took 85 s
    said = [x[5:] for x in out.splitlines() if x.startswith("PARK ")]
    if not said:
        raise BenchError("Unexpected answer from the Stick: %r" % out)
    print("Stick: %s." % said[0])
    mpremote_reset(port)
    if code != PARK:
        print("Restarted. A Broadcast Box needs over 20 s to start.")
        return
    end = time.time() + wait_s          # the USB port goes away and comes back
    while True:
        try:
            mpremote(port, "exec", "print('up')")
            print("Restarted and ready.")
            return
        except BenchError as e:
            if time.time() > end:
                raise BenchError("The Stick did not come back on %s. Is it under another port name now?\n%s"
                                 % (port, e))
            time.sleep(3)


def rate_stats(times, start, end):
    """(readings per s, longest gap in ms) for reading times inside [start, end]."""
    t = [x for x in times if start <= x <= end]
    if len(t) < 2:
        return 0.0, (end - start) * 1000
    edges = [start] + t + [end]
    return len(t) / (end - start), max(b - a for a, b in zip(edges, edges[1:])) * 1000


def audio_stats(samples, rate, seconds):
    s = np.asarray(samples, float)
    if not len(s):
        return {"got_s": 0.0, "coverage": 0.0, "rms": 0.0, "peak": 0, "distinct": 0, "clipped": 0}
    return {"got_s": len(s) / rate, "coverage": len(s) / rate / seconds,
            "rms": float(np.sqrt(np.mean((s - s.mean()) ** 2))), "peak": int(np.abs(s).max()),
            "distinct": int(len(np.unique(samples))), "clipped": int((np.abs(s) >= 32767).sum())}


def mic_verdict(a):
    if a["got_s"] == 0:
        return False, "no audio arrived"
    if a["distinct"] < 8:
        return False, "audio arrived but it is flat (all zeros or one value)"
    if a["coverage"] < 0.95:
        return False, "only %.0f %% of the samples arrived" % (100 * a["coverage"])
    return True, "audio is live"


def both_verdict(alone, both, audio, underruns):
    """Colour must keep 95 % of its rate and no gap over 50 ms; audio must be complete."""
    ok_mic, why = mic_verdict(audio)
    reasons = []
    if both[0] < 0.95 * alone[0]:
        reasons.append("colour rate fell from %.0f to %.0f per s" % (alone[0], both[0]))
    if both[1] > max(50, 1.5 * alone[1]):
        reasons.append("longest colour gap grew to %.0f ms" % both[1])
    if not ok_mic:
        reasons.append(why)
    if underruns:
        reasons.append("the microphone queue ran dry %d times" % underruns)
    return not reasons, "; ".join(reasons) or "colour kept its rate and audio was complete"


def save_wav(path, samples, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.asarray(samples, "<i2").tobytes())


def window(sense, what, seconds, settle):
    """Stream, let it settle, and return the (start, end) that was measured."""
    sense.stream(what)
    base = sense.underruns
    t0 = time.perf_counter() + settle
    time.sleep(settle + seconds)
    for kind, ch in (("colours", "c"), ("chunks", "a")):
        if ch in what:
            sense.wait_past(kind, t0 + seconds, 2)
    sense.stream("off")
    return t0, t0 + seconds, sense.underruns - base


def check_mic(sense, out, report):
    if set(sense.info["mic_api"]) != {"begin", "end", "record", "isRecording"}:
        report["mic"] = {"ok": False, "why": "this firmware lacks the M5 microphone calls"}
    else:
        print("Microphone: recording. Clap or whistle near the Stick now.")
        try:
            t0, t1, _ = window(sense, "a", 1.0, WARM_UP_S)
            s, rate = sense.audio(t0, t1)
            a = audio_stats(s, rate, 1.0)
            a["ok"], a["why"] = mic_verdict(a)
            if len(s):
                save_wav(os.path.join(out, "mic.wav"), s, rate)
            report["mic"] = a
        except BenchError as e:
            report["mic"] = {"ok": False, "why": str(e)}
    m = report["mic"]
    print("  %s: %s" % ("PASS" if m["ok"] else "FAIL", m["why"]))
    if "rms" in m:
        print("  loudness (RMS) %.0f, peak %d of 32767. Play %s to hear it."
              % (m["rms"], m["peak"], os.path.join(out, "mic.wav")))
    return m["ok"]


def connect_sensor(sense, report):
    print(GROVE_WARNING)
    if not yes("Is the data-line voltage checked, and the sensor plugged into the Stick?"):
        raise BenchError("Stopped before switching Grove power on.")
    if not sense.info["grove_api"]:
        raise BenchError("This firmware cannot switch the Grove 5 V output.")
    sense.grove(1)
    f = report["sensor"] = sense.find()
    if not f["found"]:
        raise BenchError("No TCS34725 at 0x29 with either pin order: %s" % json.dumps(f["tried"]))
    print("Sensor: found. SDA=G%d SCL=G%d, chip ID %s, LED switched by %s."
          % (f["sda"], f["scl"], f["id"], f["led_switch"]))


def check_colour(sense, out, report):
    report["led_dark"] = yes("Look at the sensor. Is its white LED off?")
    t0, t1, _ = window(sense, "c", 3.0, 0.3)
    rows = sense.colour(t0, t1)
    alone = rate_stats([r[0] for r in rows], t0, t1)
    report["colour_alone"] = {"per_s": alone[0], "longest_gap_ms": alone[1]}
    with open(os.path.join(out, "colour.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["laptop_s", "clear", "red", "green", "blue"])
        w.writerows([("%.4f" % r[0],) + r[1:] for r in rows])
    print("Colour alone: %.0f readings per s, longest gap %.0f ms." % alone)
    if rows:
        print("  last reading: clear %d, red %d, green %d, blue %d" % rows[-1][1:])
    return alone


def live(sense, seconds=None):
    """Print a few readings a second."""
    sense.stream("c")
    end = time.perf_counter() + seconds if seconds else None
    print("Live colours. Hold coloured things over the sensor.%s"
          % ("" if seconds else " Ctrl-C stops."))
    try:
        while end is None or time.perf_counter() < end:
            time.sleep(0.25)
            now = time.perf_counter()
            rows = sense.colour(now - 0.25, now)
            if rows:
                m = np.median([r[1:] for r in rows], axis=0)
                full = 1024 * 2
                print("  clear %5d  red %5d  green %5d  blue %5d  (%d readings)%s"
                      % (*m, len(rows), "  TOO BRIGHT" if m[0] >= 0.95 * full else ""))
    except KeyboardInterrupt:
        pass
    sense.stream("off")


def check_both(sense, alone, report):
    print("Both at once: 5 s of colour and microphone together.")
    t0, t1, under = window(sense, "ca", 5.0, WARM_UP_S)
    both = rate_stats([r[0] for r in sense.colour(t0, t1)], t0, t1)
    s, rate = sense.audio(t0, t1)
    a = audio_stats(s, rate, 5.0)
    ok, why = both_verdict(alone, both, a, under)
    report["both"] = {"ok": ok, "why": why, "per_s": both[0], "longest_gap_ms": both[1],
                      "audio_coverage": a["coverage"], "underruns": under}
    print("  %.0f readings per s, longest gap %.0f ms, %.0f %% of the audio."
          % (both[0], both[1], 100 * a["coverage"]))
    print("  %s: %s" % ("PASS" if ok else "FAIL", why))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["ports", "mic", "all", "live", "grove-off", "park", "restore"])
    p.add_argument("port", nargs="?")
    a = p.parse_args()
    if a.what == "ports":
        print("\n".join(list_ports()) or "No USB boards found.")
        return
    if not a.port:
        p.error("name the Stick's port (see: python3 stick_check.py ports)")
    if a.what in ("park", "restore"):
        swap_program(a.port, PARK if a.what == "park" else RESTORE)
        return
    out = new_run_dir("stick_" + a.what)
    report = {}
    sense = StickSense(a.port, os.path.join(out, "raw_stick.txt"))
    try:
        info = report["stick"] = sense.start()
        print("Stick: MicroPython %s, %s\n  %s" % (info["micropython"], info["machine"], info["build"]))
        if info["grove_on"] and a.what != "grove-off":
            print("Note: the Stick's Grove port already has 5 V on.")
        if a.what == "grove-off":
            sense.board.ask("grove 0", "G 0")
            print("Grove 5 V is off.")
        elif a.what == "mic":
            check_mic(sense, out, report)
        else:
            connect_sensor(sense, report)
            if a.what == "live":
                live(sense)
            else:
                alone = check_colour(sense, out, report)
                live(sense, 10)
                if check_mic(sense, out, report):
                    check_both(sense, alone, report)
                else:
                    print("Skipping the both-at-once test. Backup: the laptop microphone.")
        report["stream_errors"] = sense.errors
    finally:
        sense.close()
        with open(os.path.join(out, "report.json"), "w") as f:
            json.dump(report, f, indent=2)
        print("Saved in %s" % out)


if __name__ == "__main__":
    try:
        main()
    except BenchError as e:
        sys.exit("STOPPED: %s" % e)
    except KeyboardInterrupt:
        sys.exit("Stopped by you.")
