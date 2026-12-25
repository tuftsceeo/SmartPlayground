"""
What the two sliders and the knob have picked, and the rule that makes.

No hardware here. Both panels hold a Rules and tell each other their own half
(rb_pick), so either can draw the whole rule.
"""

INPUTS = ("light", "tilt", "pitch", "roll", "button", "shake", "open")
OUTPUTS = ("number", "shape", "color", "bright", "note", "volume", "open")

# The values the knob stops at, for each output.
STOPS = {
    "number": (0, 1, 5, 10, 15, 20, 25),
    "shape": (0, 1, 2, 3, 4),            # dot plus diamond star heart
    "color": (0, 1, 2, 3, 4, 5),         # red orange yellow green blue purple
    "bright": (0, 1, 3, 5, 8, 10),
    "note": (0, 1, 2, 3, 4, 5, 6, 7, 8),  # 0 is no sound
    "volume": (0, 2, 4, 6, 8, 10),
}
# The ends before anyone changes them, so every pair of picks does something.
START = {
    "go": {"number": (1, 25), "shape": (0, 4), "color": (4, 0), "bright": (1, 10),
           "note": (1, 8), "volume": (2, 10)},
    "if": {"number": (0, 25), "shape": (0, 4), "color": (4, 0), "bright": (1, 10),
           "note": (0, 5), "volume": (0, 10)},
}
PEER_LOST_MS = 5000


def kind_of(i):
    """A button is on or off; every other input has an in-between."""
    return "if" if i == "button" else "go"


class Rules:
    def __init__(self, ends="show"):
        self.i = "open"
        self.o = "open"
        self.ends = ends          # "show" or "knob"
        self.side = 0             # the end the knob changes
        self.set = {}             # (output, kind) -> [first, second]

    def pick(self, name, which):
        """A slider reached a place. True when that changed the pick."""
        if which == "in" and name in INPUTS and name != self.i:
            self.i = name
            return True
        if which == "out" and name in OUTPUTS and name != self.o:
            self.o = name
            self.side = 0
            return True
        return False

    def values(self):
        """[first end, second end] of the output now picked."""
        k = kind_of(self.i)
        if self.ends == "show":
            return list(START[k][self.o])
        return self.set.get((self.o, k)) or list(START[k][self.o])

    def turn(self, steps):
        if self.ends != "knob" or self.o == "open" or not steps:
            return False
        ab = self.values()
        stops = STOPS[self.o]
        at = stops.index(ab[self.side]) + steps
        ab[self.side] = stops[min(len(stops) - 1, max(0, at))]
        self.set[(self.o, kind_of(self.i))] = ab
        return True

    def push(self):
        """The knob moves to the other end."""
        if self.ends != "knob" or self.o == "open":
            return False
        self.side = 1 - self.side
        return True

    def rule(self):
        """The rule a wand gets, or None while a slider is on its open place."""
        if self.i == "open" or self.o == "open":
            return None
        a, b = self.values()
        r = {"i": self.i, "o": self.o, "k": kind_of(self.i), "a": a, "b": b}
        if self.ends == "show" and self.i != "button":
            r["t"] = 1
        return r

    def view(self, panel, linked=True):
        """All that a panel's picture depends on, as a tuple."""
        k = kind_of(self.i)
        if panel == "in":
            return ("in", self.i, k, linked)
        if self.o == "open":
            return ("out", "open", k, 0, 0, None, linked)
        a, b = self.values()
        return ("out", self.o, k, a, b, self.side if self.ends == "knob" else None, linked)

    # ── the other panel's half ──

    def half(self, panel):
        if panel == "in":
            return {"p": "in", "v": self.i}
        d = {"p": "out", "v": self.o}
        if self.o != "open":
            d["e"] = self.values()
            d["s"] = self.side
        return d

    def take_half(self, d):
        p, v = d.get("p"), d.get("v")
        self.pick(v, p)
        e = d.get("e")
        if (p == "out" and v in STOPS and v == self.o and isinstance(e, list)
                and len(e) == 2 and all([x in STOPS[v] for x in e])):
            self.set[(v, kind_of(self.i))] = e
            self.side = 1 if d.get("s") else 0
