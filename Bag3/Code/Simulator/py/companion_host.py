"""
Splat Companion host for the simulator's Splat panel (js/panels/companion.js).

Runs in its own Pyodide (or a CPython test), like py/icon_host.py, whose
loading and game-switch machinery it reuses. It does what
SplatCompanions/main.py does once its Splat is linked: an idle loop that
answers start_game / stop over ESP-NOW and runs the companion file (the
game's `[DEVICE: splat]` file, SPLATS_LOCAL = 1) as

    play(nfc, leds, buz, accel, i2c, enow, batt, splats)

with nfc, buz, accel and leds do-nothing stand-ins (the 3 status lights
show only the companion's ID code, never game output),
enow the real espnow_manager over the room's bus, batt None and splats a
one-Splat GameSplats (SplatCompanions/mini_splat.py) over the real
splat_api.SplatGroup. The Splat itself is py/shims/splat_hub.py: always
linked, its writes reported to the host, its button pressed by the host.

Host side:
    set_status_callback(cb)   cb(json): the 3 status lights,
                              {"code": [3 ID colour names], "paired": bool}
    id_code(mac)              the 3-colour ID code (message-format.md)
    splat_hub.set_write_callback(cb) / press(mac) / release(mac)
    splat_mac                 this companion's Splat MAC
"""

import asyncio
import json
import os
import sys

from icon_host import IconHost, _StartGameCapture, _SHIMS, _PY_DIR, _SIM_ROOT

_LIB = os.path.join(_SIM_ROOT, "vendor", "lib")

_SHIM_MODULES = ("sim_state", "machine", "neopixel", "_thread", "network", "espnow",
                 "micropython", "splat_hub")
_RAW_LIBS = ("hubtype", "splat_api")
# leds is loaded for its color constants (a game imports OFF, GREEN, ...);
# the leds play() gets is _StatusLeds.
_TRANSFORM_LIBS = ("brightness", "leds", "espnow_manager")

# Copied from SplatCompanions/main.py and mini_splat.py.
_LOBBY_KEYS = ("SPLAT_HOST", "SPLATS_MIN", "PLAYERS_MIN")
GLOW = (0, 12, 24)
STATUS_LEDS = 3
IDLE_LOOP_MS = 20


# The app's ID_CODE_COLORS (ChatBroadcast/js/distribute.js), in order.
ID_CODE_COLORS = ("RED", "YELLOW", "GREEN", "CYAN", "BLUE", "PURPLE", "WHITE", "PINK")


