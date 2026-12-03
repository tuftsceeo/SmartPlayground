"""wand_copy_args.py PORT -- print mpremote args (one per line) that copy every file in the
Bag3 wand bundle (Wand Module/flash_bundle/flash_manifest.json) in one resume call.
Removing /boot_ok is left to the user."""
import json
import sys

m = json.load(open("Bag3/Code/Wand Module/flash_bundle/flash_manifest.json"))
out = ["connect", sys.argv[1], "resume"]
for i, f in enumerate(m["files"]):
    if i:
        out.append("+")
    out += ["fs", "cp", f["repo"], ":/" + f["device"]]
print("\n".join(out))
