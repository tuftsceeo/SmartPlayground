"""Placeholder screens: names in plain text."""

W, H = 792, 272


def draw(fb, view):
    fb.fill(0)
    fb.text("%s %s %s %s" % view[1:5], 8, 8, 1)
