#!/usr/bin/env python3
"""Bench script for the Dial's backup send (send_mode.py). Drives the Dial over USB, without the app.

    python3 tools/send_mode_bench.py DIAL restarts 5 [ask]          step 1
    python3 tools/send_mode_bench.py DIAL round KIND [force|nolimit]   KIND: normal, big, long
    python3 tools/send_mode_bench.py DIAL restarts-send 5           needs the test build
    python3 tools/send_mode_bench.py DIAL testbuild DIR             write the test build's two files to DIR

`force` and `restarts-send` need the test build: bdial_server with one more command, t.force, that makes
the next loop act as if the radio had refused, and fleet with mem_info() just before the memory check.
`nolimit` too: the send goes on whatever that check says, so only a real refusal starts the backup. --log DIR: raw logs (addresses replaced by names) and
results.json. --wands PORT,PORT: record these ports too, listening only.
"""
import argparse
import base64
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.dirname(HERE)
MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")
REFUSED = "ESP_ERR_ESPNOW_NO_MEM"


class Names:
    """Address -> wand 1, wand 2, display, for logs that hold no address."""

    def __init__(self):
        self.d = {}

    def name(self, mac):
        mac = mac.upper()
        if mac.startswith("02:00:00"):
            return "made-up"
        return self.d.setdefault(mac, "device %d" % (len(self.d) + 1))

    def clean(self, text):
        return MAC.sub(lambda m: self.name(m.group(0)), text)


class Port(threading.Thread):
    """Reads one port into a list of (time, line), and opens it again after a restart."""

    def __init__(self, path):
        super().__init__(daemon=True)
        self.path, self.lines, self.stop = path, [], False
        self.gone = self.back = None
        self.ser = self.open()
        self.start()

    def open(self):
        import serial
        return serial.Serial(self.path, 115200, timeout=0.02, write_timeout=3)

    def run(self):
        buf = b""
        while not self.stop:
            try:
                data = self.ser.read(4096)
                if not os.path.exists(self.path):
                    raise OSError("gone")
            except Exception:
                self.gone = time.time()
                try:
                    self.ser.close()
                except Exception:
                    pass
                while not self.stop:
                    try:
                        self.ser = self.open()
                        self.back = time.time()
                        break
                    except Exception:
                        time.sleep(0.02)
                buf = b""
                continue
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self.lines.append((time.time(), line.decode("utf8", "replace").strip()))

    def close(self):
        self.stop = True
        self.join(2)
        self.ser.close()


class Dial(Port):
    rid = 0

    def write(self, cmd, **kw):
        Dial.rid += 1
        kw.update(cmd=cmd, id=Dial.rid)
        line = json.dumps(kw, separators=(",", ":"))
        try:
            self.ser.write(line.encode() + b"\n")
        except Exception:
            return None, len(line)
        return Dial.rid, len(line)

    def events(self, since):
        for t, line in list(self.lines[since:]):
            if line.startswith("{"):
                try:
                    yield t, json.loads(line)
                except ValueError:
                    pass

    def wait(self, test, secs, since):
        end = time.time() + secs
        while time.time() < end:
            for t, e in self.events(since):
                if test(e):
                    return t, e
            time.sleep(0.005)
        return None, None

    def ask(self, cmd, secs=15, **kw):
        mark = len(self.lines)
        rid, n = self.write(cmd, **kw)
        t, e = self.wait(lambda e: e.get("id") == rid and e.get("type") != "bye", secs, mark)
        if e is None or e.get("type") == "error":
            raise SystemExit("STOP: %s answered %s" % (cmd, e))
        return e


def crashed(port, mark):
    """Lines that show a crash. Not the screen library's "schedule queue full": it goes on after that."""
    lines = [ln for _, ln in port.lines[mark:]]
    return [ln for i, ln in enumerate(lines) if '"fatal"' in ln or ln.startswith(">>>")
            or ("Traceback" in ln and "schedule queue full" not in " ".join(lines[i:i + 4]))]


