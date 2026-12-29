"""
What the two sliders and the four buttons have picked, and the rule that makes.

No hardware here. Both screens hold a Rules and tell each other their own half
(rb_pick), so the one that answers wands has the whole rule.
"""

import config

# Slider order, from the left. "splat" is not built: it makes no rule.
STOPS = {
    "in": ("pitch", "yaw", "roll", "light", "side", "button", "splat"),
    "out": ("volume", "tone", "color", "bright", "count", "number", "splat"),
}
PEER_LOST_MS = 5000


class Rules:
    def __init__(self):
        self.on = {"in": None, "out": None}      # None until a coin is read
        self.set = {}             # stop -> [left end, right end], once changed

    def pick(self, name, which):
        """A slider reached a stop. True when that changed the pick."""
        if name in STOPS[which] and name != self.on[which]:
            self.on[which] = name
            return True
        return False

    def ends(self, which):
        """[left end, right end] of the stop now picked, or None."""
        name = self.on[which]
        if name not in config.START:
            return None
        return list(self.set.get(name) or config.START[name])

    def press(self, which, end):
        """One press of the button at one end (0 left, 1 right): the next choice.
        With only two choices a press swaps the ends."""
        ab = self.ends(which)
        if ab is None:
            return False
        name = self.on[which]
        c = config.CHOICES[name]
        if len(c) == 2 and not config.EQUAL_ENDS:
            ab.reverse()
        else:
            k = (c.index(ab[end]) + 1) % len(c)
            if c[k] == ab[1 - end] and not config.EQUAL_ENDS:
                k = (k + 1) % len(c)
            ab[end] = c[k]
        self.set[name] = ab
        return True

    def rule(self):
        """The rule a wand gets, or None while a slider has nothing to give."""
        x, y = self.ends("in"), self.ends("out")
        if x is None or y is None:
            return None
        return {"i": self.on["in"], "x": x, "o": self.on["out"], "y": y}

    def view(self, which, linked=True):
        """All that a screen's picture depends on, as a tuple."""
        a, b = self.ends(which) or (None, None)
        return (which, self.on[which], a, b, linked)

    # ── the other screen's half ──

    def half(self, which):
        return {"p": which, "v": self.on[which], "e": self.ends(which)}

    def take_half(self, d):
        which, name, e = d.get("p"), d.get("v"), d.get("e")
        if which not in STOPS or name not in STOPS[which]:
            return
        self.pick(name, which)
        if (name in config.CHOICES and isinstance(e, list) and len(e) == 2
                and all([v in config.CHOICES[name] for v in e])):
            self.set[name] = e
