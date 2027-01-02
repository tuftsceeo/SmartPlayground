"""
template_bar.py -- copy this to games/<slug>_bar.py
===================================================
DRAFT. NOT VERIFIED ON HARDWARE. What `bar` can do: ../GAMES.md.
The game gets exactly BAR_SPLATS Splats, numbered from 0, or it does not start.
tick() never returns once the game has to stop, so a game needs no stop code.
"""

BAR_SPLATS = 6          # 1 to 12; a plain number on a line of its own

REST = "turnblue"       # a Splat in a game is never dark


def play(bar):
    bar.color(bar.splats(), REST)
    while True:
        for kind, who, data in bar.tick():
            if kind == "press":            # who = the Splat's number
                bar.color(who, "turngreen")
                bar.note(who, "note_c")
            elif kind == "release":
                bar.color(who, REST)
            elif kind == "joined":         # a lost Splat is back, or another has its number
                bar.color(who, REST)
            elif kind == "left":           # a Splat dropped out, or was taken away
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
