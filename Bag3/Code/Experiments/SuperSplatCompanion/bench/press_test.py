#!/usr/bin/env python3
"""
press_test.py -- Bag3 experiment: super splat companion bench, real presses
============================================================================
Where does a real press get lost: before the driver (Splat, radio, Bluetooth stack)
or in it? A StickS3 beeps, and the user presses two Splats in turn: one long beep = blue
Splat (left), two short beeps = yellow (right). The Splats play notes. soundOff and
allTasksOff are never sent. Needs the XIAO C6 and the Stick.

  python3 press_test.py --stick PORT --try-beat      only hear 8 beeps
  python3 press_test.py --c6 PORT --stick PORT       reads one set per line from stdin and
                                                     keeps the Splats awake in between:
    <name> <old or new> <presses> <ms between presses> [noclick]
    own <old or new>         no beeps: alternate at your own pace, blue first; ends after 20 s without a press
    hold <old or new>        no beeps: hold one Splat; ends 20 s after the press began
    quit
Results: runs/<time>_press/summary.md and results.json, after every set.
"""
import argparse
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

import ab_test
import benchlib
import scoring
import splat_bench as sb
from benchlib import BenchError

MODE = {"old": "pauses", "new": "piano"}
NAME = {"old": "old driver, old Splat Piano", "new": "new driver, new Splat Piano"}
QUIET_S, FIRST_S, MAX_S, HOLD_S = 8, 300, 900, 20
DEBOUNCE_MS = 80            # splat_link.DEBOUNCE_MS, in both drivers
LATEST_MS = 2000            # a game press later than this belongs to no raw press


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
           "left": 0, "right": 0, "other": 0, "longest_wait_s": 0, "presses": [], "singles": []}
    order = []
    for u in range(x["splats"]):
        name = side.get(u, "other")
        ch = changes(raw, u)
        out["bounces"] += [(b[0], name, b[0] - a[0]) for a, b in zip(ch, ch[1:]) if b[0] - a[0] < DEBOUNCE_MS]
        presses = settle(ch)
        spans = [(a[0], b[0]) for a, b in zip(ch, ch[1:] + [[1 << 40]]) if a[1]]
        singles = [t for t, w, kind, d in raw if w == u and kind == 5 and d
                   and not any(a - 300 <= t <= b + 300 for a, b in spans)]
        out["one_answer"] += len(singles)
        out["singles"] += [(t, name) for t in singles]
        seen = [t for t, g in game if g == u]
        pairs = match([t for t, _ in presses], seen)
        hit, used = {i for i, _ in pairs}, {j for _, j in pairs}
        out["raw"] += len(presses)
        out[name] += len(presses)
        out["only_05"] += sum(not told for _, told in presses)
        out["lost"] += [(t, name, told) for i, (t, told) in enumerate(presses) if i not in hit]
        out["extra"] += [(t, name) for j, t in enumerate(seen) if j not in used]
        out["delay_ms"] += [seen[j] - presses[i][0] for i, j in pairs]
        late = {i: seen[j] - presses[i][0] for i, j in pairs}
        out["presses"] += [(t, name, told, late.get(i)) for i, (t, told) in enumerate(presses)]
        order += [(t, name) for t, _ in presses]
    order = sorted(p for p in order if p[1] != "other")
    for (a, s), (b, s2) in zip(order, order[1:]):
        if s == s2:
            out["repeats"].append((b, s, b - a))
        out["longest_wait_s"] = max(out["longest_wait_s"], (b - a) / 1000)
    out["first"] = order[0][1] if order else None
    out["last"] = order[-1][1] if order else None
    return out


