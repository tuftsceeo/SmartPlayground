"""barbench.py -- the bar game of two_boards.py: blue, and green while pressed. No sound."""

BAR_SPLATS = 12         # bar_bench.py puts the number of Splats here


def play(bar):
    bar.color(bar.splats(), "turnblue")
    while True:
        for kind, who, data in bar.tick():
            if kind in ("press", "release", "joined"):
                bar.color(who, "turngreen" if kind == "press" else "turnblue")
