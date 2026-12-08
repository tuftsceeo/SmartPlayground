"""check.py LOG -- list each status_report in a drive.py log: controller, label,
heading (cls vs that controller's host_id), v, r, g and reply size in bytes."""
import json
import sys

host = {}
rows = []
for line in open(sys.argv[1]):
    e = json.loads(line)
    rx = e.get("rx")
    if not rx:
        continue
    if rx.get("type") == "identity":
        host[e["c"]] = rx.get("host_id")
    elif rx.get("type") == "status_report":
        rows.append((e["c"], rx, e.get("n")))
    elif rx.get("type") == "status_done":
        print(f"{e['c']} status_done n={rx.get('n')}")
for c, rx, n in rows:
    cls = rx.get("cls")
    if not cls:
        head = "Not assigned"
    elif cls == host.get(c):
        head = "Mine"
    else:
        head = "Other controller"
    label = rx.get("nk") or rx.get("mac", "")[-5:]
    flag = "" if (n or 0) <= 240 else "  OVER 240"
    print(f"{c} {rx.get('kind')} {label:10} {head:17} v={rx.get('v')} r={rx.get('r')} g={rx.get('g')} {n}B{flag}")
