#!/usr/bin/env python3
"""
press_test.py -- Bag3 experiment: super splat companion bench, real presses
============================================================================
Does the driver lose presses a person makes? The user presses two Splats in
turn, left, right, left, right, to a count of 50, in four sets. SILENT: no sound
command is ever sent to a Splat. Needs the XIAO C6; a StickS3 can beep the pace.

  python3 press_test.py --c6 PORT                 about 8 minutes
  python3 press_test.py --c6 PORT --stick PORT    the Stick beeps: 4 clicks, then high = press
                                                  left, low = press right, soft click = let go.
                                                  Three long tones after 50 presses mean stop.
  python3 press_test.py --stick PORT --try-beat   only hear 8 beeps

Blue is left, yellow is right; the other Splats stay dark. A set starts with
the first press and ends 10 s after the last one: every Splat goes dark.
The next set starts by itself when blue and yellow come back.
Which driver runs in which set is only in the results: do not tell the user before the end.
Results: runs/<time>_press/summary.md. Exit code: 0 complete, 1 some sets missing, 2 nothing usable.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

import ab_test
import benchlib
import scoring
import splat_bench as sb
from benchlib import BenchError

ORDER = ("old", "new", "new", "old")
MODE = {"old": "pauses", "new": "piano"}
NAME = {"old": "old driver, old Splat Piano", "new": "new driver, new Splat Piano"}
QUIET_S, FIRST_S, MAX_S = 10, 180, 180
DEBOUNCE_MS = 80            # splat_link.DEBOUNCE_MS, in both drivers
LATEST_MS = 2000            # a game press later than this belongs to no raw press
AIM = 50


# ─── Working out what happened ────────────────

def changes(raw, unit):
    """One Splat's button changes, from its 03 messages and its agreed 05 answers (6) together:
    [[time, down, the change was also in an 03 message]]. A single 05 answer is not enough:
    it can be older than the last 03 message."""
    out, down = [], 0
    for t, u, kind, d in sorted(raw, key=lambda r: r[0]):
        if u != unit or kind == 5:
            continue
        if d != down:
            out.append([t, d, kind == 3])
            down = d
        elif kind == 3 and out:
            out[-1][2] = True
    return out


def settle(ch):
    """Presses left after the 80 ms debounce both drivers do: [(time, told by an 03)]"""
    out, state, since, raw, told = [], 0, -DEBOUNCE_MS, 0, True

    def accept(t):
        nonlocal state, since
        if raw != state and t - since >= DEBOUNCE_MS:
            state, since = raw, t
            if raw:
                out.append((t, told))
    for t, d, by03 in ch:
        if t >= since + DEBOUNCE_MS:
            accept(since + DEBOUNCE_MS)
        raw, told = d, by03
        accept(t)
    accept(since + DEBOUNCE_MS)
    return out


def match(raw, game):
    """Pair raw and game press times, one to one and in order: the most pairs, then the
    shortest delays. Returns [(raw index, game index)]."""
    best = [[(0, 0, None)] * (len(game) + 1) for _ in range(len(raw) + 1)]
    for i in range(1, len(raw) + 1):
        for j in range(1, len(game) + 1):
            options = [best[i - 1][j][:2] + ("r",), best[i][j - 1][:2] + ("g",)]
            late = game[j - 1] - raw[i - 1]
            if 0 <= late <= LATEST_MS:
                n, cost, _ = best[i - 1][j - 1]
                options.append((n + 1, cost - late, "m"))
            best[i][j] = max(options, key=lambda o: o[:2])
    pairs, i, j = [], len(raw), len(game)
    while i and j:
        step = best[i][j][2]
        if step == "m":
            pairs.append((i - 1, j - 1))
        i, j = i - (step in "mr"), j - (step in "mg")
    return pairs[::-1]


def analyse(x, raw, game):
    """x: the C6's own numbers; raw: [(ms, unit, 3, 5 or 6, down)]; game: [(ms, unit)]."""
    side = {x["left"]: "left", x["right"]: "right"}
    out = {"raw": 0, "lost": [], "extra": [], "delay_ms": [], "only_05": 0, "one_answer": 0, "bounces": [], "repeats": [],
           "left": 0, "right": 0, "other": 0, "longest_wait_s": 0}
    order = []
    for u in range(x["splats"]):
        name = side.get(u, "other")
        ch = changes(raw, u)
        out["bounces"] += [(b[0], name, b[0] - a[0]) for a, b in zip(ch, ch[1:]) if b[0] - a[0] < DEBOUNCE_MS]
        presses = settle(ch)
        spans = [(a[0], b[0]) for a, b in zip(ch, ch[1:] + [[1 << 40]]) if a[1]]
        out["one_answer"] += sum(1 for t, w, kind, d in raw if w == u and kind == 5 and d
                                 and not any(a - 300 <= t <= b + 300 for a, b in spans))
        seen = [t for t, g in game if g == u]
        pairs = match([t for t, _ in presses], seen)
        hit, used = {i for i, _ in pairs}, {j for _, j in pairs}
        out["raw"] += len(presses)
        out[name] += len(presses)
        out["only_05"] += sum(not told for _, told in presses)
        out["lost"] += [(t, name, told) for i, (t, told) in enumerate(presses) if i not in hit]
        out["extra"] += [(t, name) for j, t in enumerate(seen) if j not in used]
        out["delay_ms"] += [seen[j] - presses[i][0] for i, j in pairs]
        order += [(t, name) for t, _ in presses]
    order = sorted(p for p in order if p[1] != "other")
    for (a, s), (b, s2) in zip(order, order[1:]):
        if s == s2:
            out["repeats"].append((b, s, b - a))
        out["longest_wait_s"] = max(out["longest_wait_s"], (b - a) / 1000)
    out["first"] = order[0][1] if order else None
    out["last"] = order[-1][1] if order else None
    return out