def restart(d, ask):
    """Seconds after the restart command. ask: identify once a second, then fleet.scan."""
    mark, d.gone, d.back = len(d.lines), None, None
    t0 = time.time()
    d.write("reboot", hard=True)
    out = {"ask": ask}
    while d.back is None:
        if time.time() - t0 > 40:
            raise SystemExit("STOP: the Dial did not come back on USB")
        time.sleep(0.005)
    out["usb_gone"], out["usb_back"] = round(d.gone - t0, 2), round(d.back - t0, 2)
    mark = len([1 for t, _ in d.lines if t < d.back])
    if ask:
        ids, t = [], None
        while t is None and time.time() - t0 < 60:
            ids.append(d.write("identify")[0])
            t, e = d.wait(lambda e: e.get("type") == "identity" and e.get("id") in ids, 1, mark)
        if t is None:
            raise SystemExit("STOP: no answer to identify in 60 s")
        out["answers"], out["asked"] = round(t - t0, 2), len(ids)
        m = len(d.lines)
        while time.time() - t0 < 60:
            rid, _ = d.write("fleet.scan")
            t, e = d.wait(lambda e: e.get("id") == rid, 3, m)
            if e and e.get("type") == "ok":
                out["scan_ok"] = round(t - t0, 2)
                break
            time.sleep(0.5)
        t, _ = d.wait(lambda e: e.get("type") == "status_report", 8, m)
        out["first_device"] = t and round(t - t0, 2)
        d.wait(lambda e: e.get("type") == "status_done", 10, m)
    t, _ = d.wait(lambda e: True, 60, mark)
    out["first_message"] = t and round(t - t0, 2)
    t, e = d.wait(lambda e: e.get("type") == "heartbeat", 60, mark)
    out["heartbeat_at"], out["up"] = t and round(t - t0, 2), e and e["up"]
    bad = crashed(d, mark)
    if bad or t is None:
        raise SystemExit("STOP: after the restart: %s" % (bad or "no heartbeat"))
    return out


def scan(d, want=3):
    """{mac: status_report}, or a stop if not every device answers."""
    for _ in range(4):
        mark = len(d.lines)
        d.ask("fleet.scan")
        d.wait(lambda e: e.get("type") == "status_done", 12, mark)
        seen = {e["mac"]: e for _, e in d.events(mark) if e.get("type") == "status_report"}
        if len(seen) == want:
            return seen
        time.sleep(4)
    raise SystemExit("NOT COUNTED: %d of %d devices answered" % (len(seen), want))


def label(names, seen):
    n = 0
    for mac in sorted(seen):
        disp = "display" in (str(seen[mac].get("kind")) + str(seen[mac].get("role")))
        n += not disp
        names.d[mac.upper()] = "display" if disp else "wand %d" % n


WAND = '''"""%(slug)s -- bench game: quiet, lights nothing, leaves on a stop or a new game."""
import time

COMMANDS = %(tags)r


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "code_push", "start_game"):
            return
        time.sleep_ms(20)
'''
DISP = '''"""%(slug)s -- bench game: shows nothing, leaves on a stop or a new game."""
import time


def play(nfc, panel, enow):
    while True:
        mt, data, mac = enow.poll()
        if mt in ("stop", "code_push", "start_game"):
            return
        time.sleep_ms(20)
'''


def pad(text, size):
    while len(text) < size:
        text += "# " + "x" * min(77, max(0, size - len(text) - 3)) + "\n"
    return text[:size].encode() if size else text.encode()


def make_game(slug, kind):
    """[(path, bytes)] in the app's order: wand, tags, display, icons."""
    big = kind == "big"
    tags = ["tag%02d" % i for i in range(12 if big else 3)]
    base = "/flash/games/" + slug
    icon = open(os.path.join(FW, "games", "goalrace_icons", "tree.py"), "rb").read()
    files = [(base + ".py", pad(WAND % {"slug": slug, "tags": tags}, 31900 if big else 3700)),
             (base + ".tags.json", json.dumps(tags).encode()),
             (base + "_icon.py", pad(DISP % {"slug": slug}, 2400))]
    return files + [(base + "_icons/icon%02d.py" % i, icon) for i in range(1, (16 if big else 3) + 1)]


