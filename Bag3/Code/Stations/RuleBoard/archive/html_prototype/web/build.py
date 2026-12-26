"""Makes ../rule-board.html, one file that opens with a double click.

    python3 web/build.py            write it
    python3 web/build.py --check    exit 1 if it is out of date

Packs in MicroPython, the wand's own library files, the wand game, the board
code and the fakes. Run it after changing any of them.
"""

import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
LIB = os.path.join(ROOT, "../../Wand Module/lib")
OUT = os.path.join(HERE, "../rule-board.html")
FILES = ([(LIB, n) for n in ("leds", "brightness", "hubtype", "nfc_reader", "pn532",
                             "opt3002", "game_tags")]
         + [(os.path.join(ROOT, "wand"), "ruleboard")]
         + [(os.path.join(ROOT, "board"), n) for n in ("config", "rules", "readers", "epaper",
                                                       "station", "pictures")]
         + [(os.path.join(ROOT, "fakes"), "world")])


def read(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def build():
    with open(os.path.join(HERE, "vendor/micropython.wasm"), "rb") as f:
        wasm = base64.b64encode(f.read()).decode()
    data = json.dumps({"files": {n + ".py": read(d, n + ".py") for d, n in FILES},
                       "page": read(HERE, "page.py"), "wasm": wasm}).replace("<", "\\u003c")
    engine = read(HERE, "vendor/micropython.mjs").replace("</script", "<\\/script")
    page = read(HERE, "template.html")
    return page.replace("/*DATA*/", data).replace("/*MICROPYTHON*/", engine)


page = build()
if "--check" in sys.argv:
    ok = os.path.exists(OUT) and read(OUT) == page
    print("up to date" if ok else "rule-board.html is out of date: run web/build.py")
    sys.exit(0 if ok else 1)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write(page)
print("wrote %s, %d KB" % (os.path.relpath(OUT), len(page) // 1024))