def id_code(mac):
    """The companion's 3-colour ID code from its address (message-format.md,
    "Splat companion ID code"): the last 3 bytes as one number, read as 3
    base-8 digits (lowest first, after dropping the 2 always-zero low bits); c2 steps on if it equals c1, c3 steps on if
    it equals c2."""
    b = [int(x, 16) for x in mac.split(":")]
    n = len(ID_CODE_COLORS)
    v = ((b[-3] << 16) | (b[-2] << 8) | b[-1]) >> 2   # ESP32 MACs end in a multiple of 4
    c1 = v % n
    c2 = (v // n) % n
    c3 = (v // (n * n)) % n
    if c2 == c1:
        c2 = (c2 + 1) % n
    if c3 == c2:
        c3 = (c3 + 1) % n
    return [ID_CODE_COLORS[c1], ID_CODE_COLORS[c2], ID_CODE_COLORS[c3]]


class _Null:
    """nfc, buz, accel and leds: the companion has none for games (its lights
    show only its ID code); every call does nothing."""

    def __getattr__(self, attr):
        return lambda *a, **k: None


def _clear(group):
    """mini_splat.MiniSplat.clear: stop a note still playing, lights out."""
    group.note_off()
    group.color("turnoff")


class GameSplats:
    """mini_splat.GameSplats: count 1, unit(i), poll() -> ("press", 0) etc."""

    def __init__(self, group):
        self._group = group
        _clear(group)           # mini_splat: no leftover ID code or note in the game

    @property
    def count(self):
        return 1

    def unit(self, i):
        return self._group.unit(i)

    def poll(self):
        ev = self._group.poll()
        return None if ev is None else (ev, self._group.last_index)


class CompanionHost(IconHost):
    def __init__(self):
        super().__init__()
        self._status_cb = None
        self.splat_mac = None
        self.group = None
        self.code = None
        self._paired = None

    def set_status_callback(self, cb):
        self._status_cb = cb

    def _emit_status(self):
        """The ID code on the 3 lights: steady unpaired, breathing paired."""
        paired = bool(self.group and self.group.unit(0).connected)
        if paired == self._paired:
            return
        self._paired = paired
        if self._status_cb:
            self._status_cb(json.dumps({"code": self.code, "paired": paired}))

    def bootstrap(self, file_contents=None, workdir=None, mac=None, hubtype_text=None):
        if file_contents:
            self._sources = dict(file_contents)
        for p in (_SHIMS, _PY_DIR):
            if p not in sys.path:
                sys.path.insert(0, p)
        for name in _SHIM_MODULES:
            mod = self._exec_raw(name, "py/shims/%s.py" % name, os.path.join(_SHIMS, name + ".py"))
            mod.__sim_shim__ = True
        from time_patch import patch_time_module
        patch_time_module()

        import sim_state
        self.sim_state = sim_state
        sim_state.reset_io()
        if mac:
            sim_state.set_own_mac(mac)
        own = sim_state.mac_to_str(sim_state.own_mac).upper()
        # Splat MACs, as the wand's simulated Splats had: 5A:00:<own[-5:]>:00:00.
        self.splat_mac = "5A:00:%s:00:00" % own[-5:]
        self.code = id_code(own)

        wd = workdir or os.getcwd()
        os.makedirs(wd, exist_ok=True)
        os.chdir(wd)
        if hubtype_text is None:
            hubtype_text = self._read("vendor/hubtype.txt", os.path.join(_SIM_ROOT, "vendor", "hubtype.txt"))
        with open("hubtype.txt", "w") as f:
            f.write(hubtype_text)
        for name in _RAW_LIBS:
            self._exec_raw(name, "vendor/lib/%s.py" % name, os.path.join(_LIB, name + ".py"))
        for name in _TRANSFORM_LIBS:
            self._exec_transformed(name, "vendor/lib/%s.py" % name, os.path.join(_LIB, name + ".py"))

        import splat_hub
        import splat_api
        self.group = splat_api.SplatGroup(splat_hub.SplatHub(count=1, macs=[self.splat_mac]))
        self._emit_status()
        return self

    def set_game(self, slug, src):
        """Install the companion file under the game's slug."""
        super().set_game(slug, src)

    def _glow(self):
        u = self.group.unit(0)
        if u.connected:
            u._check(u.link.set_all_leds(GLOW), "glow")

    async def _launch_game(self, name):
        try:
            while self.is_game(name):
                try:
                    mod = self._exec_transformed(name, None, None, src=self._games[name])
                    play_func = getattr(mod, "play")
                    bad = [k for k in _LOBBY_KEYS if hasattr(mod, k)]
                    # main.py: refused only for more than 1 Splat; with none
                    # connected yet the game starts and the Splat joins later.
                    if bad or (getattr(mod, "SPLATS_LOCAL", None) or 0) > 1:
                        raise ValueError("%s: needs SPLATS_LOCAL = 1 and no %s"
                                         % (name, ",".join(_LOBBY_KEYS)))
                except Exception as e:
                    await self._game_load_failed(name, e)
                    return
                wrapper = _StartGameCapture(self.enow)
                self.running_game = name
                null = _Null()
                args = (null, null, null, null, None, wrapper, None, GameSplats(self.group))
                try:
                    n = play_func.__code__.co_argcount
                    result = play_func(*args[:n])
                    if asyncio.iscoroutine(result):
                        await result
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    self._print('{"type":"error","where":"game_run","slug":"%s"}' % name)
                    await self._game_load_failed(name, e)
                    return
                finally:
                    self.running_game = None
                next_name = wrapper.pending_name
                sys.modules.pop(name, None)
                if not next_name or not self.is_game(next_name):
                    break
                name = next_name
        finally:
            # main.py _launch_game: splat.after_game() turns the Splat off and glows.
            _clear(self.group)
            self._glow()

    async def _game_load_failed(self, name, exc):
        import traceback
        self._print("  [FAIL] game_load: %s" % name)
        self._print("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)).rstrip())
        sys.modules.pop(name, None)

    async def _idle_loop(self):
        from espnow_manager import ESPNowManager
        from transform import reset_watchdog
        reset_watchdog()
        self.enow = await ESPNowManager()
        await self.enow.init()
        self.group.poll()       # the link comes up
        self._glow()
        while True:
            self.group.poll()   # main.py: the idle loop services the link
            self._emit_status()
            msg_type, data, _mac = await self.enow.poll()
            if msg_type == "start_game":
                name = data.get("name") if isinstance(data, dict) else None
                if name and self.is_game(name):
                    await self._launch_game(name)
                elif name:
                    self._print("  no game %r on this companion" % name)
            await self._sleep_ms(IDLE_LOOP_MS)


_host = None


def get_host():
    global _host
    if _host is None:
        _host = CompanionHost()
    return _host
