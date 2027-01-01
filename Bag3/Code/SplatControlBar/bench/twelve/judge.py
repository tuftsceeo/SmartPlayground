"""
judge.py -- what a raw log of the 12 Splat Test says
====================================================
judge(lines) sorts every loss: a drop, a restart (the stand-in's start count went up) or
unexplained (never came back). Works on a live run and on a saved raw.txt:
  python3 judge.py runs/<folder>/raw.txt [--need 12] [--minutes 60] [--count 3=7]
--count 3=7: stand-in 3 never came back, and its own file says 7 starts.
"""
import argparse
import json
import sys

DROPS_MAX = 1
BACK_MS = 10_000        # from the last time it was heard to playing again


def judge(lines, need=12, real=2, minutes=60, counts=None):
    counts = counts or {}
    events, seen, end, infos, bar_restart, state = [], set(), 0, 0, False, {}
    worst_loop = given_up = missed = refused = errors = 0
    for line in lines:
        again = line.startswith("K ")
        line = line[2:] if again else line
        a = line.split()
        if len(a) < 2:
            continue
        if a[0] == "I":
            infos += 1
            bar_restart = bar_restart or infos > 1
            continue
        if len(a[0]) != 1 or not a[1].isdigit():
            continue
        t = int(a[1])
        try:
            if a[0] in "BDL":
                if line not in seen:
                    seen.add(line)
                    events.append((t, len(events), a, line))
            elif a[0] == "T":
                state[int(a[3])] = [int(x) for x in a[4:]]
            elif a[0] == "R":
                refused, given_up, errors = int(a[3]), int(a[4]), int(a[5])
            elif a[0] == "G":
                worst_loop = max(worst_loop, int(a[4]))
            elif a[0] == "X":
                missed += int(a[3])
        except (ValueError, IndexError):
            continue                             # a cut line
        if not again and t < end - 5000:
            bar_restart = True
        end = max(end, t)
    events.sort(key=lambda e: e[:2])
    up, who, devices, losses, heard = set(), {}, {}, [], {}
    full_at, full_ms, last = None, 0, 0
    for t, _, a, line in events:
        if len(up) >= need:
            full_ms += t - last
        last = t
        spot = int(a[2])
        if a[0] == "B":
            who[spot] = (a[3], int(a[4]), int(a[5]))
            devices[a[3]] = int(a[4])
        elif a[0] == "D":
            heard = {int(x.split(":")[0]): int(x.split(":")[1]) for x in line.split("|")[1].split()}
        elif a[3] == "lost":
            up.discard(spot)
            addr, number, starts = who.get(spot, ("?", 0, 0))
            losses.append(dict(t=t, spot=spot, addr=addr, number=number, starts=starts,
                               silent=heard.get(spot), others={s: m for s, m in heard.items() if s != spot},
                               joining=full_at is None, back=None, kind=None, gone=None))
            heard = {}
        else:
            up.add(spot)
            for x in losses:
                if x["spot"] == spot and x["back"] is None:
                    x["back"] = t
                    x["gone"] = t - x["t"] + (x["silent"] or 0)
                    x["kind"] = "restart" if who[spot][1] and who[spot][2] != x["starts"] else "drop"
            if len(up) >= need and full_at is None:
                full_at = t
    if len(up) >= need:
        full_ms += end - last
    for x in losses:
        if x["back"] is None:
            x["kind"] = "restart" if counts.get(x["number"], 0) > x["starts"] else "unexplained"
    counted = [x for x in losses if not x["joining"]]
    drops = [x for x in counted if x["kind"] != "restart"]
    reals = sum(1 for n in devices.values() if n == 0)
    why = []
    if full_at is None:
        verdict, why = "UNANSWERED", [f"only {len(devices)} devices joined, never {need} at once"]
    else:
        if bar_restart:
            why.append("the bar restarted")
        if len(drops) > DROPS_MAX:
            why.append(f"{len(drops)} drops")
        slow = [x for x in drops if x["gone"] is None or x["gone"] > BACK_MS]
        if slow:
            why.append(f"{len(slow)} of the drops not back within {BACK_MS // 1000} s")
        verdict = "FAIL" if why else "PASS"
        if not why:
            if full_ms < minutes * 60_000:
                why.append(f"all {need} were connected for only {full_ms / 60000:.1f} of {minutes} minutes")
            if reals < real:
                why.append(f"{reals} real Splats, not {real}")
            if need < 12:
                why.append(f"{need} devices, not 12")
            verdict = "UNANSWERED" if why else "PASS"
    return dict(verdict=verdict, why=why, devices=len(devices), real=reals, up=len(up), up_spots=sorted(up),
                full_at=full_at, full_ms=full_ms, end=end, losses=losses, drops=len(drops),
                restarts=sum(1 for x in counted if x["kind"] == "restart"),
                joining=sum(1 for x in losses if x["joining"]), bar_restart=bar_restart,
                worst_loop=worst_loop, refused=refused, given_up=given_up, missed=missed,
                errors=errors, state=state,
                who={s: dict(addr=w[0], number=w[1], starts=w[2]) for s, w in who.items()})


def name(x):
    return f"stand-in {x['number']}" if x["number"] else f"real Splat {x['addr'][-4:]}"


def summary(r, need, minutes):
    s = ["# 12 Splat Test: one run", "", f"**{r['verdict']}**" + (": " + "; ".join(r["why"]) if r["why"] else ""),
         "", f"- Devices that joined: {r['devices']}, {r['real']} of them real Splats",
         f"- All {need} connected for {r['full_ms'] / 60000:.1f} of {minutes} minutes",
         f"- Drops: {r['drops']} (limit {DROPS_MAX}). Restarts or lost power: {r['restarts']}. "
         f"Losses while joining: {r['joining']}",
         f"- Press messages that never arrived (stand-ins): {r['missed']}",
         f"- Commands refused and sent again: {r['refused']}, given up: {r['given_up']}",
         f"- Slowest loop: {r['worst_loop']} ms. Errors in the Bluetooth interrupt: {r['errors']}"]
    if r["losses"]:
        s += ["", "| After the last joined | Who | What | Gone for | Silent before it was noticed | "
              "Others silent over 1 s then |", "|---|---|---|---|---|---|"]
        for x in r["losses"]:
            quiet = [name(r["who"][k]) for k, m in x["others"].items() if m > 1000 and k in r["who"]]
            s.append("| {} | {} | {} | {} | {} | {} |".format(
                "joining" if x["joining"] else f"{(x['t'] - r['full_at']) / 1000:.1f} s", name(x), x["kind"],
                "never back" if x["gone"] is None else f"{x['gone'] / 1000:.1f} s",
                "?" if x["silent"] is None else f"{x['silent'] / 1000:.1f} s", ", ".join(quiet) or "none"))
    return "\n".join(s) + "\n"


def strip(line):
    """raw.txt puts the laptop's time before each line."""
    return line.rstrip("\n").partition(" ")[2]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw")
    p.add_argument("--need", type=int, default=12)
    p.add_argument("--real", type=int, default=2)
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--count", nargs="*", default=[])
    a = p.parse_args()
    with open(a.raw, encoding="utf-8") as f:
        out = judge([strip(x) for x in f], a.need, a.real, a.minutes,
                    {int(c.split("=")[0]): int(c.split("=")[1]) for c in a.count})
    print(summary(out, a.need, a.minutes))
    sys.exit(0 if out["verdict"] == "PASS" else 1)
