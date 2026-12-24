"""
Simulated Splats, in place of lib/splat_hub.py and the BLE stack under it
(splat_link.py, ble_splat.py).

py/companion_host.py builds `SplatHub(count=1, macs=[...])` and the real
splat_api.SplatGroup drives its link, so the idle glow and every companion
game's Splat calls run the vendored code unchanged. Only the radio is
missing: a link is ready unless the host unplugs it, and every write goes
to the host.

Host side:
    set_write_callback(cb)   cb(mac, op, args_json) per link write; op is
                             "leds" [r, g, b], "sound" [idx], "noteOn"
                             [value, octave], "noteOff" [value, octave],
                             "ledsOff" [] or "ledsIdx" [[i...], r, g, b]
    press(mac) / release(mac)  the Splat's button
    set_ready(mac, up)       unplug (False) or reconnect (True); a
                             reconnect counts as a new connect, as on BLE.
                             Remembered for a hub built later.
    macs()                   the current hub's Splat MACs, in local order
"""

import json
import time

_write_cb = None
_hub = None
_want = {}              # mac -> ready, as last set by the host (default True)


def set_write_callback(cb):
    global _write_cb
    _write_cb = cb


def _link(mac):
    if _hub is not None:
        for link in _hub.links:
            if link.mac_address == mac:
                return link
    raise KeyError("no simulated Splat %s" % mac)


def press(mac):
    _link(mac)._button(True)


def release(mac):
    _link(mac)._button(False)


def set_ready(mac, up):
    _want[mac] = bool(up)
    if _hub is not None:
        for link in _hub.links:
            if link.mac_address == mac:
                link.want_ready = bool(up)


def macs():
    return [] if _hub is None else [link.mac_address for link in _hub.links]


class SplatLink:
    """The surface of splat_link.SplatLink that splat_api uses."""

    def __init__(self, mac_address):
        self.mac_address = mac_address
        self.pinned = True
        self.direct = True
        self.ready = False
        self.want_ready = _want.get(mac_address, True)
        self.connects = 0
        self.drops = 0
        self.scan_gate = None
        self._events = []
        self.on_note_start = None
        self._sounding = None        # a started note not yet stopped
        self.stats = {}
        self._down = False           # the real button, linked or not
        self.splat_pressed = False   # the state the driver knows
        self.heard_at = 0

    def _button(self, down):
        self._down = down
        if self.ready:
            self._heard()

    def _heard(self):
        """The Splat tells its button state: a press, a release or a reply."""
        self.heard_at = time.ticks_ms()
        if self._down != self.splat_pressed:
            self.splat_pressed = self._down
            self._events.append(self._down)

    def service(self, now):
        if self.want_ready and not self.ready:
            self.ready = True
            self.connects += 1
            self.drop_waiting()
        elif self.ready and not self.want_ready:
            self.ready = False
            self.drops += 1
            if self.splat_pressed:
                self.splat_pressed = False
                self._events.append(False)

    def next_event(self):
        return self._events.pop(0) if self._events else None

    # No queue here: a command reaches the simulated Splat at once.
    idle = True

    def drop_waiting(self):
        if self._sounding is not None and self.ready:
            self.stop_note(*self._sounding)

    def flush(self, timeout_ms):
        return True

    def _w(self, op, args=()):
        if not self.ready:
            return False
        if _write_cb is not None:
            _write_cb(self.mac_address, op, json.dumps(list(args)))
        return True

    def keep_alive(self):
        return self.ready

    def ask_button(self):
        if self.ready:
            self._heard()
        return self.ready

    def set_all_leds(self, rgb):
        return self._w("leds", rgb)

    def set_leds(self, leds, rgb):
        # The LED indexes as sent (splat_api.LED_PARTS); js/splats.js maps them.
        return self._w("ledsIdx", (list(leds),) + tuple(rgb))

    def play_sound(self, idx, volume):
        return self._w("sound", (idx,))

    def set_volume(self, vol):
        return self._w("volume", (vol,))

    def start_note(self, value, octave, velocity, instrument):
        if not self._w("noteOn", (value, octave)):
            return False
        self._sounding = (value, octave, velocity, instrument)
        if self.on_note_start:
            self.on_note_start()
        return True

    def stop_note(self, value, octave, velocity, instrument):
        self._sounding = None
        return self._w("noteOff", (value, octave))

    def allLEDsOff(self):
        return self._w("ledsOff")

    def _stop_scan(self):
        pass

    def close(self):
        self.ready = False
        self.want_ready = False


class SplatHub:
    def __init__(self, count=1, macs=None):
        global _hub
        macs = [m.upper() for m in (macs or [])]
        self.pinned = list(macs)
        self.links = [SplatLink(m) for m in macs]
        self.discovering = False
        self.misrouted = 0
        _hub = self

    def _may_scan(self, link):
        # scan_gate, as on the device; the Simulator never scans.
        return True
