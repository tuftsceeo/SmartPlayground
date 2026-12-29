"""
The speaker on screen 2: a soft click and a chime, through an I2S amplifier.

Playing never waits: the sounds are made once at start-up and I2S copies them
out in the background.
"""

import math
from array import array

RATE = 16000
CLICK = ((1200, 12),)                    # (Hz, ms)
CHIME = ((784, 90), (1047, 220))
CLICK_LEVEL = 0.15
CHIME_LEVEL = 0.4


def tones(notes, level):
    """16-bit samples. Each note fades out, so it doesn't end in a pop."""
    out = array("h")
    for hz, ms in notes:
        n = RATE * ms // 1000
        for k in range(n):
            v = math.sin(6.2832 * hz * k / RATE) * (1 - k / n)
            out.append(int(32767 * level * v * min(1, k / 16)))
    return out


class Speaker:
    def __init__(self, i2s):
        """i2s: a machine.I2S for sending, 16-bit mono at RATE."""
        self.i2s = i2s
        self.sounds = {"click": tones(CLICK, CLICK_LEVEL), "chime": tones(CHIME, CHIME_LEVEL)}
        self.busy = False
        self.next = None
        i2s.irq(self._done)              # this is what makes write() return at once

    def _done(self, _i2s):
        self.busy = False

    def play(self, name):
        """A chime waits for a click to end. A click never waits: a late one is noise."""
        if not self.busy:
            self.busy = True
            self.i2s.write(self.sounds[name])
        elif name == "chime":
            self.next = name

    def poll(self):
        if self.next and not self.busy:
            name, self.next = self.next, None
            self.play(name)
