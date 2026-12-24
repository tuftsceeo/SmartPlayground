"""
splat_api.py -- the Splat calls games use
=========================================
The Splat class drives one Splat over its splat_link.SplatLink; a game gets it as
splats.unit(0) (mini_splat.GameSplats). SplatGroup holds one Splat per
link of a splat_hub.SplatHub: its calls act on every Splat, poll() reports a
press or release from any of them with last_index saying which, and unit(i)
is one Splat's own Splat.

poll() must run every loop iteration: it alone sends the queued commands and
services the BLE link, the button debounce, note stops and waiting(). A game
that sleeps holds all of them up. color(), sound(), note() and play() return
True for "queued", not "sent" (splat_link.py). The idle loop and the running
game take turns, so exactly one loop polls at a time.

The action names below are the action-card names. ChatBroadcast's
splatActions.js takes them from Wand Module/lib/splat_api.py
(ChatBroadcast/tools/sync_splat_actions.py), so change a name there too.
"""

import time


# ─── Action vocabulary (card names) ───────────

COLOR_RGB = {
    "turnred": (255, 0, 0), "turnorange": (255, 66, 0),
    "turnyellow": (255, 230, 0), "turngreen": (0, 255, 0),
    "turncyan": (0, 255, 200), "turnblue": (0, 5, 255),
    "turnpurple": (110, 0, 255), "turnmagenta": (255, 0, 170),
    "turnpink": (255, 49, 85), "turnwhite": (232, 255, 197),
    "turnamber": (255, 140, 0), "turnlime": (150, 255, 0),
    "turnteal": (0, 255, 110),
    "turnoff": (0, 0, 0),
}

# The 14 Splat LEDs: even indexes are the inner ring, odd the outer points;
# 0-6 the left half, 7-13 the right (the halves are not verified on a Splat).
LED_PARTS = {
    "inner": (0, 2, 4, 6, 8, 10, 12),
    "outer": (1, 3, 5, 7, 9, 11, 13),
    "left": (0, 1, 2, 3, 4, 5, 6),
    "right": (7, 8, 9, 10, 11, 12, 13),
}

# name -> (note value, octave offset). The Splat's own numbers, not semitones;
# with the NOTE_ settings below they play a C major scale.
NOTE_VALUES = {
    "note_c": (1, 0), "note_d": (3, 0), "note_e": (6, 0), "note_f": (7, 0),
    "note_g": (10, 0), "note_a": (13, 0), "note_b": (15, 0),
    "note_c_high": (1, 1), "playnote": (1, 0),
}

ANIMAL_SOUNDS = {
    "cat": 19, "chicken": 20, "cow": 21, "dog": 22,
    "pig": 23, "duck": 24, "elephant": 25, "horse": 26, "goat": 28,
}

# ─── Splat write settings ─────────────────────

NOTE_OCTAVE = 4
NOTE_VELOCITY = 255
NOTE_INSTRUMENT = 16
SOUND_VOLUME = 255
# Sent (setVolume) on every connect. For bench tests a file /splat_volume.txt
# on the companion overrides it; delete it for games. 0 is quiet, not silent.
try:
    with open("/splat_volume.txt") as _f:
        SOUND_VOLUME = max(0, min(255, int(_f.read().strip())))
except (OSError, ValueError):
    pass
# note(): poll() stops the note this long after it starts on the Splat. A note
# lasts at most 1 s; only a held one may be longer.
NOTE_MS = 400
# note(name, hold=True): the note sounds while the Splat is pressed, with no time
# limit. poll() stops it when the button is up, and also when no button state
# has been heard for HOLD_QUIET_MS, so only fresh "pressed" messages keep it
# going. 2 s is about 13 ask_button in a row unanswered: a Splat does not
# answer every one, and the longest normal gap is not measured.
HOLD_QUIET_MS = 2000
# waiting(): one lit LED steps around the inner ring every SPIN_MS (>= 300),
# 2 LED writes per step, from poll(). Any color/sound/note/play stops it;
# note_off() does not. A Splat in a game is never dark: this shows that the
# game is running and waiting for a press.
SPIN_MS = 400
KEEPALIVE_MS = 60000   # a spare: ask_button already gives constant traffic
ASK_BUTTON_MS = 150         # ask_button cadence while ready; 0 = off


