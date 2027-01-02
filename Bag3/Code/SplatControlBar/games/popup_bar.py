"""
popup_bar.py -- Pop-up: press the yellow Splats before your friends do
======================================================================
DRAFT. NOT VERIFIED ON HARDWARE. No wands, 6 Splats, any number of
children. One Splat in three is yellow. Press it: it quacks and another one
turns yellow. After 20 the whole bar celebrates and it starts again.
"""

import random

BAR_SPLATS = 6          # exactly this many, or the game does not start

REST = "turnblue"
TARGET = "turnyellow"
WIN = "turngreen"
GOAL = 20
SPLATS_PER_TARGET = 3


def play(bar):
    targets = set()
    pops = 0
    last = None                 # not picked again at once: a foot is still on it
    bar.color(bar.splats(), REST)
    while True:
        for kind, who, _ in bar.tick():
            if kind == "joined":
                bar.color(who, REST)
            elif kind == "left":
                targets.discard(who)
            elif kind == "press" and who in targets:
                targets.discard(who)
                bar.color(who, REST)
                bar.sound(who, "duck")
                pops += 1
                last = who

        if pops >= GOAL:
            bar.color(bar.splats(), WIN)
            bar.sound(bar.splats(), "horse")
            bar.wait(2500)
            bar.color(bar.splats(), REST)
            targets.clear()
            pops = 0
            continue            # first take the events that came meanwhile

        here = bar.splats()
        free = [s for s in here if s not in targets and (s != last or len(here) == 1)]
        if free and len(targets) * SPLATS_PER_TARGET < len(here):
            new = random.choice(free)
            targets.add(new)
            bar.color(new, TARGET)