def judge(beats, a, beat_ms):
    """Each beat's first failing stage. beats: laptop-independent ms on the C6's clock, left first.
    Returns ([(beat number, side, ms, stage, raw to game ms or None)], wrong side, extra, usual lateness)."""
    window = 0.9 * beat_ms      # the same side is due again after 2 beats, so windows never overlap
    side = ["left", "right"]
    free = sorted(a["presses"])

    def nearest(t, name, reach):
        near = [p for p in free if (p[1] == name) and abs(p[0] - t) <= reach]
        return min(near, key=lambda p: abs(p[0] - t)) if near else None
    late = [p[0] - t for i, t in enumerate(beats) for p in [nearest(t, side[i % 2], window)] if p]
    usual = float(np.median(late)) if late else 0.0
    rows, wrong = [], []
    for i, t in enumerate(beats):
        p = nearest(t + usual, side[i % 2], window)
        if p:
            free.remove(p)
            stage = "driver" if p[3] is None else "all seen" if p[2] else "only a 05 answer"
            rows.append((i + 1, side[i % 2], t, stage, p[3]))
        elif any(n == side[i % 2] and abs(s - t - usual) <= window for s, n in a["singles"]):
            rows.append((i + 1, side[i % 2], t, "only one 05 answer", None))
        else:
            rows.append((i + 1, side[i % 2], t, "no raw message", None))
    for k, (n, s, t, stage, _) in enumerate(rows):
        if stage == "no raw message":
            p = nearest(t + usual, side[side.index(s) - 1], beat_ms / 2)
            if p:
                free.remove(p)
                wrong.append((n, p[1], p[0]))
                rows[k] = (n, s, t, "wrong side pressed", None)
    return rows, wrong, free, usual


def void(x):
    if x["drops"]:
        return "a Splat link dropped"
    if x["log_lost"]:
        return "the log was full"
    if x["end"] == "nobody pressed":
        return "nobody pressed"
    return None


# ─── The report ───────────────────────────────

STAGES = ("all seen", "no raw message", "only one 05 answer", "only a 05 answer", "driver", "wrong side pressed")


def two_lines(s):
    x, a = s["c6"], s["found"]
    if not s["rows"]:
        return ("%d presses in the Splats' own messages (left %d, right %d). Lost by the driver: %d. Only in answers: %d.\n"
                "Same side twice in a row: %d. Extra presses: %d. Dropped links: %d. Commands refused: %d. Log overflow: %d."
                % (a["raw"], a["left"], a["right"], len(a["lost"]), a["only_05"] + a["one_answer"], len(a["repeats"]),
                   len(a["extra"]), x["drops"], x["refused"], x["log_lost"]))
    n = {k: sum(r[3] == k for r in s["rows"]) for k in STAGES}
    return ("%d of %d beats seen by the game. No raw message: %d. Only in answers: %d. Lost by the driver: %d.\n"
            "Wrong side: %d. Extra presses: %d. Dropped links: %d. Commands refused: %d. Log overflow: %d." % (
                n["all seen"] + sum(r[3] == "only a 05 answer" for r in s["rows"]), len(s["rows"]), n["no raw message"],
                n["only one 05 answer"] + n["only a 05 answer"], n["driver"], len(s["wrong"]), len(s["extra"]),
                x["drops"], x["refused"], x["log_lost"]))


