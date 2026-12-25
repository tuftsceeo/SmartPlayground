"""A crowded room: 1, 3 or 8 teacher controllers with 10, 17 or 30 wands.

Runs the real wand, Broadcast Dial and Broadcast Box code on roomsim (one
virtual clock, one shared radio). Compare with the bench first: room_bench.py.

Each room: every wand boots unclaimed and is tapped on its controller's claim
card while the controllers scan; then 70 s of scans; 70 s of scans with Find
Me; then every controller sends one game to its own wands at the same moment.

States: rest = lying still (NFC asleep), hand = being moved, game = in a game.

Run: python3 tools/devtests/test_room.py [options]
  --seeds N       rooms per case (default 1, about a minute on 4 CPUs)
  --hubs 1,3,8  --wands 10,17,30  --states rest,hand,game
  --fix a+b       apply FIXES (below) to a throwaway copy of the firmware
  --half          with --fix: only every second wand gets the fix
  --rev REV       firmware of a git revision, e.g. e2aa0aef^
  --loss X  --msg-ms X  --hub-ms X    vary the model: lost frames (0.004),
                  time to read a message (0), controller loop work (6)
  --json FILE     also write the raw per-room results

Exits 1 if a check in CHECKS fails.
"""
import json
import multiprocessing
import os
import shutil
import sys
import tempfile
from statistics import mean, median

import roomsim
from room_bench import LOSS

GAME = "picturemoves"       # polls the radio every 40 ms, ends only on stop or a card
SENT = "colorsays"
SCAN_MS = 6300
SCANS, FINDS, SEND = 85_000, 155_000, 235_000
SEND_LIMIT = 240_000
MODEL = {"loss": LOSS}

ESPNOW = os.path.join(roomsim.WAND_DIR, "lib", "espnow_manager.py")
FLEETS = [os.path.join(d, "fleet.py") for d in (roomsim.DIAL_DIR, roomsim.BOX_DIR)]

# Trial fixes: name -> [(file, old, new)]. Applied to a temporary copy only.

FIXES = {
    # wand: read up to 12 waiting messages a pass, skipping other devices' reports
    "drain": [(ESPNOW, "    def poll(self, timeout_ms=0):\n", '''    def poll(self, timeout_ms=0):
        for _ in range(12):
            r = self._poll_one(timeout_ms)
            if r[0] is not None and r[0] != "status_report":
                return r
            if not self.enow.any():
                break
            timeout_ms = 0
        return None, None, None

    def _poll_one(self, timeout_ms=0):
''')],
    # wand: one report copy, not two
    "one_report": [(ESPNOW, "        self._pending_report_second_due = time.ticks_add(now, REPORT_GAP_MS)\n",
                    "        self._pending_report_due = None\n")],
    # controller: forward every report heard, also between its own scans
    "listen": [(f, "        if self._scan_until is None and self._expect.pop(_norm(mac), None) is None:\n            return\n",
                "        self._expect.pop(_norm(mac), None)\n") for f in FLEETS],
    # controller: 12 s window instead of 6 s
    "window12": [(f, "SCAN_MS = 6000 ", "SCAN_MS = 12000 ") for f in FLEETS],
    # controller: Find Me one-to-one (up to 3 tries) instead of 3 broadcasts
    "find_direct": [(f, '''        self._repeat({"type": "find_device", "mac": mac, "cls": HOST_ID})''',
                     '''        for _ in range(3):
            if self._send_one(mac, {"type": "find_device", "mac": mac, "cls": HOST_ID}):
                break''') for f in FLEETS],
}


def make_tree(rev, fixes):
    tmp = tempfile.mkdtemp(prefix="roomtest-")
    if rev:
        roomsim.export_tree(rev, tmp)
    else:
        for d in (roomsim.WAND_DIR, roomsim.DIAL_DIR, roomsim.BOX_DIR):
            shutil.copytree(os.path.join(roomsim.CODE, d), os.path.join(tmp, d))
    for name in fixes:
        for path, old, new in FIXES[name]:
            p = os.path.join(tmp, path)
            with open(p) as f:
                s = f.read()
            if s.count(old) != 1:
                raise SystemExit("fix %s: text not found once in %s" % (name, path))
            with open(p, "w") as f:
                f.write(s.replace(old, new))
    games = os.path.join(tmp, "room_games")
    os.makedirs(games)
    for g in (GAME, SENT):
        shutil.copy(os.path.join(roomsim.CODE, roomsim.WAND_DIR, "games", g + ".py"), games)
    return tmp


