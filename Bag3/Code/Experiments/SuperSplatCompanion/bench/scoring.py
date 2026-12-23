"""Bag3 experiment: super splat companion bench. Scoring: what was sent against what was seen or heard.

No hardware and no serial here, so test_scoring.py can check it with made-up data.
"""
import math

import numpy as np

OK = "ok"                   # the second command took effect
MISSED = "missed"           # the first is still showing or sounding: the second was skipped
MISSED_BOTH = "missed_both"  # nothing showing or sounding
UNCLEAR = "unclear"         # the reading matches nothing well enough
REFUSED = "refused"         # our own Bluetooth stack refused a write; the Splat never got it
DIRTY = "dirty_start"       # the Splat was not dark or quiet before the pair: left out
OFF_GAP = "off_gap"         # our second write went out late, so the pair tests another gap: left out
OUTCOMES = (OK, MISSED, MISSED_BOTH, UNCLEAR, REFUSED, DIRTY, OFF_GAP)
GAP_SLACK_MS = 3
CONTROL_GAP = 500


class CalibrationError(Exception):
    pass


# ─── Colours ──────────────────────────────────

class ColourScorer:
    """refs: name -> readings [(t, clear, red, green, blue)] with that colour on; dark: with it off."""

    def __init__(self, refs, dark):
        if not dark or not all(refs.values()):
            raise CalibrationError("no colour readings arrived")
        d = np.array([r[2:] for r in dark], float)
        self.dark = np.median(d, axis=0)
        self.noise = float(np.linalg.norm(d - self.dark, axis=1).max())
        self.refs = {n: np.median([r[2:] for r in rows], axis=0) - self.dark
                     for n, rows in refs.items()}
        self.weakest = min(np.linalg.norm(v) for v in self.refs.values())
        if self.weakest < max(20, 5 * self.noise):
            raise CalibrationError("a colour reads too close to dark (%.0f against noise %.0f)"
                                   % (self.weakest, self.noise))
        for name, v in self.refs.items():
            if any(np.linalg.norm(v - o) < 0.5 * np.linalg.norm(v)
                   for n, o in self.refs.items() if n != name):
                raise CalibrationError("%s cannot be told from the other colours" % name)

    def _name(self, v):
        if np.linalg.norm(v) < 0.2 * self.weakest:
            return "off"
        dist = sorted((np.linalg.norm(v - r) / np.linalg.norm(r), n) for n, r in self.refs.items())
        if dist[0][0] > 0.35 or dist[0][0] > 0.5 * dist[1][0]:
            return None
        return dist[0][1]

    def name(self, readings):
        """The colour of these readings: a name, "off", or None when unclear."""
        if not readings:
            return None
        return self._name(np.median([r[2:] for r in readings], axis=0) - self.dark)

    def glimpsed(self, readings, name):
        """True if any single reading shows this colour."""
        return any(self._name(np.array(r[2:], float) - self.dark) == name for r in readings)


# ─── Notes ────────────────────────────────────

BAND_HZ = (120, 4000)
BIN_HZ = 20


def spectrum(samples, rate):
    """Loudness per 20 Hz band, 120-4000 Hz."""
    s = np.asarray(samples, float)
    if len(s) < rate * 0.05:
        return None
    s = (s - s.mean()) * np.hanning(len(s))
    mag = np.abs(np.fft.rfft(s)) / len(s)
    hz = np.fft.rfftfreq(len(s), 1 / rate)
    edges = np.arange(BAND_HZ[0], BAND_HZ[1] + 1, BIN_HZ)
    power, _ = np.histogram(hz, edges, weights=mag ** 2)
    return np.sqrt(power)


class NoteScorer:
    """refs: name -> [samples, ...] of that note alone; quiet: samples with no note."""

    def __init__(self, refs, quiet, rate):
        q = [spectrum(s, rate) for s in quiet]
        specs = {n: [spectrum(s, rate) for s in takes] for n, takes in refs.items()}
        if any(x is None for x in q) or any(x is None for v in specs.values() for x in v):
            raise CalibrationError("no audio arrived")
        self.quiet = max(float(np.linalg.norm(x)) for x in q)
        self.floor = np.mean(q, axis=0)
        self.refs = {n: self._clean(np.mean(v, axis=0)) for n, v in specs.items()}
        for n, v in specs.items():
            loud = min(float(np.linalg.norm(x)) for x in v)
            if loud < 3 * self.quiet:
                raise CalibrationError("%s is not loud enough over the room (%.1f against %.1f)"
                                       % (n, loud, self.quiet))
            for x in v:
                if self.names(x) != {n}:
                    raise CalibrationError("%s does not sound the same each time, or the notes "
                                           "are too alike" % n)

    def _clean(self, spec):
        return np.maximum(spec - self.floor, 0)

    def names(self, spec):
        """The set of notes sounding, or None when unclear. Two notes may overlap."""
        if spec is None:
            return None
        if np.linalg.norm(spec) < 2 * self.quiet:
            return set()
        x = self._clean(spec)
        (na, a), (nb, b) = self.refs.items()
        ua, ub = a / np.linalg.norm(a), b / np.linalg.norm(b)
        c = float(ua @ ub)
        if c > 0.8:
            return None
        pa, pb = float(ua @ x), float(ub @ x)
        wa, wb = (pa - c * pb) / (1 - c * c), (pb - c * pa) / (1 - c * c)
        if wa < 0:
            wa, wb = 0.0, pb
        elif wb < 0:
            wa, wb = pa, 0.0
        if np.linalg.norm(x - wa * ua - wb * ub) > 0.7 * np.linalg.norm(x):
            return None                         # mostly something else: speech, a door
        share = wb / (wa + wb)
        if share > 0.7:
            return {nb}
        if share < 0.3:
            # A faint second note under a loud first one is not a clean "skipped".
            return {na} if share < 0.15 else None
        return {na, nb}

    def heard(self, samples, rate):
        return self.names(spectrum(samples, rate))


