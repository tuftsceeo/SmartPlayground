"""update_wand.py PORT [--check] -- bring one Bag3 wand up to the repo (joint hardware run).

Bench script, host side. Run from the repo root.
 1. reset, then one `mpremote resume exec`: MAC, MicroPython version, sha256 of every file.
 2. v1.29: back up every file to Experiments/JointPlanHardwareRun/backups/<label>/ first.
 3. Compare every file in Wand Module/flash_bundle/flash_manifest.json, and every root .py game
    on the wand that also exists in Wand Module/, against the repo.
 4. Copy only the files that differ, in one `mpremote resume` call.
 5. Reset through the REPL and capture the boot log: no ImportError/Traceback, ESP-NOW active,
    identity version 0.2.0.
Appends one line per wand to logs/wand-updates.log; boot log in logs/<label>-update-boot.log.
--check: steps 1 and 3 only (no backup, copy or boot check).
Refuses W-8570A0 (kept on old firmware on purpose). Never removes /boot_ok (the user does).
"""
import ast
import hashlib
import json
import os
import subprocess
import sys
import time

import serial

RUN = "Bag3/Code/Experiments/JointPlanHardwareRun"
WAND = "Bag3/Code/Wand Module"
KEEP_OLD = ("W-8570A0",)
MP = [sys.executable, "-m", "mpremote", "connect"]

INFO = r"""
import os, sys, hashlib, binascii, network
w = network.WLAN(network.STA_IF)
mac = binascii.hexlify(w.config('mac')).decode()
def walk(d, out):
    for e in os.ilistdir(d):
        p = (d.rstrip('/') + '/' + e[0])
        if e[1] == 0x4000:
            walk(p, out)
        else:
            h = hashlib.sha256()
            f = open(p, 'rb')
            while True:
                b = f.read(1024)
                if not b:
                    break
                h.update(b)
            f.close()
            out[p] = binascii.hexlify(h.digest()).decode()
out = {}
walk('/', out)
try:
    ht = open('/hubtype.txt').read().strip()
except OSError:
    ht = None
print('@@INFO' + repr({'mac': mac, 'rel': os.uname().release, 'hub': ht, 'files': out}))
"""


