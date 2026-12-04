"""drive.py LOG A=PORT [B=PORT] -- two-controller driver for the joint hardware run.

Adapted from docs_and_design/2026-11-18-multi-controller-bench/multi.py. Reads
JSON commands from stdin, one per line, as  LABEL {json}  (e.g.
  A {"cmd":"fleet.scan"}
  sleep 2
) and logs every non-heartbeat reply with host time and label to LOG (JSONL).
Run identify on every controller at start. Close ports on EOF.
"""
import json
import sys
import threading
import time

import serial

logpath = sys.argv[1]
ctrls = dict(a.split("=", 1) for a in sys.argv[2:])
lock = threading.Lock()
log = open(logpath, "a")
ports = {}
rid = [3000]
stop = threading.Event()


def mark(c, **kw):
    kw["ta"] = round(time.time(), 3)
    kw["c"] = c
    with lock:
        log.write(json.dumps(kw) + "\n")
        log.flush()


def reader(c, s):
    buf = b""
    while not stop.is_set():
        try:
            chunk = s.read(4096)
        except Exception as e:
            mark(c, readerr=str(e))
            time.sleep(1)
            continue
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            line = line.decode("utf-8", "replace").strip()
            if not line:
                continue
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                except ValueError:
                    mark(c, raw=line[:300])
                    continue
                if obj.get("type") != "heartbeat":
                    mark(c, rx=obj, n=len(line))
                    print(c, line[:300], flush=True)
            else:
                mark(c, raw=line[:300])


def send(c, obj):
    with lock:
        rid[0] += 1
        obj.setdefault("id", rid[0])
    ports[c].write((json.dumps(obj) + "\n").encode())
    ports[c].flush()
    mark(c, sent=obj)


for c, p in ctrls.items():
    ports[c] = serial.Serial(p, baudrate=115200, timeout=0.05)
time.sleep(0.3)
for c, s in ports.items():
    s.reset_input_buffer()
    threading.Thread(target=reader, args=(c, s), daemon=True).start()
for c in ports:
    send(c, {"cmd": "identify"})
time.sleep(2.0)
for line in sys.stdin:
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("sleep"):
        time.sleep(float(line.split()[1]))
        continue
    c, js = line.split(None, 1)
    send(c, json.loads(js))
time.sleep(3.0)
stop.set()
for s in ports.values():
    s.close()