def wand_running(w):
    m = w.mods.get("main")
    return getattr(m, "_RUNNING", None) if m else None


def run_room(job):
    tree, n_hubs, n_wands, state, seed = job
    plain = MODEL.get("plain", tree)        # firmware of wands left without the fix
    room = roomsim.Room("%d/%d/%d" % (seed, n_hubs, n_wands), loss=MODEL["loss"])
    rng, games = room.rng, os.path.join(tree, "room_games")
    wands = [room.add_wand("98:A3:16:%02X:%02X:%02X" % (0x80 + i, rng.randrange(256), 4 * rng.randrange(64)),
                           plain if i % 2 else tree, games=[os.path.join(games, GAME + ".py")]) for i in range(n_wands)]
    hubs = [room.add_hub("10:51:DB:5%X:%02X:%02X" % (i, 0x10 + i, 4 * rng.randrange(64)), tree,
                         kind="box" if i % 3 == 2 else "dial",
                         games=[os.path.join(games, SENT + ".py")]) for i in range(n_hubs)]
    macs = [w.mac_str if hasattr(w, "mac_str") else ":".join("%02X" % b for b in w.mac) for w in wands]
    owner = {m: hubs[i % n_hubs] for i, m in enumerate(macs)}
    by_mac = dict(zip(macs, wands))
    scans, finds, broke = [], [], []

    def scan(h):
        if room.now() < SEND - 7000:
            scans.append((room.now(), h))
            h.cmd("fleet.scan")
            room.k.after(rng.uniform(6500, 13500), lambda: scan(h))

    def find(h):
        if room.now() < SEND - 7000:
            mine = [m for m in macs if owner[m] is h]
            m = rng.choice(mine)
            finds.append((room.now(), m, wand_running(by_mac[m])))
            h.cmd("fleet.find", mac=m)
            room.k.after(rng.uniform(5000, 11000), lambda: find(h))

    for h in hubs:
        room.k.after(rng.uniform(5000, 12000), lambda h=h: scan(h))
        room.k.after(FINDS + rng.uniform(0, 5000), lambda h=h: find(h))
    for m, w in by_mac.items():
        room.k.after(rng.uniform(8000, 28000), lambda m=m, w=w: w.tap("claim@" + owner[m].host_id))
    room.wait(45_000)
    claims_wrong = sum(by_mac[m].cls() != owner[m].host_id for m in macs)
    for w in wands:
        w.moving = state == "hand"
        if state == "game":     # picked up, tapped, put down
            w.moving = True
            room.k.after(1500, lambda w=w: w.tap(GAME))
            room.k.after(6000, lambda w=w: setattr(w, "moving", False))
    room.wait(SCANS - room.now())
    started = sum(wand_running(w) == GAME for w in wands)
    room.wait(SEND - room.now())
    ended = sum(wand_running(w) != GAME for w in wands) if state == "game" else 0

    t_send = room.now()
    for h in hubs:
        mine = [m for m in macs if owner[m] is h]
        if mine:
            h.cmd("fleet.distribute", slug=SENT, macs=mine)
    while room.now() < t_send + SEND_LIMIT and not all(h.got("dist_done", t_send) for h in hubs):
        room.wait(1000)
    room.wait(3000)
    with open(os.path.join(games, SENT + ".py"), "rb") as f:
        want = f.read()
    sends = {"ok": 0, "failed_has_game": 0, "failed_no_game": 0, "ok_no_game": 0, "why": {}}
    for h in hubs:
        for _, e in h.got("dist_progress", t_send):
            if e["ok"] is None:
                continue
            p = by_mac[e["mac"]].path("games/%s.py" % SENT)
            has = os.path.isfile(p) and open(p, "rb").read() == want
            if e["ok"]:
                sends["ok" if has else "ok_no_game"] += 1
            else:
                sends["failed_has_game" if has else "failed_no_game"] += 1
                sends["why"][e["why"]] = sends["why"].get(e["why"], 0) + 1
    done = [h.got("dist_done", t_send) for h in hubs]
    sends["controllers_never_done"] = sum(not d for d in done)
    sends["last_done_s"] = max([(d[0][0] - t_send) / 1000 for d in done if d], default=None)

    # lists
    def missed(lo, hi):
        out = []
        for t, h in scans:
            if lo <= t < hi:
                out.append(n_wands - len({e["mac"] for x, e in h.got("status_report", t) if x < t + SCAN_MS}))
        return out

    full, bad_cls = [], 0
    for h in hubs:
        t0 = min(t for t, g in scans if g is h and t >= SCANS)
        seen = {}
        for x, e in h.got("status_report", t0):
            seen.setdefault(e["mac"], x)
            bad_cls += e.get("cls") != owner[e["mac"]].host_id
        full.append((max(seen.values()) - t0) / 1000 if len(seen) == n_wands else None)

    # Find Me: the target chirps or runs finddevice; nobody else may react
    late, lost, never = [], 0, 0
    for t, m, _ in finds:
        w = by_mac[m]
        hit = [x for x, l in w.log if t <= x < t + 40_000 and ("findme: kept" in l or "finddevice" in l)]
        if hit:
            late.append((hit[0] - t) / 1000)
        lost += not hit or hit[0] >= t + 8000
        never += not hit
    wrong_find = 0
    for m, w in by_mac.items():
        for x, l in w.log:
            if ("findme: kept" in l or "finddevice" in l) and FINDS <= x < SEND:
                wrong_find += not any(m == fm and t <= x < t + 40_000 for t, fm, _ in finds)
    res = {"hubs": n_hubs, "wands": n_wands, "state": state, "seed": seed,
           "claims_wrong": claims_wrong, "list_cls_wrong": bad_cls,
           "missed_scans": missed(SCANS, FINDS), "missed_finds": missed(FINDS, SEND),
           "full_s": full, "finds": len(finds), "find_lost": lost, "find_never": never, "find_late_s": late,
           "find_wrong_wand": wrong_find, "game_started": started, "game_ended": ended, "sends": sends,
           "wand_drops": sum(w.radio.dropped for w in wands), "hub_drops": sum(h.radio.dropped for h in hubs),
           "crashed": [d.name for d in wands + hubs if d.crashed]}
    room.close()
    return res


