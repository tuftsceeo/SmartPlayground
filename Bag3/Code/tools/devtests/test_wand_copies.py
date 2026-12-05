"""Check MockWand's PEER copies of the Splat libraries against their sources.

splat_api.py is a byte copy of SplatCompanion/Companion's (splat_hub.py,
splat_link.py and ble_splat.py went with wand pairing, joint plan section 7).

Run: python3 tools/devtests/test_wand_copies.py
"""
import os
import sys

BB = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WAND_LIB = os.path.join(BB, "Wand Module", "lib")
COMP = os.path.join(BB, "Stations", "SplatCompanion", "Companion")
BAG3_LIB = os.path.join(BB, "lib")

PAIRS = (
    ("splat_api.py", COMP),
)


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    bad = []
    for name, src_dir in PAIRS:
        same = _read(os.path.join(WAND_LIB, name)) == _read(os.path.join(src_dir, name))
        print("%-4s MockWand/lib/%s == %s" % ("ok" if same else "FAIL", name,
                                              os.path.relpath(src_dir, BB)))
        if not same:
            bad.append(name)
    if bad:
        print("FAILED: %s" % ", ".join(bad))
        sys.exit(1)
    print("wand Splat library copies OK")


main()