class Splat:
    def __init__(self, link):
        self.link = link
        link.on_note_start = self._note_started
        self._volume = SOUND_VOLUME
        self._volume_due = True        # to be sent on this connection
        self._note = None              # the 4 note values playing or queued, or None
        self._starts_due = 0           # notes still in the queue
        self._note_end = None          # ticks_ms when poll() stops it (held: may stop it
                                       # as quiet); None until the note has started
        self._held = False             # the note lasts while the Splat is pressed
        self._spin = None              # waiting() rgb, or None
        self._spin_i = 0
        self._spin_at = 0
        now = time.ticks_ms()
        self._kept_alive_at = now
        self._asked_at = now

    @property
    def connected(self):
        return self.link.ready

    def poll(self):
        """Service the BLE link; return "press", "release", or None. Every
        change is reported, in order, one per call.

        A link lost while the Splat is pressed gives a "release": the real one
        can never arrive. If it is still pressed after a reconnect, that is a
        new "press".
        """
        self.service()
        ev = self.link.next_event()
        return None if ev is None else "press" if ev else "release"

    def service(self):
        """poll() without taking an event."""
        now = time.ticks_ms()
        self.link.service(now)
        if not self.link.ready:
            self._volume_due = True
            self._note = None          # the link stops it after a reconnect
            self._starts_due = 0
            return
        if self._volume_due:
            self._volume_due = not self.link.set_volume(self._volume)
        if self._note is not None and self._note_over(now):
            self.note_off()
        if (self._spin is not None and self.link.idle
                and time.ticks_diff(now, self._spin_at) >= SPIN_MS):
            self._spin_step(now)
        if time.ticks_diff(now, self._kept_alive_at) >= KEEPALIVE_MS:
            self._kept_alive_at = now
            self.link.keep_alive()
        if time.ticks_diff(now, self._asked_at) >= ASK_BUTTON_MS:
            self._asked_at = now
            self.link.ask_button()

    def _note_started(self):
        """A note left the queue: its time starts now."""
        if self._starts_due:
            self._starts_due -= 1
        if not self._starts_due:
            self._note_end = time.ticks_add(time.ticks_ms(),
                                            HOLD_QUIET_MS if self._held else NOTE_MS)

    def _note_over(self, now):
        """True when the note should stop. A held one stops with the button,
        whatever the game does, or when the Splat's button messages are gone."""
        timed_out = (self._note_end is not None
                     and time.ticks_diff(now, self._note_end) >= 0)
        if not self._held:
            return timed_out
        return (not self.link.splat_pressed
                or (timed_out and time.ticks_diff(now, self.link.heard_at) >= HOLD_QUIET_MS))

    def set_volume(self, volume):
        """Volume 0-255 from now on, reconnects included. 0 is quiet, not silent."""
        self._volume = volume
        self._volume_due = True

    def waiting(self, color="turnblue"):
        """Show that the game waits for a press: one LED of card color
        `color` steps around the inner ring every SPIN_MS, from poll(). The
        outer LEDs are left as they are. Stopped by color, sound, note
        or play; call it again when a press's effect ends."""
        if not self.link.ready:
            return False
        rgb = COLOR_RGB.get(color)
        if rgb is None:
            print("  [ERR] splat.waiting: unknown name %r" % color)
            return False
        self._spin = rgb
        self._spin_i = -1              # first step clears the whole ring
        return self._spin_step(time.ticks_ms())

    def _spin_step(self, now):
        ring = LED_PARTS["inner"]
        self._spin_at = now
        prev = ring if self._spin_i < 0 else (ring[self._spin_i],)
        self._spin_i = (self._spin_i + 1) % len(ring)
        ok = self.link.set_leds(prev, COLOR_RGB["turnoff"])
        return self.link.set_leds((ring[self._spin_i],), self._spin) and ok

    def color(self, name, part=None):
        """Set the Splat's LEDs to a card color name, e.g. "turnred".
        part "inner", "outer", "left" or "right" sets only those LEDs (LED_PARTS) and leaves
        the others as they are; None sets all 14."""
        self._spin = None
        if not self.link.ready:
            return False
        rgb = COLOR_RGB.get(name)
        if rgb is None:
            print("  [ERR] splat.color: unknown name %r" % name)
            return False
        if part is None:
            return self.link.set_all_leds(rgb)
        leds = LED_PARTS.get(part)
        if leds is None:
            print("  [ERR] splat.color: unknown part %r" % part)
            return False
        return self.link.set_leds(leds, rgb)

    def sound(self, name):
        """Play an animal sound card name, e.g. "cat". Stops a playing note
        first."""
        self._spin = None
        if not self.link.ready:
            return False
        idx = ANIMAL_SOUNDS.get(name)
        if idx is None:
            print("  [ERR] splat.sound: unknown name %r" % name)
            return False
        self.note_off()
        return self.link.play_sound(idx, self._volume)

    def note(self, name, hold=False):
        """Play a short note card name, e.g. "note_c", on every call: stops
        the previous note and starts this one; poll() stops it NOTE_MS later.
        hold=True: it sounds for as long as this Splat is pressed, or until
        note_off(); if the Splat is not pressed now, it is a short note. Only
        one note plays at a time."""
        self._spin = None
        if not self.link.ready:
            return False
        v = NOTE_VALUES.get(name)
        if v is None:
            print("  [ERR] splat.note: unknown name %r" % name)
            return False
        self.note_off()
        note = (v[0], NOTE_OCTAVE + v[1], NOTE_VELOCITY, NOTE_INSTRUMENT)
        self._note = note              # before start_note(), which may send it at once
        self._held = bool(hold and self.link.splat_pressed)
        self._note_end = None
        self._starts_due += 1
        if self.link.start_note(*note):
            return True
        self._note = None
        self._starts_due -= 1
        return False

    def note_off(self):
        """Stop the playing note (the lights and waiting() go on). The stop is
        never lost: the link sends it until it is accepted, after a reconnect
        too. True, also when no note plays."""
        note, self._note = self._note, None
        if note is not None:
            self.link.stop_note(*note)
        return True

    def play(self, names):
        """Play a group of card action names together: colors, notes and
        sounds may all be named in one call, same as one AND-group in a
        wand action chain. Unknown names print [ERR] and are skipped;
        returns True only if everything in the group was queued."""
        self._spin = None
        ok = True
        for name in names:
            if name in COLOR_RGB:
                ok = self.color(name) and ok
            elif name in ANIMAL_SOUNDS:
                ok = self.sound(name) and ok
            elif name in NOTE_VALUES:
                ok = self.note(name) and ok
            else:
                print("  [ERR] splat.play: unknown action %r" % name)
                ok = False
        return ok

    def clear(self):
        """For the runtime, between games: forget what waits, stop a note,
        lights out (this also ends waiting())."""
        self._note = None
        self._starts_due = 0
        self.link.drop_waiting()
        return self.color("turnoff")

    def flush(self, timeout_ms):
        """Send what waits, for at most timeout_ms. True when nothing is left."""
        return self.link.flush(timeout_ms)


