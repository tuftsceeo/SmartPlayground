"""update_companion.py PORT [--check] [--install] -- bring one Bag3 Splat companion up to the repo.

Run from the repo root. Same shape as JointPlanHardwareRun/update_wand.py:
 1. reset, then one `mpremote resume exec`: MAC, MicroPython version, hubtype, sha256 of every file.
 2. Refuse unless hubtype is splat_mini (anything else: ask the user).
 3. Compare the deployed set (README "Deploy": main.py jumpin.py stubs.py mini_splat.py
    hubtype.txt at root, lib/*.py at /lib) against Bag3/Code/SplatCompanions/.
 4. Back up the device copies of the files about to be replaced to backups/<label>/, then copy
    only the differing files in one `mpremote resume` call; re-hash.
 5. Reset through the REPL and capture the boot: ESPNow active, identity version 0.2.0, no errors.
--install: allow a first install on a board whose hubtype is not splat_mini (user's OK only).
Never touches /device.json, /splat_mac.txt or /games. Appends one line to logs/companion-updates.log.
"""
import ast
import hashlib
import os
import subprocess
import sys
import time

import serial

RUN = "Bag3/Code/Experiments/JointPlanHardwareRun"
SRC = "Bag3/Code/SplatCompanions"
MP = [sys.executable, "-m", "mpremote", "connect"]

INFO = r"""
import os, hashlib, binascii, network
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
    print("$ mpremote " + " ".join(a if "\n" not in a else "<script>" for a in args), flush=True)
    try:
        p = subprocess.run(MP + args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, "TIMEOUT %s" % e


def wait_port(port, s=15):
    t = time.time()
    while time.time() - t < 4 and os.path.exists(port):   # reset drops the port after a moment
        time.sleep(0.1)
    while time.time() - t < s:
        if os.path.exists(port):
            return True
        time.sleep(0.2)
    return False


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def read_info(port):
    for attempt in (1, 2):   # the 2 s Ctrl-C window at boot can make the first raw-REPL entry fail
        rc, out = run([port, "resume", "exec", INFO], 60)
        if "@@INFO" in out:
            return ast.literal_eval(out[out.index("@@INFO") + 6:].strip().splitlines()[0])
        print("read attempt %d failed (rc %s): %s" % (attempt, rc, out[-300:]))
        time.sleep(1)
    return None


def boot_check(port, logpath, secs=30):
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
            if seen_id and time.time() - seen_id > 4:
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
    import json
    for ln in lines:
        if '"type": "identity"' in ln:
            try:
                ver = json.loads(ln[ln.index("{"):]).get("version")
            except Exception:
                pass
    bad = [k for k in ("ImportError", "Traceback", "Out of Memory", "[WARN] ESP-NOW",
                       "Guru Meditation") if k in text]
    espnow = "ESPNow: active" in text
    splat = "pinned" in text or "SplatHub: unit" in text
    ok = espnow and ver == "0.2.0" and not bad
    return ok, "espnow=%s version=%s splat_seen=%s bad=%s" % (espnow, ver, splat, ",".join(bad) or "none")


PORT = None


def bail(msg, code=2):
    print(msg)
    if PORT and os.path.exists(PORT):
        run([PORT, "reset"], 25)
        print("companion reset (back on its own program)")
    sys.exit(code)


def main():
    global PORT
    port = PORT = sys.argv[1]
    check_only = "--check" in sys.argv
    run([port, "reset"], 25)
    if not wait_port(port):
        print("FAIL: port did not come back after reset"); sys.exit(2)
    time.sleep(0.3)
    info = read_info(port)
    if info is None:
        bail("FAIL: could not read the companion")
    mac = info["mac"].upper()
    label = "S-" + mac[-6:]
    rel = info["rel"]
    dev = info["files"]
    print("companion %s  mac %s  MicroPython %s  hubtype %r  %d files" % (
        label, ":".join(mac[i:i + 2] for i in range(0, 12, 2)), rel, info.get("hub"), len(dev)))
    print("on device: " + " ".join(sorted(dev)))
    if info.get("hub") != "splat_mini" and "--install" not in sys.argv:
        bail("STOP: hubtype is %r, not splat_mini; nothing copied (ask the user)" % info.get("hub"), 3)
    if rel.startswith("1.29"):
        bail("STOP: MicroPython %s; Splat BLE needs v1.28/1.27 (known_issues 2026-11-12); nothing copied" % rel, 3)

    want = {"/" + n: os.path.join(SRC, n) for n in
            ("main.py", "jumpin.py", "stubs.py", "mini_splat.py", "hubtype.txt")}
    for n in sorted(os.listdir(SRC + "/lib")):
        if n.endswith(".py"):
            want["/lib/" + n] = os.path.join(SRC, "lib", n)
    diff = [p for p, s in sorted(want.items()) if dev.get(p) != sha(s)]
    sizes = {p: len(open(want[p], "rb").read()) for p in diff}
    print("differ (%d): %s" % (len(diff), " ".join("%s(repo %dB)" % (p, sizes[p]) for p in diff) or "none"))
    extra = sorted(p for p in dev if p not in want)
    print("on device, not compared (%d): %s" % (len(extra), " ".join(extra)))
    print("/splat_mac.txt present: %s" % ("/splat_mac.txt" in dev))
    if check_only:
        bail("check only; nothing copied", 0)

    copied = []
    if diff:
        bdir = "%s/backups/%s" % (RUN, label)
        if os.path.exists(bdir):   # never overwrite an earlier backup
            bdir += "-" + time.strftime("%Y%m%d-%H%M")
        have = [p for p in diff if p in dev]
        if have:
            args = [port, "resume"]
            for i, p in enumerate(have):
                os.makedirs(os.path.dirname(bdir + p), exist_ok=True)
                args += (["+"] if i else []) + ["fs", "cp", ":" + p, bdir + p]
            rc, out = run(args, 300)
            n = sum(1 for p in have if os.path.isfile(bdir + p))
            print("backup: %d/%d replaced files to %s (rc %s)" % (n, len(have), bdir, rc))
            if n != len(have):
                bail("FAIL: backup incomplete, nothing copied\n" + out[-600:])
        mk = "import os\ntry:\n    os.mkdir('/lib')\nexcept OSError:\n    pass\n"
        args = [port, "resume", "exec", mk]
        for p in diff:
            args += ["+", "fs", "cp", want[p], ":" + p]
        rc, out = run(args, 300)
        if rc != 0:
            bail("FAIL: copy rc %s\n%s" % (rc, out[-800:]))
        after = read_info(port)
        if after is None:
            bail("FAIL: could not re-read after copy")
        copied = [p for p in diff if after["files"].get(p) == sha(want[p])]
        if len(copied) != len(diff):
            bail("FAIL: hash mismatch after copy: %s" % [p for p in diff if p not in copied])

    ok, why = boot_check(port, "%s/logs/%s-update-boot.log" % (RUN, label))
    line = "%s\t%s\tv%s\tcopied %d: %s\tboot %s (%s)" % (
        time.strftime("%Y-%m-%d %H:%M"), label, rel, len(copied), " ".join(copied) or "-",
        "OK" if ok else "CHECK", why)
    open(RUN + "/logs/companion-updates.log", "a").write(line + "\n")
    print(line)


main()
