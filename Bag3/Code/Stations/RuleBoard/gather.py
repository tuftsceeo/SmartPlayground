#!/usr/bin/env python3
"""
Gathers the files each Rule Board panel needs into two folders, ready to copy.

    python3 gather.py OUT [--id rule1]

Makes OUT/in (screen 1, input slider) and OUT/out (screen 2, output slider). It
uploads nothing. Shared files are taken from where they live, not kept here.
NOT TESTED ON HARDWARE.
"""

import argparse
import ast
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent.parent
DIAL = CODE / "TeacherTools/BroadcastDial/BDialFirmware"
WAND = CODE / "Wand Module/lib"
SHARED = [DIAL / "code_link.py", DIAL / "code_sender.py", DIAL / "stats_log.py",
          CODE / "Experiments/CrowPanel5_Display/pn532_bus.py",
          WAND / "pn532.py", WAND / "nfc_reader.py"]
BUILT_IN = {"array", "binascii", "espnow", "framebuf", "gc", "hashlib", "json", "machine",
            "math", "neopixel", "network", "os", "sys", "time"}


def imports(path):
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            yield from (a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            yield n.module


def gather(out, board_id):
    for panel in ("in", "out"):
        d = out / panel
        if d.exists() and any(d.iterdir()):
            sys.exit(f"{d} is not empty: name a new folder")
        d.mkdir(parents=True, exist_ok=True)
        for f in sorted((HERE / "board").glob("*.py")) + SHARED:
            shutil.copyfile(f, d / f.name)
        if (HERE / "art").is_dir():       # icons, once there are any
            shutil.copytree(HERE / "art", d / "art")
        text = (d / "config.py").read_text()
        for name, value in (("PANEL", panel), ("BOARD_ID", board_id)):
            text, n = re.subn(rf'^{name} = ".*"$', f'{name} = "{value}"', text, flags=re.M)
            assert n == 1, name
        (d / "config.py").write_text(text)
        have = {f.stem for f in d.glob("*.py")}
        missing = {(f.name, m) for f in d.glob("*.py") for m in imports(f)}
        missing = sorted((f, m) for f, m in missing if m not in have | BUILT_IN)
        if missing:
            sys.exit(f"{panel}: not gathered: {missing}")
        if panel == "in":          # the wand's game, handed out by this panel only
            shutil.copyfile(HERE / "wand/ruleboard.py", d / "ruleboard_wand.py")
        print(f"{d}: {len(list(d.iterdir()))} files")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--id", default="rule1")
    a = p.parse_args()
    if not re.fullmatch(r"[a-z0-9]{1,12}", a.id):
        sys.exit("--id: up to 12 small letters and digits")
    gather(a.out, a.id)
