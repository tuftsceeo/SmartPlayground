#!/usr/bin/env python3
"""Copy the chatbot knowledge from ChatBroadcast/ into TeacherApp/.

    python3 TeacherApp/tools/copy_knowledge.py           copy
    python3 TeacherApp/tools/copy_knowledge.py --check   list differences, exit 1 if any

These parts are edited in ChatBroadcast only (see README.md). A file that
exists only in TeacherApp/ is reported, never deleted.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(DST), "ChatBroadcast")
PARTS = ("knowledge", "js/prompt", "js/roles.js", "js/upload.js")


def files(root):
    out = set()
    for part in PARTS:
        path = os.path.join(root, part)
        if os.path.isfile(path):
            out.add(part)
        for base, _dirs, names in os.walk(path):
            for n in names:
                out.add(os.path.relpath(os.path.join(base, n), root).replace(os.sep, "/"))
    return out


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    check = "--check" in sys.argv[1:]
    src, dst = files(SRC), files(DST)
    changed = [f for f in sorted(src)
               if f not in dst or read(os.path.join(SRC, f)) != read(os.path.join(DST, f))]
    for f in changed:
        print(("differs: " if check else "copied: ") + f)
        if not check:
            to = os.path.join(DST, f)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copyfile(os.path.join(SRC, f), to)
    extra = sorted(dst - src)
    for f in extra:
        print("only in TeacherApp: " + f)
    if not changed and not extra:
        print("in step")
    return 1 if check and (changed or extra) else 0


if __name__ == "__main__":
    sys.exit(main())
