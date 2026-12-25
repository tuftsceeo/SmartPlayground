"""Replay the 2026-11-18 bench on roomsim and score both logs the same way.

Reads the recorded command times (run, run2, t1, t2, t3ctl .jsonl in
docs_and_design/2026-11-18-multi-controller-bench/), sends the same commands
at the same virtual times to simulated controllers with the same 17 device
MACs (one was an Icon Display; it runs as a wand here),
and prints bench beside simulator.

Run: python3 tools/devtests/room_bench.py            pre-fix code (e2aa0aef^)
     python3 tools/devtests/room_bench.py --today    the working tree
     options: --seeds N (default 4)  --only t3ctl,run

e2aa0aef^ must be in the clone (git fetch --unshallow if it is not).
"""
import json
import multiprocessing
import os
import shutil
import sys
import tempfile
from collections import OrderedDict, defaultdict
from statistics import mean, median

import roomsim

BENCH = os.path.join(roomsim.CODE, "docs_and_design", "2026-11-18-multi-controller-bench")
PRE_FIX = "e2aa0aef^"
FILES = ("run", "run2", "t1", "t2", "t3ctl")
HUB_MACS = {"dialA": "10:51:DB:55:50:94", "dialB": "10:51:DB:56:00:4C",
            "box": "D0:CF:13:0E:CD:64"}
WARM_MS = 45_000        # boot, then 30 s still: every wand is NFC-asleep, as on the bench
SCAN_S = 6.3
SENT = ("follow_the_leade", "unicorn_detector")     # games the bench sent
LOSS = 0.004            # quiet bench scans: 2028 of 2040 report copies arrived


def slot(mac):
    return int(mac[-2:], 16) % 16


def load(name):
    """(rows of (t, ctl, phase, 'sent'|'rx', dict)) with t from the first row.
    A controller's rows end where its USB dropped (the Box, in k3_finds_real)."""
    out, t0, gone = [], None, set()
    for line in open(os.path.join(BENCH, name + ".jsonl")):
        r = json.loads(line)
        t0 = r["ta"] if t0 is None else t0
        if "readerr" in r:
            gone.add(r.get("c"))
        if r.get("c") in gone and "c" in r:
            continue
        for k in ("sent", "rx"):
            if k in r and isinstance(r[k], dict):
                out.append((r["ta"] - t0, r.get("c", "dialA"), r["ph"], k, r[k]))
    return out


def macs():
    return sorted({d["mac"] for r in load("run") for d in [r[4]]
                   if r[3] == "rx" and d.get("type") == "status_report"})


def replay(job):
    name, tree, seed, bench_macs, patch = job
    if patch:
        patch()
    rows = [r for r in load(name) if r[3] == "sent"]
    room = roomsim.Room(seed, loss=LOSS)
    games = [os.path.join(tree, "bench_games", g) for g in os.listdir(os.path.join(tree, "bench_games"))]
    for m in bench_macs:
        room.add_wand(m, tree, games=[g for g in games if os.path.basename(g)[:-3] not in SENT])
    hubs = {}
    for c in sorted({r[1] for r in rows}):
        hubs[c] = room.add_hub(HUB_MACS[c], tree, kind="box" if c == "box" else "dial", games=games)
    room.wait(WARM_MS)
    out = []
    for t, c, ph, _, cmd in rows:
        room.wait(max(0, WARM_MS + t * 1000 - room.now()))
        kw = {k: v for k, v in cmd.items() if k not in ("cmd", "id")}
        hubs[c].cmd(cmd["cmd"], **kw)
        out.append((t, c, ph, "sent", cmd))
    room.wait(40_000)
    for c, h in hubs.items():
        for t, e in h.events:
            if t >= WARM_MS:
                out.append(((t - WARM_MS) / 1000, c, "", "rx", e))
    crashed = [d.name for d in room.wands + room.hubs if d.crashed]
    waits = max(w.radio.max_wait for w in room.wands)
    stats = {"crashed": crashed, "wand_drops": sum(w.radio.dropped for w in room.wands),
             "hub_drops": sum(h.radio.dropped for h in room.hubs), "longest_wait_s": round(waits / 1000, 1)}
    room.close()
    return name, seed, sorted(out, key=lambda r: r[0]), stats