# ─── Outcomes ─────────────────────────────────

def outcome(first, second, before, after, refused, late_ms=0):
    """before / after: the set of names seen before the pair and once it settled
    (empty = dark or quiet, None = unclear)."""
    if refused:
        return REFUSED
    if abs(late_ms) > GAP_SLACK_MS:
        return OFF_GAP
    if before is None or before:
        return DIRTY
    if after is None:
        return UNCLEAR
    if second in after:
        return OK
    if first in after:
        return MISSED
    return UNCLEAR if after else MISSED_BOTH


def upper_bound(misses, n, conf=0.95):
    """Highest miss rate still consistent with this count (one-sided, exact)."""
    if not n:
        return 1.0
    if misses >= n:
        return 1.0

    def at_most(p):
        logs = [math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                + k * math.log(p) + (n - k) * math.log1p(-p) for k in range(misses + 1)]
        return sum(math.exp(x) for x in logs)
    lo, hi = 1e-12, 1 - 1e-12
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if at_most(mid) > 1 - conf else (lo, mid)
    return hi


def summarise(trials, planned):
    """trials: dicts with phase (start, main, end), gap_ms, resp, outcome, real_gap_ms.
    planned: {(phase, gap_ms, resp): count}."""
    rows = []
    for resp in sorted({k[2] for k in planned}):
        for gap in sorted({k[1] for k in planned if k[2] == resp and k[0] == "main"}):
            t = [x for x in trials if (x["phase"], x["gap_ms"], x["resp"]) == ("main", gap, resp)]
            c = {o: sum(x["outcome"] == o for x in t) for o in OUTCOMES}
            left_out = c[DIRTY] + c[OFF_GAP]
            scored = len(t) - left_out - c[REFUSED] - c[UNCLEAR]
            miss = c[MISSED] + c[MISSED_BOTH]
            gaps = [x["real_gap_ms"] for x in t]
            rows.append(dict(
                c, left_out=left_out, resp=resp, gap_ms=gap, planned=planned[("main", gap, resp)], trials=len(t),
                scored=scored, misses=miss, rate=miss / scored if scored else None,
                upper=upper_bound(miss, scored),
                real_gap=(min(gaps), float(np.median(gaps)), max(gaps)) if gaps else None,
                clean=scored > 0 and scored == len(t) - left_out and not miss
                and left_out <= 0.1 * len(t) and len(t) == planned[("main", gap, resp)]))
    void = []
    for (phase, gap, resp), n in sorted(planned.items(), key=str):
        if phase == "main":
            continue
        t = [x for x in trials if (x["phase"], x["resp"]) == (phase, resp)]
        good = sum(x["outcome"] == OK for x in t)
        if good != n:
            void.append("%s control, %s response: %d of %d seen" % (
                phase, "with" if resp else "without", good, n))
    best = {}
    for resp in {r["resp"] for r in rows}:
        mine = [r for r in rows if r["resp"] == resp]       # shortest gap first
        clean = [r["gap_ms"] for r in mine if r["clean"]]
        steady = None
        for r in reversed(mine):                            # clean from here up
            if not r["clean"]:
                break
            steady = r["gap_ms"]
        best[resp] = {"shortest_clean": clean[0] if clean else None, "clean_from": steady}
    return {"rows": rows, "void": void, "best": best}


def report(kind, s, notes=()):
    """Markdown summary."""
    out = ["# Splat %s pairs" % kind, "", "Bag3 experiment: super splat companion bench.", ""]
    if s["void"]:
        out += ["## VOID: do not use these results", "", "The 500 ms controls were not 100 %:", ""]
        out += ["- " + v for v in s["void"]] + [""]
    else:
        out += ["**Controls:** 100 % at the start and the end. The run counts.", ""]
        for resp, b in sorted(s["best"].items()):
            how = "with" if resp else "without"
            if b["shortest_clean"] is None:
                out.append("- **Writes %s response:** no gap was free of misses." % how)
            else:
                out.append("- **Writes %s response:** shortest gap with no misses: **%d ms**."
                           % (how, b["shortest_clean"]))
                if b["clean_from"] != b["shortest_clean"]:
                    out.append("  - Caution: a longer gap did miss. " + (
                        "Every gap from %d ms up was clean." % b["clean_from"]
                        if b["clean_from"] else "The longest gap was not clean."))
        few = min(r["planned"] for r in s["rows"])
        if few < 100:
            out.append("- **Smoke run:** only %d pairs per setting. Too few to choose a spacing from." % few)
        out.append("")
    out += ["| Response | Gap (ms) | Real gap, min / median / max | Pairs scored | Second skipped | "
            "Neither | Miss rate | True rate is under (95 %) | Unclear | Refused by our stack | Left out |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in s["rows"]:
        out.append("| %s | %d | %s | %d of %d | %d | %d | %s | %s | %d | %d | %d |" % (
            "yes" if r["resp"] else "no", r["gap_ms"],
            "%.1f / %.1f / %.1f" % r["real_gap"] if r["real_gap"] else "-", r["scored"], r["planned"],
            r[MISSED], r[MISSED_BOTH], "-" if r["rate"] is None else "%.1f %%" % (100 * r["rate"]),
            "%.1f %%" % (100 * r["upper"]) if r["scored"] else "-",
            r[UNCLEAR], r[REFUSED], r["left_out"]))
    out += ["", "- **Left out:** the Splat was not dark or quiet before the pair, or our second write was "
            "more than %d ms off its gap." % GAP_SLACK_MS]
    return "\n".join(out + ["- " + n for n in notes]) + "\n"
