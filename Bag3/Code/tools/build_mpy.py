#!/usr/bin/env python3
"""
build_mpy.py -- precompile the Broadcast Dial and Box firmware modules to .mpy.

Host-side tool. Not firmware; never upload this to a device.

Usage (from anywhere):
    python3 Bag3/Code/tools/build_mpy.py                # rebuild both
    python3 Bag3/Code/tools/build_mpy.py --device dial  # rebuild one
    python3 Bag3/Code/tools/build_mpy.py --check        # exit 1 on drift

Why: on MicroPython 1.27 the split heap grows into the radio's IDF memory
while the board compiles .py modules at boot, and the Dial's first ESP-NOW
send then fails with ESP_ERR_ESPNOW_NO_MEM. With its modules precompiled
the first send worked 3 of 3 (tools/devtests/hw_bench/logs/
2026-12-05-send-hang/MEMDIAG.md, V3, on branch hw-send-hang-1205).

The .py files stay the source of truth. Each firmware folder's manifest.js
is the module list: every entry whose path is `mpy/<name>.mpy` is compiled
from `<name>.py` beside manifest.js into `mpy/<name>.mpy`. boot.py, main.py,
data files and modules nothing imports are listed as themselves and left
alone.

MicroPython imports foo.py ahead of foo.mpy, so a .py left on the device
silently undoes this. Every installer must delete /flash/<name>.py for each
.mpy it installs. tools/deploy.py, deploy_bak.py and
BDialFirmware/tools/deploy_dial.py do. ChatBroadcast's firmware installer and
the Flasher need the change from 5702e9f3 first.

--check recompiles into memory and compares bytes. It fails when:
  - a committed .mpy differs from a fresh compile of its .py (or is missing);
  - mpy/ holds a file the manifest does not list;
  - a top-level .py other than boot.py/main.py is neither compiled nor listed
    in the manifest (a new module someone forgot to add);
  - the manifest lists a module both as .py and .mpy.
mpy-cross output was byte-identical across runs and working directories when
this was written, so a byte compare is a valid check.

Nothing runs --check automatically except the deploy tools. Rebuild and commit
the .mpy files by hand.

Needs mpy-cross 1.28.0.post2, the version used on the bench:
    pip install mpy-cross==1.28.0.post2
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))   # Bag3/Code/tools
CODE = os.path.dirname(HERE)                        # Bag3/Code

FIRMWARE = {
    "dial": (os.path.join(CODE, "TeacherTools", "BroadcastDial", "BDialFirmware"), "DIAL_FILES"),
    "box": (os.path.join(CODE, "TeacherTools", "BroadcastBox", "BBoxFirmware"), "BOX_FILES"),
}
MPY_DIR = "mpy"
NOT_COMPILED = {"boot.py", "main.py"}
MPY_CROSS_VERSION = "v1.28.0"
MPY_ARGS = ["-march=xtensawin"]


def manifest_pairs(firmware_dir, export_name):
    """(path, remotePath) pairs from manifest.js, same regex as deploy.py."""
    path = os.path.join(firmware_dir, "manifest.js")
    text = open(path).read()
    m = re.search(re.escape(export_name) + r"\s*=\s*\[(.*?)\]\s*;", text, re.S)
    if not m:
        sys.exit("no %s array in %s -- did its format change?" % (export_name, path))
    pairs = re.findall(r"path:\s*'([^']+)'\s*,\s*remotePath:\s*'([^']+)'", m.group(1))
    if not pairs:
        sys.exit("no files in %s's %s -- did its format change?" % (path, export_name))
    return pairs


def modules(firmware_dir, export_name):
    """Module names the manifest lists as mpy/<name>.mpy, and any problems."""
    names, problems = [], []
    listed_py = set()
    for p, remote in manifest_pairs(firmware_dir, export_name):
        if p.endswith(".py"):
            listed_py.add(p)
            continue
        if not p.endswith(".mpy"):
            continue
        name = os.path.basename(p)[:-4]
        if p != "%s/%s.mpy" % (MPY_DIR, name):
            problems.append("%s: .mpy entries must be %s/<name>.mpy" % (p, MPY_DIR))
        if remote != "/flash/%s.mpy" % name:
            problems.append("%s: remotePath must be /flash/%s.mpy, not %s" % (p, name, remote))
        if not os.path.exists(os.path.join(firmware_dir, name + ".py")):
            problems.append("%s: no source %s.py" % (p, name))
        names.append(name)
    for name in names:
        if name + ".py" in listed_py:
            problems.append("%s is listed as both .py and .mpy" % name)
    for f in sorted(os.listdir(firmware_dir)):
        if (f.endswith(".py") and f not in NOT_COMPILED
                and f not in listed_py and f[:-3] not in names):
            problems.append("%s is not in the manifest (add it as %s/%s.mpy)"
                            % (f, MPY_DIR, f[:-3]))
    return names, problems


def mpy_cross_check():
    r = subprocess.run([sys.executable, "-m", "mpy_cross", "--version"],
                       capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if r.returncode != 0 or MPY_CROSS_VERSION not in out:
        sys.exit("need mpy-cross %s (pip install mpy-cross==1.28.0.post2); got: %s"
                 % (MPY_CROSS_VERSION, out or "not installed"))


def compile_one(firmware_dir, name, out_path):
    src = os.path.join(firmware_dir, name + ".py")
    # -s keeps tracebacks to the bare file name, independent of the host path.
    r = subprocess.run([sys.executable, "-m", "mpy_cross"] + MPY_ARGS
                       + ["-s", name + ".py", "-o", out_path, src],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("mpy-cross failed on %s: %s" % (src, (r.stderr or r.stdout).strip()))


def run(device, check_only):
    firmware_dir, export_name = FIRMWARE[device]
    names, problems = modules(firmware_dir, export_name)
    out_dir = os.path.join(firmware_dir, MPY_DIR)
    rel = os.path.relpath(out_dir, CODE)
    present = set(os.listdir(out_dir)) if os.path.isdir(out_dir) else set()
    extra = sorted(present - {n + ".mpy" for n in names})

    if check_only:
        problems += ["%s/%s is not in the manifest" % (rel, f) for f in extra]
        with tempfile.TemporaryDirectory() as tmp:
            for name in names:
                fresh = os.path.join(tmp, name + ".mpy")
                compile_one(firmware_dir, name, fresh)
                committed = os.path.join(out_dir, name + ".mpy")
                if not os.path.exists(committed):
                    problems.append("%s/%s.mpy is missing" % (rel, name))
                elif open(committed, "rb").read() != open(fresh, "rb").read():
                    problems.append("%s/%s.mpy does not match %s.py" % (rel, name, name))
        for p in problems:
            print("%s: %s" % (device, p))
        print("%s: %d modules, %s" % (device, len(names), "DRIFT" if problems else "ok"))
        return 1 if problems else 0

    if problems:
        for p in problems:
            print("%s: %s" % (device, p))
        sys.exit("%s: fix manifest.js first; nothing written" % device)
    os.makedirs(out_dir, exist_ok=True)
    for name in names:
        compile_one(firmware_dir, name, os.path.join(out_dir, name + ".mpy"))
    for f in extra:
        os.remove(os.path.join(out_dir, f))
        print("%s: removed stale %s/%s" % (device, rel, f))
    print("%s: wrote %d modules to %s" % (device, len(names), rel))
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", choices=sorted(FIRMWARE), action="append",
                    help="dial or box (repeatable; default both)")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if any committed .mpy differs from its .py")
    args = ap.parse_args()
    mpy_cross_check()
    rc = 0
    for device in args.device or ["dial", "box"]:
        rc |= run(device, args.check)
    sys.exit(rc)


if __name__ == "__main__":
    main()