def upload(d, files):
    for path, data in files:
        d.ask("file.begin", path=path, size=len(data), sha=hashlib.sha256(data).hexdigest())
        for seq in range((len(data) + 1023) // 1024):
            d.ask("file.chunk", seq=seq,
                  data=base64.b64encode(data[seq * 1024:(seq + 1) * 1024]).decode())
        d.ask("file.end")


def held(report):
    """The games a device says it holds: "g" is a list of slugs or [slug, mode]."""
    return [g if isinstance(g, str) else g[0] for g in (report.get("g") or [])]


def distribute_args(slug, seen, long):
    """replace: a full device drops only an older test game (t_...), never one of its own."""
    rep = {}
    for mac, r in seen.items():
        have = held(r)
        old = [g for g in have if g.startswith("t_") and g != slug]
        if old:
            rep[mac] = old[0]
        elif len(have) >= 3 and slug not in have:
            raise SystemExit("STOP: a device is full and holds no test game to drop")
    args = {"slug": slug, "macs": list(seen)}
    if long:
        i = 0
        while len(json.dumps(dict(args, replace=rep, cmd="fleet.distribute", id=100),
                             separators=(",", ":"))) < 1700:
            i += 1
            rep["02:00:00:00:%02X:%02X" % (i // 256, i % 256)] = "made_up_game_%03d" % i
    if rep:
        args["replace"] = rep
    return args


def send(d, names, args, icons, force):
    """Run one send and follow it, over a backup restart if there is one."""
    mark = len(d.lines)
    t0 = time.time()
    rid, n = d.write("fleet.distribute", **args)
    out = {"line": n, "way": "fast", "done_at": {}, "seconds": None}
    asked = forced = restarted = None
    while time.time() - t0 < 240:
        done = None
        for t, e in d.events(mark):
            k = e.get("type")
            if k == "error" and e.get("id") == rid:
                raise SystemExit("STOP: fleet.distribute answered %s" % e)
            if k == "dist_restart":
                out["way"], out["why"] = "backup", e["why"]
                restarted = restarted or t
            elif k == "send_mode":
                out["can_send_at"] = round(t - t0, 1)
            elif k == "dist_progress" and e.get("ok") is None and restarted and t > restarted:
                out.setdefault("first_told_at", round(t - t0, 1))   # send_mode itself can be missed
            elif k == "dist_progress" and e.get("ok") is not None:
                who = names.name(e["mac"])
                out["done_at"].setdefault(who, [e["ok"], e.get("why"), round(t - t0, 1)])
            elif k == "dist_done":
                done = t
        if force and forced is None and (force == "now" or out["done_at"]):
            forced = time.time()
            d.write("t.force")
        if restarted and done is None and d.back and d.back > restarted and (
                asked is None or time.time() - asked > 2.5):
            asked = time.time()         # as the app does until it is answered
            if not any(e.get("type") == "identity" and t > restarted for t, e in d.events(mark)):
                d.write("identify")
        if done is not None:
            out["seconds"] = round(done - t0, 1)
            break
        time.sleep(0.05)
    out["refusals"] = sum(REFUSED in ln for _, ln in d.lines[mark:])
    out["room"] = [ln for _, ln in d.lines[mark:] if ln.startswith("# send room")]
    out["free_piece"] = [int(x) * 16 for _, ln in d.lines[mark:]
                         for x in re.findall(r"max free sz: (\d+)", ln)][:1]
    out["block"] = [int(x) for _, ln in d.lines[mark:]
                    for x in re.findall(r"max new split: (\d+)", ln)][:1]     # before the check
    out["all_ok"] = len(out["done_at"]) == len(args["macs"]) and all(v[0] for v in out["done_at"].values())
    if out["way"] == "backup":          # it must go back to normal by itself
        ids, t, end = [], None, time.time() + 90
        m = len(d.lines)
        while t is None and time.time() < end:
            ids.append(d.write("info")[0])
            t, e = d.wait(lambda e: e.get("type") == "info" and e.get("id") in ids, 1, m)
        out["normal_again_at"] = t and round(t - t0, 1)
    out["crash"] = crashed(d, mark)
    return out


def dial_games(d):
    return sorted(g["slug"] for g in d.ask("games.list")["list"])


def run_round(d, names, kind, force, limit_off):
    for g in dial_games(d):             # only this script's own games
        if g.startswith("t_sm_"):       # file.begin clears the icons, which games.delete leaves
            d.ask("file.begin", path="/flash/games/%s.py" % g, size=0)
            d.ask("file.abort")
            d.ask("games.delete", slug=g)
    had = dial_games(d)
    out = {"kind": kind, "limit_off": limit_off, "forced": bool(force), "restart": restart(d, False)}
    time.sleep(3)
    seen = scan(d)
    label(names, seen)
    out["before"] = {names.name(m): held(r) for m, r in seen.items()}
    slug = "t_sm_%05d" % (int(time.time()) % 100000)
    files = make_game(slug, kind)
    t = time.time()
    upload(d, files)
    d.ask("games.rescan", secs=40, active=slug)
    out["upload_s"] = round(time.time() - t, 1)
    args = distribute_args(slug, seen, kind == "long")
    if limit_off:
        d.write("t.nolimit")
        time.sleep(0.5)
    out.update(send(d, names, args, files, force))
    time.sleep(12)                      # devices restart into the game
    after = scan(d)
    out["has_game"] = {names.name(m): slug in held(r) for m, r in after.items()}
    lost = {names.name(m): sorted(set(held(r)) - set(held(after[m])))
            for m, r in seen.items() if m in after}
    out["dropped"] = {k: v for k, v in lost.items() if v}
    out["slug"] = slug
    out["dial_games_ok"] = dial_games(d) == sorted(had + [slug])
    out["pass"] = bool(out["all_ok"] and all(out["has_game"].values()) and not out["crash"] and out["dial_games_ok"]
                       and (out["way"] == "fast" or out.get("normal_again_at")))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dial")
    ap.add_argument("what", choices=["restarts", "restarts-send", "round", "games", "testbuild"])
    ap.add_argument("arg", nargs="?", default="")
    ap.add_argument("mod", nargs="?", default="")
    ap.add_argument("--log", default=".")
    ap.add_argument("--wands", default="")
    a = ap.parse_args()
    if a.what == "testbuild":
        src = open(os.path.join(FW, "bdial_server.py")).read()
        key = '            "fleet.cancel": self.do_fleet_cancel,\n'
        assert src.count(key) == 1
        src = src.replace(key, key + '            "t.force": lambda cmd, rid: setattr(self.code.mgr, "refused", 1),\n'
                          '            "t.nolimit": lambda cmd, rid: setattr(self.fleet, "nolimit", True),\n')
        open(os.path.join(a.arg, "bdial_server.py"), "w").write(src)
        src = open(os.path.join(FW, "fleet.py")).read()
        key = "        gc.collect()\n        try:\n            piece"
        assert src.count(key) == 1
        src = src.replace(key, "        gc.collect()\n        import micropython\n        micropython.mem_info()\n"
                          "        try:\n            piece")
        assert src.count("        return ok\n") == 1 and src.count("    sender = None") == 1
        src = src.replace("        return ok\n", "        return ok or self.nolimit\n")
        src = src.replace("    sender = None", "    nolimit = False\n    sender = None")
        open(os.path.join(a.arg, "fleet.py"), "w").write(src)
        return
    ports = [a.dial] + [p for p in a.wands.split(",") if p]
    held = subprocess.run(["lsof"] + ports, capture_output=True, text=True).stdout
    if held:
        raise SystemExit("STOP: a port is in use:\n" + held)
    os.makedirs(a.log, exist_ok=True)
    names, others, result = Names(), [], None
    d = Dial(a.dial)
    try:
        others = [Port(p) for p in a.wands.split(",") if p]
        time.sleep(1)
        if a.what == "restarts":
            result = []
            for _ in range(int(a.arg)):
                result.append(restart(d, a.mod == "ask"))
                print(result[-1], flush=True)
                time.sleep(3)
        elif a.what == "games":
            result = dial_games(d)
        elif a.what == "restarts-send":
            seen = scan(d)
            label(names, seen)
            slug = a.mod
            result = []
            for _ in range(int(a.arg)):
                result.append(send(d, names, distribute_args(slug, seen, False), None, "now"))
                print(result[-1], flush=True)
                time.sleep(12)
                seen = scan(d)
        else:
            result = run_round(d, names, a.arg, "partway" if a.mod == "force" else None, a.mod in ("nolimit", "force"))
        print(names.clean(json.dumps(result)))
    finally:
        stamp = time.strftime("%m%d-%H%M%S")
        d.close()
        for p in others:
            p.close()
        for i, p in enumerate([d] + others):
            with open(os.path.join(a.log, "%s-%s-%s.log" % (stamp, a.what, "dial" if not i else "usb%d" % i)), "w") as f:
                for t, line in p.lines:
                    f.write(names.clean("[%s.%03d] %s\n" % (time.strftime("%H:%M:%S", time.localtime(t)), t % 1 * 1000, line)))
        if result is not None:
            with open(os.path.join(a.log, "results.jsonl"), "a") as f:
                f.write(names.clean(json.dumps({"at": stamp, "what": a.what, "arg": a.arg, "mod": a.mod, "result": result})) + "\n")


if __name__ == "__main__":
    main()