def run(args, timeout):
    print("$ mpremote " + " ".join(args), flush=True)
    try:
        p = subprocess.run(MP + args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, "TIMEOUT %s" % e


def wait_port(port, s=15):
    t = time.time()
    while time.time() - t < s:
        if os.path.exists(port):
            return True
        time.sleep(0.2)
    return False


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def boot_check(port, logpath, secs=30):
    """Reset via the REPL (board sits there after mpremote) and capture the boot."""
    lines = []
    t0 = time.time()
    ser = serial.Serial(port, 115200, timeout=0.3, dsrdtr=False, rtscts=False)
    ser.write(b"\x03\x03\r\nimport machine; machine.reset()\r\n")
    ser.flush()
    seen_id = None
    while time.time() - t0 < secs:
        try:
            if ser is None:
                ser = serial.Serial(port, 115200, timeout=0.3, dsrdtr=False, rtscts=False)
                lines.append("[%5.1f] # port reopened" % (time.time() - t0))
            ln = ser.readline()
            if ln:
                lines.append("[%5.1f] %s" % (time.time() - t0, ln.decode("utf-8", "replace").rstrip()))
                if '"type": "identity"' in lines[-1] and seen_id is None:
                    seen_id = time.time()
            if seen_id and time.time() - seen_id > 2:
                break
        except (serial.SerialException, OSError):
            try:
                ser.close()
            except Exception:
                pass
            ser = None
            time.sleep(0.5)
    try:
        ser.close()
    except Exception:
        pass
    open(logpath, "w").write("\n".join(lines) + "\n")
    text = "\n".join(lines)
    ver = None
    for ln in lines:
        if '"type": "identity"' in ln:
            try:
                ver = json.loads(ln[ln.index("{"):]).get("version")
            except Exception:
                pass
    bad = [k for k in ("ImportError", "Traceback", "incompatible .mpy", "[WARN] ESP-NOW",
                       "radio prewarm failed", "Guru Meditation", "rst:0xc") if k in text]
    espnow = "ESPNow: active" in text
    ok = espnow and ver == "0.2.0" and not bad
    return ok, "espnow=%s version=%s bad=%s" % (espnow, ver, ",".join(bad) or "none")


PORT = None


def bail(msg, code=2):
    """Every exit puts the wand back on its normal program."""
    print(msg)
    if PORT and os.path.exists(PORT):
        run([PORT, "reset"], 25)
        print("wand reset (back on its own program)")
    sys.exit(code)


def main():
    global PORT
    port = PORT = sys.argv[1]
    check_only = "--check" in sys.argv
    rc, out = run([port, "reset"], 25)
    if not wait_port(port):
        print("FAIL: port did not come back after reset"); sys.exit(2)
    time.sleep(0.3)
    rc, out = run([port, "resume", "exec", INFO], 60)
    if "@@INFO" not in out:
        bail("FAIL: could not read the wand (rc %s)\n%s" % (rc, out[-800:]))
    info = ast.literal_eval(out[out.index("@@INFO") + 6:].strip().splitlines()[0])
    mac = info["mac"].upper()
    label = "W-" + mac[-6:]
    rel = info["rel"]
    dev = info["files"]
    print("wand %s  mac %s  MicroPython %s  %d files" % (label, ":".join(mac[i:i + 2] for i in range(0, 12, 2)), rel, len(dev)))
    want_hub = open(WAND + "/hubtype.txt").read().strip()
    if info.get("hub") != want_hub or "/wand_main.mpy" not in dev:
        bail("STOP: not a Bag3 wand (hubtype %r, wand_main.mpy %s); nothing copied"
             % (info.get("hub"), "/wand_main.mpy" in dev), 3)
    if label in KEEP_OLD:
        bail("STOP: %s stays on old firmware" % label, 3)

    m = json.load(open(WAND + "/flash_bundle/flash_manifest.json"))
    want = {"/" + f["device"]: f["repo"] for f in m["files"]}
    for p in dev:
        name = p[1:]
        if p.count("/") == 1 and name.endswith(".py") and "/" + name not in want \
                and os.path.isfile(os.path.join(WAND, name)):
            want[p] = os.path.join(WAND, name)
    diff = [p for p, src in sorted(want.items()) if dev.get(p) != sha(src)]
    boot_ok = "/boot_ok" in dev
    print("differ (%d): %s" % (len(diff), " ".join(diff) or "none"))
    print("/boot_ok present: %s" % boot_ok)
    extra = sorted(p for p in dev if p not in want and p != "/boot_ok")
    print("on wand, not compared (%d): %s" % (len(extra), " ".join(extra)))
    os.makedirs(RUN + "/logs", exist_ok=True)
    if check_only:
        bail("check only; nothing copied", 0)

    if rel.startswith("1.29"):
        bdir = "%s/backups/%s" % (RUN, label)
        args = [port, "resume"]
        for i, p in enumerate(sorted(dev)):
            os.makedirs(os.path.dirname(bdir + p), exist_ok=True)
            args += (["+"] if i else []) + ["fs", "cp", ":" + p, bdir + p]
        rc, out = run(args, 300)
        n = sum(1 for p in dev if os.path.isfile(bdir + p))
        print("backup: %d/%d files to %s (rc %s)" % (n, len(dev), bdir, rc))
        if n != len(dev):
            bail("FAIL: backup incomplete, nothing copied\n" + out[-600:])

    copied = []
    if diff:
        mk = "import os\nfor d in ('/lib','/games'):\n    try:\n        os.mkdir(d)\n    except OSError:\n        pass\n"
        args = [port, "resume", "exec", mk]
        for p in diff:
            args += ["+", "fs", "cp", want[p], ":" + p]
        rc, out = run(args, 300)
        if rc != 0:
            bail("FAIL: copy rc %s\n%s" % (rc, out[-800:]))
        rc, out = run([port, "resume", "exec", INFO], 60)
        after = ast.literal_eval(out[out.index("@@INFO") + 6:].strip().splitlines()[0])["files"]
        copied = [p for p in diff if after.get(p) == sha(want[p])]
        if len(copied) != len(diff):
            bail("FAIL: hash mismatch after copy: %s" % [p for p in diff if p not in copied])

    ok, why = boot_check(port, "%s/logs/%s-update-boot.log" % (RUN, label))
    line = "%s\t%s\tv%s\tcopied %d: %s\tboot_ok_file=%s\tboot %s (%s)" % (
        time.strftime("%Y-%m-%d %H:%M"), label, rel, len(copied), " ".join(copied) or "-",
        boot_ok, "OK" if ok else "CHECK", why)
    open(RUN + "/logs/wand-updates.log", "a").write(line + "\n")
    print(line)


main()
