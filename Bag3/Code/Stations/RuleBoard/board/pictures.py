"""
The two screens. PLACEHOLDERS: each stop and each end is its name in text.

An icon replaces a name as one file, with no change here:

    /art/<key>.bin    key: the stop ("pitch") or stop-value of an end ("pitch-0")

First byte: width / 8. Second byte: height. Then the rows, 8 pixels a byte, left
pixel first, 1 is black. Largest size: SLOTS. A missing, broken or too large
file shows the name. Keep them in RuleBoard/art/; gather.py copies that folder.
"""

import framebuf

W, H = 792, 272
ART_DIR = "/art"
# x, y, width, height of what fits: the stop on top, its two ends below.
SLOTS = {"stop": (120, 8, 552, 88), "left": (16, 112, 352, 144), "right": (424, 112, 352, 144)}

WORDS = {
    "pitch": {0: "face up", 5: "half way", 10: "face down"},
    "yaw": {0: "right up", 5: "half way", 10: "left up"},
    "roll": {0: "upright", 5: "half way", 10: "upside down"},
    "light": {0: "dark", 5: "half way", 10: "bright"},
    "button": {0: "released", 1: "pressed"},
    "color": ("red", "orange", "yellow", "green", "light blue", "blue", "violet"),
}
OFF = ("volume", "tone", "bright")       # 0 is off


def name(stop, v):
    """The words for one end."""
    if stop in WORDS:
        return WORDS[stop][v]
    return "off" if v == 0 and stop in OFF else str(v)


def draw(fb, view):
    _which, stop, a, b, linked = view
    fb.fill(0)
    put(fb, "stop", stop or "none", stop or "slide")
    if a is not None:
        put(fb, "left", "%s-%d" % (stop, a), name(stop, a))
        put(fb, "right", "%s-%d" % (stop, b), name(stop, b))
        fb.fill_rect(W // 2 - 2, 120, 4, 128, 1)
    if not linked:                       # the other screen is not answering
        fb.fill_rect(730, 14, 16, 6, 1)
        fb.fill_rect(760, 14, 16, 6, 1)
        fb.line(746, 26, 760, 6, 1)


def put(fb, slot, key, words):
    """The icon for key in the middle of its slot, or its words."""
    x, y, w, h = SLOTS[slot]
    try:
        with open("%s/%s.bin" % (ART_DIR, key), "rb") as f:
            iw, ih = f.read(2)
            data = bytearray(f.read())
        iw *= 8
        if iw and ih and iw <= w and ih <= h and len(data) == iw * ih // 8:
            fb.blit(framebuf.FrameBuffer(data, iw, ih, framebuf.MONO_HLSB),
                    x + (w - iw) // 2, y + (h - ih) // 2)
            return
        print(f"{key}.bin: wrong size")
    except (OSError, ValueError):
        pass
    big = min(w // (8 * len(words)), h // 8)
    x += (w - 8 * len(words) * big) // 2
    y += (h - 8 * big) // 2
    dots = framebuf.FrameBuffer(bytearray(8 * len(words)), 8 * len(words), 8, framebuf.MONO_HLSB)
    dots.text(words, 0, 0, 1)
    for r in range(8):
        for c in range(8 * len(words)):
            if dots.pixel(c, r):
                fb.fill_rect(x + c * big, y + r * big, big, big, 1)
