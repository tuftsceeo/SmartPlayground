"""
splat_api.py -- the `splat` object games receive
==================================================
play(splat, leds, enow, batt=None) games get a SplatGroup instead of the
wand's five hardware objects: there is no NFC, buzzer, motor or
accelerometer here, and the Splats themselves are BLE, not local
peripherals.

SplatGroup drives every Splat this station is configured for (hubtype.py
max_splats / splat_macs; 4 by default) through one SplatAPI per Splat:
color/sound/note/note_off/play act on all of them, poll() reports a press or
release from any of them with last_index saying which, and unit(i) is one
Splat's own SplatAPI. With one Splat it behaves exactly as that Splat's
SplatAPI.

A game MUST call splat.poll() every loop iteration, exactly as it polls
enow. main.py hands the same SplatGroup to the idle loop (companion.py)
and to each game in turn, so exactly one loop polls it at a time and
nothing else services the BLE links, their keepalives or their button
debounce.

This file is the single source of the action vocabulary below.
ChatBroadcast's js/splat/splatActions.js is generated from it by
ChatBroadcast/tools/sync_splat_actions.py -- run that after editing any of
COLOR_RGB, NOTE_VALUES or ANIMAL_SOUNDS (--check reports drift). The names
are the Bag2 wand's action-card names.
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
# 0-6 the left half, 7-13 the right (left/right not yet checked on a Splat).
LED_PARTS = {
    "inner": (0, 2, 4, 6, 8, 10, 12),
    "outer": (1, 3, 5, 7, 9, 11, 13),
    "left": (0, 1, 2, 3, 4, 5, 6),
    "right": (7, 8, 9, 10, 11, 12, 13),
}

# name -> (note value, octave offset). Values from the Jan 2026 wand-side
# controller (Bag2 SP_NOTE_MAP), which played a scale on bench Splats
# 2026-12-03. The older values (0..11, velocity 127, instrument 17) are not
# used: results with them were inconsistent.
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
# Bench testing: a file /splat_volume.txt on the companion (e.g. "0") sets
# the volume instead; delete it for games. The volume is sent (setVolume) on
# every connect. Note: volume 0 is quiet, not silent.
try:
    with open("/splat_volume.txt") as _f:
        SOUND_VOLUME = max(0, min(255, int(_f.read().strip())))
except (OSError, ValueError):
    pass
# note(): every call plays a short note. The previous one is stopped first and
# each note is stopped (noteOff) NOTE_MS after it starts, from poll(), so a
# game never needs to stop it. User rule: a note off within 1 s; only a held
# note may be longer. There is no call that silences a Splat: the commands
# 02 00 and 04 00 mute it until the next playSound, even across a power cycle,
# and ble_splat._write_command refuses them (known_issues/2026-12-03-splat-
# soundoff-alltasksoff-mute.md).
NOTE_MS = 400
# note(name, hold=True): the note keeps sounding until note_off() or the next
# note -- press starts it, release stops it. HOLD_MAX_MS stops it if the
# release was missed.
HOLD_MAX_MS = 3000
# A noteOff the BLE stack refused, or one due while the link was down, is sent
# again from poll(), at most once every STOP_RETRY_MS until it is accepted.
STOP_RETRY_MS = 100
# waiting(): one lit LED steps around the inner ring every SPIN_MS (>= 300),
# 2 setLEDs writes per step, from poll(). Any color/sound/note/play stops it;
# note_off() does not. Shows that a game is running and waiting for a press
# (user 2026-12-03: a Splat in a game is never dark).
SPIN_MS = 400
KEEPALIVE_MS = 60000   # a spare: readSwitches already gives constant traffic
SWITCH_POLL_MS = 150         # readSwitches cadence while ready; 0 = off


class SplatAPI:
    def __init__(self, link):
        self.link = link
        self.write_failures = 0
        self._active_note = None       # (value, octave) until its noteOff is accepted
        self._note_end = 0             # ticks_ms when poll() stops it
        self._stopping = False         # the active note's noteOff is still to be sent
        self._stop_at = 0              # ticks_ms of the last noteOff attempt
        self._down = False             # the last event returned was "press"
        self._spin = None              # waiting() rgb, or None
        self._spin_i = 0
        self._spin_at = 0
        now = time.ticks_ms()
        self._last_ka = now
        self._last_sw = now
        self._vol_sent = False         # setVolume sent on this connection

    @property
    def connected(self):
        return self.link.ready

    def poll(self):
        """Service the BLE link; return "press", "release", or None.

        Only the most recent debounced edge is reported when more than one
        arrived since the last poll() -- a game loop that polls every
        `time.sleep_ms(1)` iteration never falls behind enough for that to
        matter in practice.

        A link lost while the Splat is pressed returns "release" at once: the
        real one can never arrive. If it is still pressed after a reconnect,
        that is a new "press".
        """
        now = time.ticks_ms()
        self.link.service(now)
        if (self._active_note is not None
                and (self._stopping or time.ticks_diff(now, self._note_end) >= 0)):
            self.note_off()
        if not self.link.ready:
            self._vol_sent = False
            if self._down:
                self._down = False
                return "release"
            return None
        if not self._vol_sent:
            self._vol_sent = True
            self._check(self.link.setVolume(SOUND_VOLUME), "setVolume")
        if (self._spin is not None
                and time.ticks_diff(now, self._spin_at) >= SPIN_MS):
            self._spin_step(now)
        if time.ticks_diff(now, self._last_ka) >= KEEPALIVE_MS:
            self._last_ka = now
            self._check(self.link.keepAlive(), "keepAlive")
        if SWITCH_POLL_MS and time.ticks_diff(now, self._last_sw) >= SWITCH_POLL_MS:
            self._last_sw = now
            self._check(self.link.readSwitches(), "readSwitches")
        events = self.link.take_events()
        if not events:
            return None
        self._down = events[-1] == 1
        return "press" if self._down else "release"

    def _check(self, ok, what):
        if not ok:
            self.write_failures += 1
            if self.write_failures == 1:
                print("  [ERR] splat.%s write failed" % what)
        return ok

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
        r, g, b = self._spin
        a = self._check(self.link.setLEDs(prev, 0, 0, 0), "waiting")
        ok = self._check(self.link.setLEDs((ring[self._spin_i],), r, g, b), "waiting") and a
        self._spin_at = time.ticks_ms()     # after the paced writes: >= SPIN_MS apart
        return ok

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
            return self._check(self.link.setLEDsON(rgb), "color")
        leds = LED_PARTS.get(part)
        if leds is None:
            print("  [ERR] splat.color: unknown part %r" % part)
            return False
        return self._check(self.link.setLEDs(leds, rgb[0], rgb[1], rgb[2]), "color")

    def sound(self, name):
        """Play an animal sound card name, e.g. "cat". Stops a playing note
        first. The sound plays even if that stop is refused; poll() sends the
        stop again."""
        self._spin = None
        if not self.link.ready:
            return False
        idx = ANIMAL_SOUNDS.get(name)
        if idx is None:
            print("  [ERR] splat.sound: unknown name %r" % name)
            return False
        self.note_off()
        return self._check(self.link.playSound(idx, SOUND_VOLUME), "sound")

    def note(self, name, hold=False):
        """Play a short note card name, e.g. "note_c", on every call: stops
        the previous note, sends noteOn, and poll() stops it NOTE_MS later.
        hold=True: it sounds until note_off(), at most HOLD_MAX_MS. Only one
        note plays at a time: if the previous note's stop is refused, no new
        note starts (False) and poll() sends the stop again."""
        self._spin = None
        if not self.link.ready:
            return False
        v = NOTE_VALUES.get(name)
        if v is None:
            print("  [ERR] splat.note: unknown name %r" % name)
            return False
        if not self.note_off():
            return False
        value, octave_offset = v
        octave = NOTE_OCTAVE + octave_offset
        ok = self._check(
            self.link.noteOn(value, NOTE_VELOCITY, octave, NOTE_INSTRUMENT),
            "note")
        if ok:
            self._active_note = (value, octave)
            self._note_end = time.ticks_add(time.ticks_ms(),
                                            HOLD_MAX_MS if hold else NOTE_MS)
        return ok

    def note_off(self):
        """Stop the playing note now (noteOff only; the lights and waiting()
        go on). True when no note is left playing. False when the noteOff
        could not be sent (refused, or the link is down): the note is kept
        and poll() sends its noteOff again, after a reconnect too. Calls
        less than STOP_RETRY_MS after a failed try write nothing."""
        if self._active_note is None:
            return True
        now = time.ticks_ms()
        if self._stopping and time.ticks_diff(now, self._stop_at) < STOP_RETRY_MS:
            return False
        self._stopping = True
        self._stop_at = now
        if not self.link.ready:
            return False
        value, octave = self._active_note
        if not self._check(
                self.link.noteOff(value, NOTE_VELOCITY, octave, NOTE_INSTRUMENT),
                "note_off"):
            self._stop_at = time.ticks_ms()     # after the write's pacing wait
            return False
        self._active_note = None
        self._stopping = False
        return True

    def play(self, names):
        """Play a group of card action names together: colors, notes and
        sounds may all be named in one call, same as one AND-group in a
        wand action chain. Unknown names print [ERR] and are skipped;
        returns True only if every write in the group succeeded."""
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


EVENT_QUEUE_MAX = 16    # SplatGroup press/release events held between polls


class SplatGroup:
    """Every configured Splat, as one `splat` game argument."""

    def __init__(self, hub):
        self.hub = hub
        self.units = [SplatAPI(link) for link in hub.links]
        self.links = hub.links
        self.last_index = None
        self._pending = []           # (index, "press"/"release"), oldest first
        self.events_dropped = 0

    @property
    def count(self):
        """Splats this station is configured for (not how many are up)."""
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

    @property
    def write_failures(self):
        return sum(u.write_failures for u in self.units)

    def unit(self, i):
        """One Splat's own SplatAPI, 0-based. IndexError past count."""
        return self.units[i]

    def poll(self):
        """Service every Splat; return "press", "release" or None.

        Events from different Splats are queued and returned one per call,
        oldest first; last_index is the index of the Splat that produced
        the event just returned.
        """
        for i, u in enumerate(self.units):
            ev = u.poll()
            if ev is not None:
                if len(self._pending) >= EVENT_QUEUE_MAX:
                    self.events_dropped += 1
                    print("  [ERR] splat group event queue full: %s from %d dropped"
                          % (ev, i))
                else:
                    self._pending.append((i, ev))
        if not self._pending:
            return None
        i, ev = self._pending.pop(0)
        self.last_index = i
        return ev

    def _each(self, call):
        """call(unit) on every unit; one with no link writes nothing but
        still ends its waiting(). True only if at least one is connected and
        every connected unit's write succeeded."""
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
        """Stop every unit's note. True when no note is left playing."""
        ok = True
        for u in self.units:
            ok = u.note_off() and ok
        return ok

    def play(self, names):
        return self._each(lambda u: u.play(names))

    def waiting(self, color="turnblue"):
        return self._each(lambda u: u.waiting(color))