def report(sets, commits, problems):
    out = ["# Splat driver test: real presses", "", "Bag3 experiment: super splat companion bench. A person pressed two "
           "Splats in turn, to beeps. The Splats played notes.", ""]
    out += ["- **%s driver:** `%s`" % (k.capitalize(), v) for k, v in commits.items()]
    if problems:
        out += ["", "## PROBLEMS", ""] + ["- " + m for m in problems]
    for s in sets:
        x, a = s["c6"], s["found"]
        out += ["", "## Set: %s" % s["name"], "", "- **Version:** %s" % NAME[s["version"]],
                "- **Splats connected:** %d" % x["splats"],
                "- **Pace:** %s" % ("%d beeps, one every %d ms" % (s["presses"], s["beat_ms"]) if s["presses"] else "no beeps")]
        out += ["- " + line for line in two_lines(s).split("\n")]
        out += ["- **Raw presses:** left %d, right %d, other %d" % (a["left"], a["right"], a["other"])]
        d = a["delay_ms"]
        if d:
            out += ["- **Raw to game:** median %.0f ms, slowest %.0f ms. Slowest loop %d ms."
                    % (np.median(d), max(d), x["longest_loop_ms"])]
        if s["rows"]:
            first = s["rows"][0][2]
            seen = sum(r[3] != "no raw message" and r[3] != "wrong side pressed" for r in s["rows"])
            out += ["- **Before the driver:** no raw message for %s" % ab_test.rate(len(s["rows"]) - seen, len(s["rows"])),
                    "- **The presses came** %.0f ms after the beeps (median)" % s["usual_late_ms"], "",
                    "| Beat | Side | Seconds after the first high beep | First failing stage |", "|---|---|---|---|"]
            bad = [r for r in s["rows"] if r[3] != "all seen"]
            out += ["| %d | %s | %.1f | %s |" % (n, side, (t - first) / 1000, stage) for n, side, t, stage, _ in bad] or [
                "| - | - | - | none failed |"]
            for title, items in (("Extra presses", [(p[0], p[1]) for p in s["extra"]]),
                                 ("Wrong side", [(p[2], p[1]) for p in s["wrong"]])):
                if items:
                    out += ["", "%s: %s" % (title, ", ".join("%s at %.1f s" % (n, (t - first) / 1000) for t, n in items))]
        else:
            holds = [(b[0] - c[0], u) for u in range(x["splats"]) for ch in [changes(s["raw"], u)]
                     for c, b in zip(ch, ch[1:]) if c[1]]
            t0 = min((p[0] for p in a["presses"]), default=0)
            out += ["- **First side:** %s. **Last side:** %s. **Longest wait between presses:** %.1f s"
                    % (a["first"], a["last"], a["longest_wait_s"])]
            out += ["- **%s twice in a row** at %.1f s, %.1f s after the one before: a missed press on the other side, "
                    "or a double press" % (side.capitalize(), (t - t0) / 1000, gap / 1000) for t, side, gap in a["repeats"]]
            out += ["- **Lost by the driver:** %s at %.1f s" % (side, (t - t0) / 1000) for t, side, _ in a["lost"]]
            out += ["- **Extra press in the game:** %s at %.1f s" % (side, (t - t0) / 1000) for t, side in a["extra"]]
            out += ["- **Pressed for:** %s" % (", ".join("%.1f s" % (h / 1000) for h, _ in holds) or "no release seen")]
        if a["bounces"]:
            out += ["", "Raw changes under %d ms apart, merged by the driver on purpose: %d" % (DEBOUNCE_MS, len(a["bounces"]))]
    return "\n".join(out) + "\n"


# ─── The run ──────────────────────────────────

