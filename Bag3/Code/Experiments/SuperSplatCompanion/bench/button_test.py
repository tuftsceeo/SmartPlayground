#!/usr/bin/env python3
"""
button_test.py -- Bag3 experiment: super splat companion bench, real button
============================================================================
What does a Splat say about its button, by itself and when asked? A person
presses, following the Splat's own lights. Only the XIAO C6 is needed.

  python3 button_test.py --c6 PORT          about 1.5 minutes, 45 s of it pressing

White: get ready.  Blue: tap 5 times.  Green: press and hold until it goes dark.
There are two green holds. We ask for the button state every 150 ms, as the
shipped driver does, except during the second hold.
"""
import argparse
import os
import sys
import time

import splat_bench as sb
from benchlib import BenchError, new_run_dir

ASK_S = 0.15                # splat_api.SWITCH_POLL_MS
QUIET_LIMIT_S = 2.0         # the reworked driver ends a held note after this long unheard
REACT_S = 2.5               # time for a person to notice green and press
BLUE, GREEN, WHITE = (0, 5, 255), (0, 255, 0), (255, 255, 255)
# name, light, seconds, ask, instruction
PHASES = [("ready", WHITE, 5, True, "Get ready. Do not touch the Splat."),
          ("hands off", None, 3, True, "Do not touch the Splat."),
          ("taps", BLUE, 8, True, "BLUE: tap the Splat 5 times."),
          ("gap 1", None, 4, True, "Hands off."),
          ("hold, asking", GREEN, 10, True, "GREEN: press and HOLD until the light goes out."),
          ("gap 2", None, 4, True, "Let go. Hands off."),
          ("hold, not asking", GREEN, 10, False, "GREEN again: press and HOLD until the light goes out."),
          ("end", None, 4, True, "Let go. Hands off.")]


def states(replies):
    """[(time, 3 or 5, down)] from raw notifications; several may be joined in one."""
    out = []
    for when, _, h in replies:
        b = bytes.fromhex(h)
        if b and len(b) % 3 == 0 and all(b[i] in (3, 5) for i in range(0, len(b), 3)):
            out += [(when, b[i], bool(b[i + 2] & 0x0F)) for i in range(0, len(b), 3)]
    return out


def run(c6, phases=PHASES, ask_s=ASK_S):
    """Returns ([(name, start, end, asked)], raw notifications)."""
    marks = []
    c6.replies = []
    for name, light, seconds, ask, text in phases:
        print("  " + text, flush=True)
        start, err = c6.write(sb.leds(light) if light else sb.ALL_OFF)
        if err:
            raise BenchError("The Splat refused a light command (%d). Did the link drop?" % err)
        end, asked = start + seconds, 0
        while time.perf_counter() < end:
            if ask:
                asked += not c6.write(sb.READ_SWITCHES)[1]
                time.sleep(ask_s)
            else:
                c6.board.wait(("nothing",), min(0.5, seconds / 4), need=False)     # keeps reading the port
        marks.append((name, start, end, asked))
    return marks, list(c6.replies)


def report(marks, replies, react_s=REACT_S):
    st = states(replies)
    at = {m[0]: m for m in marks}
    lines = ["| Part | Times asked | Answers (05) up / down | Own messages (03) up / down |", "|---|---|---|---|"]
    for name, a, b, asked in marks:
        n = [sum(1 for t, k, d in st if a <= t < b and k == kind and d == down)
             for kind in (5, 3) for down in (False, True)]
        lines.append("| %s | %d | %d / %d | %d / %d |" % ((name, asked) + tuple(n)))
    lines += ["", "## What the log shows", ""]

    a, b = at["taps"][1], at["gap 1"][2]
    for kind, label in ((3, "own messages"), (5, "answers")):
        flips, was = [0, 0], False
        for t, k, d in st:
            if a <= t < b and k == kind and d != was:
                flips[d], was = flips[d] + 1, d
        lines.append("- **5 taps, by %s:** %d presses, %d releases." % (label, flips[1], flips[0]))

    ok = []
    _, a, b, _ = at["hold, asking"]
    held = [(t, d) for t, k, d in st if k == 5 and a + react_s <= t < b]
    down = [t for t, d in held if d]
    if held:
        gap = max(y - x for x, y in zip([a + react_s] + down, down + [b]))
        ok.append(len(down) >= 0.9 * len(held) and gap < QUIET_LIMIT_S)
        lines.append("- **Held, asking:** %d of %d answers said down. Longest time without one: %.2f s "
                     "(a held note ends after %.0f s)." % (len(down), len(held), gap, QUIET_LIMIT_S))
    else:
        ok.append(False)
        lines.append("- **Held, asking:** no answers at all.")
    _, a, b, _ = at["hold, not asking"]
    own = [t for t, k, d in st if k == 3 and d and a <= t < b]
    lines.append("- **Held, not asking:** %d messages saying down came by themselves%s." % (
        len(own), "" if len(own) < 2 else " (partial presses change the value: see the raw log)"))
    for name in ("gap 2", "end"):
        _, a, b, _ = at[name]
        late = [d for t, k, d in st if k == 5 and a + 2 <= t < b]
        ok.append(bool(late) and not any(late))
        lines.append("- **After letting go (%s):** %s." % (name, "no answers" if not late else
                     "%d of %d answers said up" % (late.count(False), len(late))))
    kinds = {}
    for _, _, h in replies:
        kinds[h] = kinds.get(h, 0) + 1
    lines += ["", "**Every message seen:** " + (", ".join(
        "`%s` x%d" % k for k in sorted(kinds.items())) or "none"), "",
        "**Result:** " + ("YES, the answers follow the real button." if all(ok) else
                          "NOT SHOWN. Read the lines above, and check the pressing followed the lights.")]
    return all(ok), lines


def find(c6):
    for _ in range(3):
        found = c6.scan()
        if found:
            break
    else:
        raise BenchError("No Splat found. It may be asleep: switch it off and on. Is every companion off?")
    if len(found) > 1:
        print("%d Splats found. Use the one that turns white, or switch the others off." % len(found))
    for _ in range(2):
        got = c6.connect(found[0]["i"])
        if got == "ok":
            return
    raise BenchError("Could not connect to the Splat: %s" % got)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--c6", required=True, metavar="PORT")
    a = p.parse_args()
    out = new_run_dir("button")
    c6 = None
    try:
        sb.setup(a.c6)
        c6 = sb.C6(a.c6, os.path.join(out, "raw_c6.txt"))
        c6.start()
        find(c6)
        good, lines = report(*run(c6))
        text = "\n".join(["# Splat button test", "", "Bag3 experiment: super splat companion bench.", ""] + lines)
        with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("\n" + text)
        return 0 if good else 1
    except BenchError as e:
        print("STOPPED: %s" % e)
        return 2
    finally:
        if c6:
            sb.close_all(c6)            # disconnects, so a companion can use the Splat again
        print("Saved in %s" % out)


if __name__ == "__main__":
    sys.exit(main())