def score(rows):
    """phase -> {'scans': [distinct devices within SCAN_S], 'slots': {slot: hit rate},
    'union': devices heard first poll to last poll, 'late_copies': share of
    copy gaps over 0.35 s}"""
    reps = defaultdict(list)
    for t, c, _, k, d in rows:
        if k == "rx" and d.get("type") == "status_report":
            reps[c].append((t, d["mac"]))
    phases = OrderedDict()
    for t, c, ph, k, d in rows:
        if k == "sent" and d["cmd"] == "fleet.scan":
            phases.setdefault(ph, []).append((t, c))
    out = OrderedDict()
    for ph, scans in phases.items():
        counts, hits = [], defaultdict(int)
        for t, c in scans:
            got = {m for x, m in reps[c] if t <= x < t + SCAN_S}
            counts.append(len(got))
            for m in got:
                hits[m] += 1
        c0 = scans[0][1]
        gaps, last = [], {}
        lo, hi = scans[0][0], scans[-1][0] + SCAN_S
        for c in reps:
            for x, m in reps[c]:
                if lo <= x < hi:
                    if (c, m) in last and 0.02 < x - last[c, m] < 0.95:
                        gaps.append(x - last.pop((c, m)))
                    else:
                        last[c, m] = x
        by = defaultdict(list)
        for m in ALL:
            by[slot(m)].append(hits[m] / len(scans))
        out[ph] = {"scans": counts, "slots": {s: mean(v) for s, v in by.items()},
                   "union": len({m for x, m in reps[c0] if lo <= x <= scans[-1][0]}),
                   "late_copies": sum(g > 0.35 for g in gaps) / max(1, len(gaps))}
    return out


ALL = []


def bench_tree(rev):
    tmp = tempfile.mkdtemp(prefix="roombench-")
    if rev:
        roomsim.export_tree(rev, tmp)
    else:
        for d in (roomsim.WAND_DIR, roomsim.DIAL_DIR, roomsim.BOX_DIR):
            shutil.copytree(os.path.join(roomsim.CODE, d), os.path.join(tmp, d))
    os.makedirs(os.path.join(tmp, "bench_games"))
    # Three pulled games a wand, so status_report is about bench size.
    src = os.path.join(roomsim.CODE, roomsim.WAND_DIR, "games")
    for a, b in (("colorsays", "gait_detector"), ("echobeat", "ai_lesson_1"),
                 ("movemixer", "ai_lesson_2"), ("picturemoves", "follow_the_leade"),
                 ("colorsays", "unicorn_detector")):
        shutil.copy(os.path.join(src, a + ".py"), os.path.join(tmp, "bench_games", b + ".py"))
    return tmp


def compare(rev, seeds, only=FILES, patch=None, tree=None):
    ALL[:] = macs()
    made = tree or bench_tree(rev)
    jobs = [(f, made, s, ALL, patch) for f in only for s in range(1, seeds + 1)]
    try:
        with multiprocessing.Pool() as pool:
            done = pool.map(replay, jobs, chunksize=1)
    finally:
        if tree is None:
            shutil.rmtree(made, ignore_errors=True)
    res = []
    for f in only:
        bench = score(load(f))
        sims = [score(rows) for n, _, rows, _ in done if n == f]
        for ph, b in bench.items():
            s = [x[ph] for x in sims]
            res.append((f, ph, b, s))
    return res, [d[3] for d in done]


def show(res):
    def sl(d):
        return "/".join("%3.0f" % (100 * d[k]) for k in sorted(d))
    print("%-6s %-16s %5s | %-24s %-16s %4s | %-24s %-16s %4s" % (
        "file", "phase", "scans", "BENCH min/med/mean union", "slots 0/4/8/12 %", "late",
        "SIM   min/med/mean union", "slots 0/4/8/12 %", "late"))
    for f, ph, b, s in res:
        pooled = [n for x in s for n in x["scans"]]
        slots = {k: mean(x["slots"][k] for x in s) for k in b["slots"]}
        print("%-6s %-16s %5d | %2d /%5.1f /%5.1f    %4.0f %-16s %3.0f%% | %2d /%5.1f /%5.1f    %4.1f %-16s %3.0f%%" % (
            f, ph, len(b["scans"]), min(b["scans"]), median(b["scans"]), mean(b["scans"]), b["union"],
            sl(b["slots"]), 100 * b["late_copies"], min(pooled), median(pooled), mean(pooled),
            mean(x["union"] for x in s), sl(slots), 100 * mean(x["late_copies"] for x in s)))


def main():
    a = sys.argv[1:]
    seeds = int(a[a.index("--seeds") + 1]) if "--seeds" in a else 4
    only = a[a.index("--only") + 1].split(",") if "--only" in a else FILES
    rev = None if "--today" in a else PRE_FIX
    print("simulated code: %s, %d seeds; bench: logs of 2026-11-18" % (rev or "working tree", seeds))
    res, stats = compare(rev, seeds, only)
    show(res)
    print("crashed devices:", sorted({c for s in stats for c in s["crashed"]}) or "none",
          " frames dropped by full buffers: wands", sum(s["wand_drops"] for s in stats),
          "hubs", sum(s["hub_drops"] for s in stats),
          " longest a message waited in a wand: %.1f s" % max(s["longest_wait_s"] for s in stats))


if __name__ == "__main__":
    main()