def run(tree, hubs, sizes, states, seeds):
    jobs = [(tree, h, n, s, k) for h in hubs for n in sizes for s in states for k in range(1, seeds + 1)]
    jobs.sort(key=lambda j: -(j[1] + 4) * j[2])     # biggest rooms first
    with multiprocessing.Pool() as pool:
        return pool.map(run_room, jobs, chunksize=1)


def show(results, hubs, sizes, states):
    print("%-4s %4s %5s | %-21s | %-21s | %-15s | %-6s | %-25s | %-5s | %s" % (
        "", "", "", "MISSED PER SCAN", "MISSED, WITH FIND ME", "FULL LIST", "CLAIMS", "FIND ME", "GAMES", "SENDS"))
    print("%-4s %4s %5s | %-21s | %-21s | %-15s | %-6s | %-25s | %-5s | %s" % (
        "hubs", "wand", "state", "median mean max full%", "median mean max full%", "median max none", "wrong",
        ">8s never/sent median max", "ended", "ok  failed(has game) unfinished  last s"))
    for h in hubs:
        for n in sizes:
            for s in states:
                rs = [r for r in results if (r["hubs"], r["wands"], r["state"]) == (h, n, s)]

                def lists(key):
                    v = [x for r in rs for x in r[key]]
                    return "%6.1f %4.1f %3d %4.0f%%" % (median(v), mean(v), max(v), 100 * mean(x == 0 for x in v))
                full = [x for r in rs for x in r["full_s"]]
                ok = [x for x in full if x is not None]
                late = [x for r in rs for x in r["find_late_s"]]
                snd = [r["sends"] for r in rs]
                bad = sum(x["failed_no_game"] + x["failed_has_game"] for x in snd)
                print("%-4d %4d %5s | %s | %s | %6.1f %4.0f %3d | %6d | %4d %4d/%-4d %5.1f %5.1f | %5s | %3d %3d (%d) %6d %8.0f" % (
                    h, n, s, lists("missed_scans"), lists("missed_finds"),
                    median(ok) if ok else -1, max(ok, default=-1), len(full) - len(ok),
                    sum(r["claims_wrong"] + r["list_cls_wrong"] for r in rs),
                    sum(r["find_lost"] for r in rs), sum(r["find_never"] for r in rs), sum(r["finds"] for r in rs),
                    median(late) if late else -1, max(late, default=-1),
                    "%d" % sum(r["game_ended"] - (n - r["game_started"]) for r in rs) if s == "game" else "-",
                    sum(x["ok"] for x in snd), bad, sum(x["failed_has_game"] for x in snd),
                    sum(x["controllers_never_done"] for x in snd),
                    max((x["last_done_s"] or 0) for x in snd)))