def void(x):
    if x["drops"]:
        return "a Splat link dropped"
    if x["log_lost"]:
        return "the log was full"
    if x["end"] == "nobody pressed":
        return "nobody pressed"
    return None


# ─── The report ───────────────────────────────

def report(sets, commits, missing, pace=None):
    """sets: [(set number, version, C6 numbers, analysis)]"""
    out = ["# Splat driver test: real presses", "", "Bag3 experiment: super splat companion bench. A person pressed two "
           "Splats in turn, aiming for %d presses a set. No sound commands sent." % AIM, "",
           "- **Splats connected:** %s" % ", ".join(str(x["splats"]) for _, _, x, _ in sets)]
    out += ["- **Pace:** " + (pace or "the person's own")]
    out += ["- **%s driver:** `%s`" % (k.capitalize(), v) for k, v in commits.items()]
    if missing:
        out += ["", "## INCOMPLETE", ""] + ["- " + m for m in missing]
    out += ["", "## Presses the driver lost", "",
            "Raw presses are the Splats' own messages, noted before the driver sees them. "
            "This does not depend on anybody's count.", "",
            "| Version | Raw presses | Lost | Extra | Raw to game, median / slowest (ms) | Slowest loop (ms) |",
            "|---|---|---|---|---|---|"]
    for v in ("old", "new"):
        rows = [(x, a) for _, w, x, a in sets if w == v]
        if rows:
            raw, lost = sum(a["raw"] for _, a in rows), sum(len(a["lost"]) for _, a in rows)
            d = [t for _, a in rows for t in a["delay_ms"]]
            out.append("| %s | %d | %s | %d | %s | %d |" % (
                NAME[v], raw, ab_test.rate(lost, raw), sum(len(a["extra"]) for _, a in rows),
                "%.0f / %.0f" % (np.median(d), max(d)) if d else "-", max(x["longest_loop_ms"] for x, _ in rows)))
    out += ["", "## Each set", "",
            "| Set | Version | Raw left / right / other | Lost | Extra | Only in a 05 answer (lost) | First, last side "
            "| Longest wait (s) | Ended by |", "|---|---|---|---|---|---|---|---|---|"]
    for k, v, x, a in sets:
        out.append("| %d | %s | %d / %d / %d | %d | %d | %d (%d) | %s, %s | %.1f | %s |" % (
            k, NAME[v], a["left"], a["right"], a["other"], len(a["lost"]), len(a["extra"]), a["only_05"],
            sum(not told for _, _, told in a["lost"]), a["first"], a["last"], a["longest_wait_s"], x["end"]))
    out += ["", "**Single answers saying down, with no other sign of a press:** %d. Not counted as presses."
            % sum(a["one_answer"] for _, _, _, a in sets)]
    out += ["", "## Two presses in a row on one side", "",
            "Each is a possible miss before the driver (Splat or radio), or a foot bouncing.", ""]
    out += ["- Set %d, %.1f s: %s again after %d ms" % (k, t / 1000, s, gap)
            for k, _, _, a in sets for t, s, gap in a["repeats"]] or ["None."]
    out += ["", "## Raw changes less than %d ms apart" % DEBOUNCE_MS, "",
            "The drivers merge these on purpose. They are not counted as lost.", ""]
    out += ["- Set %d: %d (%s)" % (k, len(a["bounces"]), ", ".join("%s %d ms" % (s, g) for _, s, g in a["bounces"]))
            for k, _, _, a in sets if a["bounces"]] or ["None."]
    out += ["", "## Not covered", "", "Sounds, held notes, a whole companion program, and more than 4 Splats."]
    return "\n".join(out) + "\n"


# ─── The run ──────────────────────────────────

