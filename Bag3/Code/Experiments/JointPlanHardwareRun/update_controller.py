"""update_controller.py box|dial PORT LABEL [--check] -- bring a Broadcast Box or Dial up to the repo.

Bench script, host side, run from the repo root (joint hardware run).
 1. mpremote reset, then one `resume exec`: sha256 of every file in the tree's manifest.js.
 2. Copy only the files that differ, in one `resume` call to /flash/ (HARDWARE_PROTOCOL.md).
 3. Plain reset, then capture 40 s of serial and send `identify`: host_id, no Traceback /
    Out of Memory.
Log: logs/<LABEL>-update.log; one line appended to logs/controller-updates.log.
"""
import ast
import hashlib
import os
import re
import subprocess
import sys
import time

import serial

RUN = "Bag3/Code/Experiments/JointPlanHardwareRun"
TREE = {"box": "Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware",
        "dial": "Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware"}
MP = [sys.executable, "-m", "mpremote", "connect"]
LOG = []


def say(s):
    print(s, flush=True)
    LOG.append(s)


def run(args, timeout):
    say("$ mpremote " + " ".join(a if "\n" not in a else "<script>" for a in args))
    t = time.time()
    try:
        p = subprocess.run(MP + args, capture_output=True, text=True, timeout=timeout)
        rc, out = p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        rc, out = 124, "TIMEOUT"
    say("  rc %s in %.1fs" % (rc, time.time() - t))
    return rc, out


def wait_port(port, s=30):
    t = time.time()
    while time.time() - t < 6 and os.path.exists(port):   # reset drops the port after ~1.5 s
        time.sleep(0.1)
    say("  port gone after %.1fs" % (time.time() - t))
    while time.time() - t < s:
        if os.path.exists(port):
            say("  port back after %.1fs" % (time.time() - t))
            return True
        time.sleep(0.2)
    return False


def main():
    kind, port, label = sys.argv[1:4]
    check = "--check" in sys.argv
    tree = TREE[kind]
    files = re.findall(r"path:\s*'([^']+)',\s*remotePath:\s*'([^']+)'", open(tree + "/manifest.js").read())
    want = {remote: os.path.join(tree, local) for local, remote in files}
    say("%s %s on %s: %d manifest files" % (kind, label, port, len(want)))
    rc, out = run([port, "reset"], 150)
    if not wait_port(port):
        say("FAIL: port did not come back"); return finish(label, False, "port gone")
    time.sleep(1.0)
    script = ("import hashlib, binascii\nr = {}\nfor p in %r:\n    try:\n        h = hashlib.sha256()\n"
              "        f = open(p, 'rb')\n        while True:\n            b = f.read(1024)\n            if not b:\n"
              "                break\n            h.update(b)\n        f.close()\n        r[p] = binascii.hexlify(h.digest()).decode()\n"
              "    except OSError:\n        r[p] = None\nprint('@@H' + repr(r))\n") % sorted(want)
    rc, out = run([port, "resume", "exec", script], 150)
    if "@@H" not in out:
        say("FAIL: could not hash\n" + out[-600:]); return finish(label, False, "hash failed")
    dev = ast.literal_eval(out[out.index("@@H") + 3:].strip().splitlines()[0])
    diff = [r for r in sorted(want) if dev.get(r) != hashlib.sha256(open(want[r], "rb").read()).hexdigest()]
    say("differ (%d): %s" % (len(diff), " ".join(diff) or "none"))
    if check:
        run([port, "reset"], 150)
        return
    if diff:
        args = [port, "resume"]
        for i, r in enumerate(diff):
            args += (["+"] if i else []) + ["fs", "cp", want[r], ":" + r]
        rc, out = run(args, 400)
        if rc != 0:
            say("FAIL: copy\n" + out[-600:]); return finish(label, False, "copy rc %s" % rc, diff)
        rc, out = run([port, "resume", "exec", script], 150)
        dev = ast.literal_eval(out[out.index("@@H") + 3:].strip().splitlines()[0]) if "@@H" in out else {}
        bad = [r for r in diff if dev.get(r) != hashlib.sha256(open(want[r], "rb").read()).hexdigest()]
        if bad:
            say("FAIL: hash mismatch after copy: %s" % bad); return finish(label, False, "mismatch", diff)
        say("hashes match after copy")
    run([port, "reset"], 150)
    wait_port(port)
    time.sleep(1.0)
    lines = []
    ser = None
    t0 = time.time()
    sent = False
    while time.time() - t0 < 40:
        try:
            if ser is None:
                ser = serial.Serial(port, 115200, timeout=0.3, dsrdtr=False, rtscts=False)
            if not sent and time.time() - t0 > 15:
                ser.write(b'{"cmd":"identify","id":7}\n'); sent = True
            ln = ser.readline()
            if ln:
                lines.append("[%5.1f] %s" % (time.time() - t0, ln.decode("utf-8", "replace").rstrip()))
        except (serial.SerialException, OSError):
            ser = None
            time.sleep(0.5)
    if ser:
        ser.close()
    text = "\n".join(lines)
    LOG.extend(lines)
    m = re.search(r'"host_id": "([0-9a-f]+)"', text)
    bad = [k for k in ("Traceback", "Out of Memory", "ImportError", "MemoryError") if k in text]
    ok = bool(m) and not bad
    finish(label, ok, "host_id=%s bad=%s heartbeats=%d" % (m.group(1) if m else None, ",".join(bad) or "none",
                                                           text.count("heartbeat")), diff)


def finish(label, ok, why, diff=()):
    os.makedirs(RUN + "/logs", exist_ok=True)
    open("%s/logs/%s-update.log" % (RUN, label), "w").write("\n".join(LOG) + "\n")
    line = "%s\t%s\tcopied %d: %s\t%s (%s)" % (time.strftime("%Y-%m-%d %H:%M"), label, len(diff),
                                               " ".join(diff) or "-", "OK" if ok else "CHECK", why)
    open(RUN + "/logs/controller-updates.log", "a").write(line + "\n")
    print(line)


main()