CHECKS = (
    ("no device crashed", lambda r: not r["crashed"]),
    ("every claim went to the tapped controller", lambda r: r["claims_wrong"] + r["list_cls_wrong"] == 0),
    ("Find Me ended no game", lambda r: r["game_ended"] <= r["wands"] - r["game_started"] or r["state"] != "game"),
    ("only the wand asked for reacted to Find Me", lambda r: r["find_wrong_wand"] == 0),
    ("every Find Me was seen or heard within 8 s", lambda r: r["find_lost"] == 0),
    ("every scan listed every wand", lambda r: not any(r["missed_scans"] + r["missed_finds"])),
    ("every send finished and was reported right",
     lambda r: r["sends"]["controllers_never_done"] + r["sends"]["failed_no_game"]
     + r["sends"]["failed_has_game"] + r["sends"]["ok_no_game"] == 0),
)


def main():
    a = sys.argv[1:]

    def opt(name, default):
        return a[a.index(name) + 1] if name in a else default
    hubs = [int(x) for x in opt("--hubs", "1,3,8").split(",")]
    sizes = [int(x) for x in opt("--wands", "10,17,30").split(",")]
    states = opt("--states", "rest,hand,game").split(",")
    seeds = int(opt("--seeds", "1"))
    fixes = [f for f in opt("--fix", "").split("+") if f]
    rev = opt("--rev", None)
    MODEL["loss"] = float(opt("--loss", LOSS))      # pool workers inherit these
    roomsim.MSG_MS = float(opt("--msg-ms", roomsim.MSG_MS))
    roomsim.HUB_WORK_MS = float(opt("--hub-ms", roomsim.HUB_WORK_MS))
    tree = make_tree(rev, fixes)
    if "--half" in a:
        MODEL["plain"] = make_tree(rev, [])
    try:
        res = run(tree, hubs, sizes, states, seeds)
    finally:
        for t in {tree, MODEL.get("plain", tree)}:
            shutil.rmtree(t, ignore_errors=True)
    print("SIMULATED. firmware: %s%s, %d rooms per case" % (
        rev or "working tree", " + " + "+".join(fixes) + (" on half the wands" if "--half" in a else "") if fixes else "", seeds),
          "loss %g, message %g ms, controller loop %g ms" % (MODEL["loss"], roomsim.MSG_MS, roomsim.HUB_WORK_MS))
    show(res, hubs, sizes, states)
    if "--json" in a:
        with open(opt("--json", ""), "w") as f:
            json.dump(res, f)
    print()
    bad = False
    for name, ok in CHECKS:
        n = sum(not ok(r) for r in res)
        bad |= n > 0
        print("%s  %s%s" % ("FAIL" if n else "ok  ", name, " (%d of %d rooms)" % (n, len(res)) if n else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