class Beat:
    """The Stick's beeps, from memory: nothing is copied to it."""

    def __init__(self, port, beat_ms, volume):
        self.port, self.beat_ms, self.volume, self.p = port, beat_ms, volume, None

    def start(self, presses=AIM):
        with open(os.path.join(sb.HERE, "stick_beat.py"), encoding="utf-8") as f:
            code = "BEAT_MS, PRESSES, VOLUME = %d, %d, %d\n%s" % (self.beat_ms, presses, self.volume, f.read())
        self.p = subprocess.Popen([sys.executable, "-m", "mpremote", "connect", self.port, "resume", "exec", code],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def finish(self, wait_s=5):
        """None when the beeps played to the end, else what went wrong."""
        p, self.p = self.p, None
        if not p:
            return None
        try:
            text = p.communicate(timeout=wait_s)[0]
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            return "the Stick's beeps did not end"
        return None if "BEAT DONE" in text else "the Stick did not beep: " + text.strip()[-200:]


def one_set(c6, which, splats, beat=None):
    """Returns (C6 numbers, raw, game)."""
    n = c6.load(which, splats)
    if n != splats:             # with another set of Splats, left and right could change places
        raise BenchError("%d of %d Splats connected. Are they on, awake, and every companion off?" % (n, splats))
    print("  %d Splats connected. Blue and yellow are lit: press." % n, flush=True)
    c6.board.send("real %s %d %d %d" % (MODE[which], QUIET_S, FIRST_S, MAX_S))
    if beat:
        beat.start()
    raw, game = [], []
    while True:
        line = c6.board.wait(("X ", "B ", "G ", "E real"), FIRST_S + MAX_S + 30)
        if line.startswith("E "):
            raise BenchError("The C6 reported: " + line[2:])
        if line.startswith("X "):
            return json.loads(line[2:]), raw, game
        (raw if line[0] == "B" else game).append(tuple(int(v) for v in line.split()[1:]))


def run(start, splats, on_result=lambda *a: None, order=ORDER, beat=None):
    """A set that fails or is void is done once more. Prints no driver names."""
    sets, missing, everything = [], [], []
    for k, which in enumerate(order, 1):
        for attempt in (1, 2):
            print("\nSet %d of %d%s" % (k, len(order), "" if attempt == 1 else ", again"), flush=True)
            c6 = None
            try:
                c6 = start(which)
                x, raw, game = one_set(c6, which, splats, beat)
                silent = beat and beat.finish()
                everything.append({"set": k, "version": which, "c6": x, "raw": raw, "game": game})
                if silent or void(x):
                    raise BenchError(silent or void(x))
                sets.append((k, which, x, analyse(x, raw, game)))
                print("  Set %d is done." % k, flush=True)
                on_result(sets, missing, everything)
                break
            except BenchError as e:
                print("  PROBLEM: %s" % e, flush=True)
                if attempt == 2:
                    missing.append("set %d, %s: %s" % (k, NAME[which], e))
            finally:
                if beat:
                    beat.finish(0)
                if c6:
                    sb.close_all(c6)
    return sets, missing, everything


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--c6", metavar="PORT")
    p.add_argument("--stick", metavar="PORT", help="a StickS3 that beeps the pace")
    p.add_argument("--beat-ms", type=int, default=1000, help="time from one press to the next")
    p.add_argument("--volume", type=int, default=120, help="of the beeps, 0-255")
    p.add_argument("--try-beat", action="store_true", help="only play 8 beeps")
    p.add_argument("--splats", type=int, default=4, choices=(2, 3, 4), help="how many are switched on")
    p.add_argument("--old", default=ab_test.OLD_REF, metavar="COMMIT")
    p.add_argument("--new", default=ab_test.NEW_REF, metavar="COMMIT")
    a = p.parse_args()
    beat = Beat(a.stick, a.beat_ms, a.volume) if a.stick else None
    if a.try_beat and beat:
        beat.start(8)
        print(beat.finish(30) or "Played 8 beeps.")
        return 0
    if not a.c6:
        p.error("--c6 PORT is needed")
    out = benchlib.new_run_dir("press")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            dirs = {w: os.path.join(tmp, w) for w in ("old", "new")}
            commits = {"old": ab_test.fetch_driver(a.old, dirs["old"]), "new": ab_test.fetch_driver(a.new, dirs["new"])}
            ab_test.setup(a.c6, dirs)

            def start(which):
                c6 = ab_test.C6(a.c6, os.path.join(out, "raw_c6.txt"))
                try:
                    c6.start()
                except BaseException:
                    sb.close_all(c6)
                    raise
                return c6

            def save(sets, missing, everything):
                with open(os.path.join(out, "results.json"), "w") as f:
                    json.dump({"commits": commits, "sets": everything}, f)
                with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
                    f.write(report(sets, commits, missing, beat and
                                   "the Stick beeped %d presses a set, one every %d ms" % (AIM, a.beat_ms)))
            sets, missing, everything = run(start, a.splats, save, beat=beat)
            save(sets, missing, everything)
            if not sets:
                print("STOPPED: nothing was measured. %s" % "; ".join(missing))
                return 2
            print("\nAll sets are done.")
            return 1 if missing else 0
        except BenchError as e:
            print("STOPPED: %s" % e)
            return 2
        finally:
            print("Saved in %s" % out)


if __name__ == "__main__":
    sys.exit(main())