class SplatGroup:
    """Every configured Splat: calls act on all of them."""

    def __init__(self, hub):
        self.units = [Splat(link) for link in hub.links]
        self.last_index = 0

    @property
    def count(self):
        """Splats configured (not how many are up)."""
        return len(self.units)

    @property
    def connected_count(self):
        n = 0
        for u in self.units:
            if u.connected:
                n += 1
        return n

    @property
    def connected(self):
        """True once at least one Splat's BLE link is up."""
        return self.connected_count > 0

    def unit(self, i):
        """One Splat's own Splat object, 0-based. IndexError past count."""
        return self.units[i]

    def poll(self):
        """Service every Splat; return "press", "release" or None. The Splats
        take turns, each with its events in order; last_index is the index of
        the Splat that produced the event just returned."""
        for u in self.units:
            u.service()
        n = len(self.units)
        for k in range(1, n + 1):
            i = (self.last_index + k) % n
            ev = self.units[i].link.next_event()
            if ev is not None:
                self.last_index = i
                return "press" if ev else "release"
        return None

    def _each(self, call):
        """call(unit) on every unit; one with no link queues nothing but
        still ends its waiting(). True only if at least one is connected and
        every connected unit queued it."""
        any_up = False
        ok = True
        for u in self.units:
            up = u.connected
            done = call(u)
            if up:
                any_up = True
                ok = done and ok
        return any_up and ok

    def color(self, name, part=None):
        return self._each(lambda u: u.color(name, part))

    def sound(self, name):
        return self._each(lambda u: u.sound(name))

    def note(self, name, hold=False):
        return self._each(lambda u: u.note(name, hold))

    def note_off(self):
        for u in self.units:
            u.note_off()
        return True

    def play(self, names):
        return self._each(lambda u: u.play(names))

    def waiting(self, color="turnblue"):
        return self._each(lambda u: u.waiting(color))

    def clear(self):
        return self._each(lambda u: u.clear())

    def flush(self, timeout_ms):
        return self._each(lambda u: u.flush(timeout_ms))
