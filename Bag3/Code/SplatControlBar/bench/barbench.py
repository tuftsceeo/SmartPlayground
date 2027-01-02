"""barbench.py -- the bar game of two_boards.py: blue, and green while pressed. No sound."""


def play(bar):
    bar.color(bar.spots(), "turnblue")
    while True:
        for kind, who, data in bar.tick():
            if kind in ("press", "release", "joined"):
                bar.color(who, "turngreen" if kind == "press" else "turnblue")
