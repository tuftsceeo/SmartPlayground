"""Puts the wand's game on the board, with this board's settings written in."""

import os


def install_game(src, games_dir, settings):
    """<games_dir>/ruleboard.py from src, each `NAME = ...` line in settings
    replaced. Runs at every boot, before the code
    sender is made: the sender remembers a file's checksum by its size."""
    try:
        os.mkdir(games_dir)
    except OSError:
        pass
    path = games_dir + "/ruleboard.py"
    with open(src) as f, open(path + ".new", "w") as out:
        for line in f:
            name = line.split(" = ")[0]
            out.write("%s = %r\n" % (name, settings[name]) if name in settings else line)
    try:
        os.remove(path)
    except OSError:
        pass
    os.rename(path + ".new", path)
