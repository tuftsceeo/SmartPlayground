"""
template_bar.py -- copy this to games/<slug>_bar.py
===================================================
DRAFT. NOT VERIFIED ON HARDWARE. What `bar` can do: ../GAMES.md.
One game runs the whole bar. A Splat is a spot number, 0-11. tick() never
returns once the game has to stop, so a game needs no stop code.
"""

REST = "turnblue"       # a Splat in a game is never dark


def play(bar):
    bar.color(bar.spots(), REST)
    while True:
        for kind, who, data in bar.tick():
            if kind == "press":            # who = spot
                bar.color(who, "turngreen")
                bar.note(who, "note_c")
            elif kind == "release":
                bar.color(who, REST)
            elif kind == "joined":         # a Splat connected, new or back
                bar.color(who, REST)
            elif kind == "left":           # a Splat dropped out: forget it
                pass
            # Games with wands only; delete these three otherwise.
            elif kind == "wand_joined":    # who = wand; also after it restarts
                bar.deal(who, ("red", "blue"))     # evens the teams, keeps old roles
            elif kind == "wand_left":
                pass
            elif kind == "wand":           # data = the dict the wand sent
                pass
        # Rules that don't wait for an event go here. bar.share({...}) sends
        # wands the state of the game and repeats it for the ones that missed it.