class Beat:
    """The Stick's beeps, from memory: nothing is copied to it."""

    def __init__(self, port, volume):
        self.port, self.volume = port, volume
        self.p, self.times, self.text, self.reader = None, [], "", None

    def start(self, presses, beat_ms, click=True):
        with open(os.path.join(sb.HERE, "stick_beat.py"), encoding="utf-8") as f:
            code = "BEAT_MS, PRESSES, VOLUME, CLICK = %d, %d, %d, %d\n%s" % (beat_ms, presses, self.volume, click, f.read())
        self.times, self.text = [], ""
        self.p = subprocess.Popen([sys.executable, "-m", "mpremote", "connect", self.port, "resume", "exec", code],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.reader = threading.Thread(target=self._read, args=(self.p,), daemon=True)
        self.reader.start()

    def _read(self, p):
        for line in p.stdout:
            if line.startswith("BEAT ") and "DONE" not in line:
                self.times.append(time.perf_counter())
            else:
                self.text += line

    def finish(self, presses, wait_s=8):
        """None when every beep played, else what went wrong."""
        try:
            self.p.wait(wait_s)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.reader.join(2)
        if "BEAT DONE" in self.text and len(self.times) == presses:
            return None
        return "the Stick did not play all its beeps: " + self.text.strip()[-200:]


def one_set(c6, name, which, presses, beat_ms, click, beat, volume):
    """One set with the Splats already connected."""
    c6.board.sync()
    # With beeps a set lasts until they are over, however long a press is held.
    last = (presses + 4) * beat_ms // 1000 + QUIET_S
    quiet, first, longest = (last, last, last) if presses else (HOLD_S, FIRST_S, MAX_S)
    c6.board.send("real %s %d %d %d %d" % (MODE[which], quiet, first, longest, volume))
    if presses:
        beat.start(presses, beat_ms, click)
    raw, game = [], []
    while True:
        line = c6.board.wait(("X ", "B ", "G ", "E real"), first + longest + 30)
        if line.startswith("E "):
            raise BenchError("The C6 reported: " + line[2:])
        if line.startswith("X "):
            break
        (raw if line[0] == "B" else game).append(tuple(int(v) for v in line.split()[1:]))
    x = json.loads(line[2:])
    problem = beat.finish(presses) if presses else None
    t0 = c6.board.clock.host(x["t0_us"], c6.board.last_t)
    beats = [(t - t0) * 1000 for t in beat.times] if presses else []
    a = analyse(x, raw, game)
    rows, wrong, extra, usual = judge(beats, a, beat_ms) if beats else ([], [], [], 0)
    return {"name": name, "version": which, "presses": presses, "beat_ms": beat_ms, "c6": x, "raw": raw, "game": game,
            "beats": beats, "found": a, "rows": rows, "wrong": wrong, "extra": extra, "usual_late_ms": usual}, \
        problem or void(x)


def session(start, splats, lines, beat, volume, save):
    """lines: a queue of commands, None at the end. Keeps the Splats awake while it waits."""
    c6, loaded, sets, problems = None, None, [], []

    def ready(which):
        nonlocal c6, loaded
        if loaded == which:
            return
        if c6:
            sb.close_all(c6)
        c6, loaded = None, None
        c6 = start(which)
        n = c6.load(which, splats)
        if n != splats:         # with another set of Splats, left and right could change places
            raise BenchError("%d of %d Splats connected. Are they on, awake, and every companion off?" % (n, splats))
        c6._ask("sides", "O sides", 10)
        loaded = which
        print("READY: %d Splats connected. Blue is left, yellow is right." % n, flush=True)
    try:
        todo = "ready new"
        while todo != "quit":
            w = todo.split()
            try:
                if w[0] == "ready":
                    ready(w[1])
                elif w:
                    ready(w[1])
                    presses, beat_ms = (0, 0) if w[0] in ("hold", "own") else (int(w[2]), int(w[3]))
                    print("SET %s starts." % w[0], flush=True)
                    s, problem = one_set(c6, w[0], w[1], presses, beat_ms, "noclick" not in w, beat, volume)
                    sets.append(s)
                    print("SET %s ended.\n%s" % (w[0], two_lines(s)), flush=True)
                    if s["c6"]["drops"]:
                        raise BenchError(problem)
                    if problem:             # the links are fine: keep the Splats awake
                        problems.append("%s: %s" % (todo, problem))
                        print("PROBLEM: %s" % problem, flush=True)
            except (BenchError, IndexError, ValueError, KeyError) as e:
                problems.append("%s: %s" % (todo, e))
                print("PROBLEM: %s" % e, flush=True)
                if not isinstance(e, (IndexError, ValueError)) and c6:
                    sb.close_all(c6)
                    c6, loaded = None, None
            save(sets, problems)
            while True:
                try:
                    todo = lines.get(timeout=20)
                    todo = "quit" if todo is None else todo.strip()
                    if todo:
                        break
                except queue.Empty:
                    if c6:
                        try:
                            c6.board.ask("hello", "I ", 5)      # or the C6 lets the Splats go after 2 minutes
                        except BenchError as e:
                            print("PROBLEM: %s" % e, flush=True)
                            loaded = None
    finally:
        if c6:
            sb.close_all(c6)
    return sets, problems


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--c6", metavar="PORT")
    p.add_argument("--stick", metavar="PORT", required=True)
    p.add_argument("--splats", type=int, default=4, choices=(2, 3, 4), help="how many are switched on")
    p.add_argument("--beep-volume", type=int, default=120, help="0-255")
    p.add_argument("--note-volume", type=int, default=120, help="of the Splats, 0-255")
    p.add_argument("--try-beat", action="store_true", help="only play 8 beeps")
    p.add_argument("--old", default=ab_test.OLD_REF, metavar="COMMIT")
    p.add_argument("--new", default=ab_test.NEW_REF, metavar="COMMIT")
    a = p.parse_args()
    beat = Beat(a.stick, a.beep_volume)
    if a.try_beat:
        beat.start(8, 1000)
        print(beat.finish(8, 40) or "Played 8 beeps.")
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

            def save(sets, problems):
                with open(os.path.join(out, "results.json"), "w") as f:
                    json.dump({"commits": commits, "problems": problems, "sets": sets}, f)
                with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
                    f.write(report(sets, commits, problems))
            lines = queue.Queue()

            def listen():
                for line in sys.stdin:
                    lines.put(line)
                lines.put(None)
            threading.Thread(target=listen, daemon=True).start()
            sets, problems = session(start, a.splats, lines, beat, a.note_volume, save)
            return 2 if not sets else 1 if problems else 0
        except BenchError as e:
            print("STOPPED: %s" % e)
            return 2
        finally:
            print("Saved in %s" % out, flush=True)


if __name__ == "__main__":
    sys.exit(main())
