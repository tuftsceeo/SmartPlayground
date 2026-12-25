"""Puts the wand's game on the board, with this board's id written in."""

import os


def install_game(src, games_dir, board_id):
    """<games_dir>/ruleboard.py from src. Runs at every boot, before the code
    sender is made: the sender remembers a file's checksum by its size."""
    try:
        os.mkdir(games_dir)
    except OSError:
        pass
    path = games_dir + "/ruleboard.py"
    with open(src) as f, open(path + ".new", "w") as out:
        for line in f:
            out.write('HOST = "%s"\n' % board_id if line.startswith('HOST = ""') else line)
    try:
        os.remove(path)
    except OSError:
        pass
    os.rename(path + ".new", path)
