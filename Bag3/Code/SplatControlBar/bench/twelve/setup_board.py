#!/usr/bin/env python3
"""
setup_board.py -- 12 Splat Test: make boards into stand-in Splats and check them
================================================================================
  python3 setup_board.py --bar BARPORT PORT:KIND:NUMBER [PORT:KIND:NUMBER]
  python3 setup_board.py --bar BARPORT --check PORT:KIND:NUMBER battery:KIND:NUMBER
KIND: wand, proto (wand prototype board), c6, capsule, stick, s3, stamp, c3, c5. Replaces the board's main.py and boot.py, then the
bar checks each one over Bluetooth: joins, takes colors, answers, presses, and comes back
after a restart with its count one higher. --install-only leaves the bar out.
Adds a line for each board to boards.jsonl.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from four_splats import BenchError, mpremote, prepare  # noqa: E402
from hour import START, Ear  # noqa: E402
from judge import judge  # noqa: E402
from stand_in import KINDS  # noqa: E402

CHIP = {"wand": "C6", "proto": "C6", "c6": "C6", "capsule": "S3", "stick": "S3", "s3": "S3", "stamp": "S3", "c3": "C3",
        "c5": "C5"}
LOOK = ("import os,ubluetooth;b=ubluetooth.BLE();b.active(True);"
        "print('SI|',os.uname().release,'|',os.uname().machine,'|','/flash' if 'flash' in os.listdir('/') else '',"
        "'|',b.config('mac')[1].hex())")


def free(port):
    out = subprocess.run(["lsof", port], capture_output=True, text=True).stdout
    if out.strip():
        raise BenchError(f"{port} is in use:\n{out}")


def install(port, kind, number):
    free(port)
    out = mpremote(port, "exec", LOOK, timeout=90)
    m = re.search(r"SI\| (.*?) \| (.*?) \| ?(\S*) ?\| (\w+)", out)
    if not m:
        raise BenchError(f"{port}: unexpected answer: {out!r}")
    release, machine, root, mac = m.groups()
    if CHIP[kind] not in machine.upper():
        raise BenchError(f"{port}: this is a {machine}, not a {kind}. Nothing was changed.")
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(HERE, "main_stand_in.py"), encoding="utf-8") as f:
            text = f.read().replace("NUMBER = 0", f"NUMBER = {number}").replace('KIND = ""', f'KIND = "{kind}"')
        for n, s in (("main.py", text), ("boot.py", "# stand-in Splat: nothing here\n")):
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                f.write(s)
        mpremote(port, "fs", "cp", os.path.join(HERE, "stand_in.py"), f":{root}/stand_in.py", "+",
                 "fs", "cp", os.path.join(d, "boot.py"), f":{root}/boot.py", "+",
                 "fs", "cp", os.path.join(d, "main.py"), f":{root}/main.py", timeout=120)
    mpremote(port, "reset", resume=False, timeout=90)
    return dict(number=number, kind=kind, port=port, machine=machine, release=release, mac=mac,
                when=time.strftime("%Y-%m-%d %H:%M:%S"))


def wait(ear, ready, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.2)
        ear.pump()
        if ready():
            return True
    return False


def check(bar, boards):
    """True for each board that did all of it."""
    free(bar)
    prepare(bar, False, files=[os.path.join(HERE, "c6_hour.py")], start=START)
    folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S") + "_setup")
    os.makedirs(folder)
    ear = Ear(bar, os.path.join(folder, "raw.txt"))
    numbers = [b["number"] for b in boards]
    passed = {}
    try:
        time.sleep(2)
        ear.usb.send("only " + " ".join(str(n) for n in numbers))

        def look():
            return judge(ear.lines, need=99)

        def spot(r, n):
            return next((s for s, w in r["who"].items() if w["number"] == n and s in r["up_spots"]), None)
        presses = set()

        def first():
            r = look()
            with open(os.path.join(folder, "raw.txt"), encoding="utf-8") as f:
                presses.update(x.split()[3] for x in f if len(x.split()) == 6 and x.split()[1] == "P")
            return all(spot(r, n) is not None and str(spot(r, n)) in presses
                       and r["state"].get(n, [0] * 5)[3] >= 3 for n in numbers)
        wait(ear, first, 60)
        r = look()
        for b in boards:
            n, s = b["number"], spot(r, b["number"])
            b["joined"] = s is not None
            b["press"] = str(s) in presses
            b["colors"] = r["state"].get(n, [0] * 5)[3]
            sig = [int(x.split()[3]) for x in ear.lines if x.startswith("S ") and x.split()[2] == str(n)]
            b["signal_dbm"] = sig[-1] if sig else None
            b["starts"] = r["who"][s]["starts"] if s is not None else None
        up = [b for b in boards if b["joined"] and b["port"]]      # no port: on battery
        threads = [threading.Thread(target=again, args=(b,)) for b in up]
        for t in threads:
            t.start()

        def back():
            r = look()
            return all(any(x["number"] == b["number"] and x["kind"] == "restart" and x["back"]
                           for x in r["losses"]) for b in up)
        wait(ear, back, 60)
        for t in threads:
            t.join()
        r = look()
        for b in boards:
            x = [x for x in r["losses"] if x["number"] == b["number"] and x["kind"] == "restart" and x["back"]]
            b["back_after_restart_s"] = round(x[0]["gone"] / 1000, 1) if x else None
            passed[b["number"]] = bool(b["joined"] and b["press"] and b["colors"] >= 3 and (x or not b["port"]))
            b["passed"] = passed[b["number"]]
        ear.usb.send("quit")
        time.sleep(2)
        ear.pump()
    finally:
        ear.close()
    return passed


def again(b):
    try:
        mpremote(b["port"], "reset", resume=False, timeout=60)
    except BenchError as e:
        print(f"{b['port']}: {e}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bar")
    p.add_argument("--install-only", action="store_true")
    p.add_argument("--check", action="store_true", help="installed before: only the bar's check")
    p.add_argument("boards", nargs="+")
    a = p.parse_args()
    todo = []
    for b in a.boards:
        port, kind, number = b.rsplit(":", 2)
        if kind not in KINDS or not 1 <= int(number) <= 255:
            p.error(f"not clear: {b}")
        todo.append((port, kind, int(number)))
    if not a.install_only and not a.bar:
        p.error("--bar is needed")
    done = []

    if a.check:
        done = [dict(number=n, kind=k, port=None if port == "battery" else port,
                     when=time.strftime("%Y-%m-%d %H:%M:%S")) for port, k, n in todo]

    def one(t):
        try:
            done.append(install(*t))
            print(f"{t[0]}: installed as number {t[2]} on {done[-1]['machine']}, {done[-1]['release']}", flush=True)
        except BenchError as e:
            print(f"{t[0]}: FAILED: {e}", flush=True)
    threads = [threading.Thread(target=one, args=(t,)) for t in todo if not a.check]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if done and not a.install_only:
        check(a.bar, done)
    with open(os.path.join(HERE, "boards.jsonl"), "a", encoding="utf-8") as f:
        for b in done:
            f.write(json.dumps(b) + "\n")
            print(json.dumps(b))
    return 0 if len(done) == len(todo) and (a.install_only or all(b.get("passed") for b in done)) else 1


if __name__ == "__main__":
    sys.exit(main())
