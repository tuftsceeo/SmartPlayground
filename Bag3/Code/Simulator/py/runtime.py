"""
Wand game simulator runtime.

Installs MicroPython shims, transforms verbatim libs + game sources to async,
builds fake hardware objects, and runs play() as a cancellable asyncio task.
"""

from __future__ import annotations

import asyncio
import importlib
import io
import os
import sys
import types
import traceback

# Paths relative to this file
_PY_DIR = os.path.dirname(os.path.abspath(__file__))
_SIM_ROOT = os.path.dirname(_PY_DIR)
_SHIMS = os.path.join(_PY_DIR, "shims")
_DEVICES = os.path.join(_PY_DIR, "devices")
_VENDOR = os.path.join(_SIM_ROOT, "vendor")
_VENDOR_LIB = os.path.join(_VENDOR, "lib")
_VENDOR_GAMES = os.path.join(_VENDOR, "games")

# Libs that sleep internally — must be AST-transformed to async.
_TRANSFORM_LIBS = (
    "brightness",
    "leds",
    "buzzer",
    "actions",
    "signals",
    "battery",
    "espnow_manager",
)

# Transformed libs a game cannot run without: a failure raises instead of
# being logged and skipped.
_REQUIRED_LIBS = ("espnow_manager",)

# Non-game modules shipped beside the games that a game imports by name
# (color_quest.py: `from target import SCORE_MAC`). Constants only, so
# loaded verbatim.
_GAME_HELPERS = ("target",)

# Libs with module-level calls / no sleeps — load verbatim (sync).
_RAW_LIBS = (
    "hubtype",
    "game_tags",
    # finddevice.py reads the wand's ID from it (no /device.json: the default ID).
    "device_cfg",
)

_SHIM_MODULES = (
    "sim_state",  # must be first — other shims import it at load time
    "machine",
    "neopixel",
    "_thread",
    "network",
    "espnow",
    "ubluetooth",
    "micropython",
)

_DEVICE_MODULES = (
    "lis2dw12",
    "max17048",
    "opt3002",
    "pn532",
    "nfc_reader",
)

# All named poses/gestures the motion controls can offer. A game with no
# _TEACHER_TABLE entry (e.g. a freshly generated jumpin.py) gets all of them
# when its code reads the accelerometer, and none when it does not.
_ALL_MOTION = [
    "tip_up", "tip_down", "left_up", "right_up", "face_up", "face_down",
    "jump", "shake", "flip",
]

# Hand-written per-game copy: button *kind* and motion vocabulary aren't
# reliably inferable from source (a busy-wait-until-release reads the same
# as a tap; "hold" vs "tap" is a UX call, not a fact in the code). A game
# name absent from this table gets every motion control if it reads the
# accelerometer and none if it does not — see get_capabilities().
_TEACHER_TABLE = {
    "jump": {
        "button": "tap",
        "motion": ["jump"],
    },
    "shake": {
        "button": "tap",
        "motion": ["shake"],
    },
    "shake_rainbow": {
        "button": "tap",
        "motion": ["shake"],
    },
    "sound": {
        "button": "hold",
        "motion": [],
    },
    "rainbow": {
        "button": "none",
        "motion": [],
    },
    "jumpin": {
        "button": "tap",
        "motion": [],
    },
    "nfc_sound": {
        "button": "hold",
        "motion": [],
    },
    "gestures": {
        "button": "hold",
        "tag_groups": [["red", "green", "blue"], ["play"]],
        "motion": ["jump", "shake", "flip", "tip_up", "tip_down", "left_up", "right_up", "face_up", "face_down"],
    },
    "simpleicecream": {
        "button": "tap",
        "motion": ["left_up", "right_up"],
    },
    "melody": {
        "button": "tap",
        "motion": [],
        "tag_groups": [
            ["note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high", "rest"],
            ["double_length", "halve_length"],
            ["backspace", "erase", "melody"],
        ],
        "reset_tag": "melody",
    },
    "cooking": {
        "button": "hold",
        "motion": [],
        "tag_groups": [["tomato", "milk", "cheese", "flour", "egg", "butter", "sugar"], ["cooking"]],
        "reset_tag": "cooking",
    },
    "multiicecream": {
        "button": "tap",
        "motion": ["left_up", "right_up"],
    },
    # Roles are picked with the `caller` / `player` tags, which come from
    # the game's own COMMANDS. The caller drives the round with the button;
    # a player is caught by moving during FREEZE or standing still during
    # DANCE, both read through MotionDetector, hence shake.
    "freeze_dance": {
        "button": "tap",
        "motion": ["shake"],
        "tag_groups": [["caller", "player"], ["go", "freeze"], ["rejoin"]],
    },
}


class _PrintStream(io.TextIOBase):
    def __init__(self, emit):
        self._emit = emit
        self._buf = ""

    def write(self, s):
        if not s:
            return 0
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self._emit(line)
        return len(s)

    def flush(self):
        if self._buf:
            self._emit(self._buf)
            self._buf = ""


class Runtime:
    def __init__(self):
        self._bootstrapped = False
        self._sources = {}  # optional in-memory file map: relpath -> text
        self._game_src = None  # last loaded game's source, for _game_reads_battery
        self._display_source = None  # host-supplied display (_icon.py) code
        self._game_mod = None
        self._game_name = None
        self._task = None
        self._hw = None
        self._old_stdout = None
        self._loop = None
        self.sim_state = None

    # ── Bootstrap ───────────────────────────────────────────────────

    def bootstrap(self, base_url=None, file_contents=None, workdir=None):
        """Install shims, patch time, load transformed libs.

        file_contents: optional dict of relative path -> source text
            (keys like 'vendor/lib/leds.py', 'vendor/hubtype.txt',
             'py/shims/machine.py', ...). When provided, sources are
            loaded from the dict instead of the filesystem.
        workdir: directory containing hubtype.txt (default: vendor/).
        base_url: unused in CPython; reserved for the JS host.
        """
        if file_contents:
            self._sources = dict(file_contents)

        self._ensure_paths()
        self._install_shims()
        self._install_devices()
        self._patch_time()

        import sim_state
        self.sim_state = sim_state
        sim_state.reset_io()

        # hubtype.txt must be openable as a relative path.
        wd = workdir or _VENDOR
        if not os.path.isdir(wd):
            os.makedirs(wd, exist_ok=True)
        hub_text = self._read_text("vendor/hubtype.txt", os.path.join(_VENDOR, "hubtype.txt"))
        if hub_text is not None:
            hub_path = os.path.join(wd, "hubtype.txt")
            with open(hub_path, "w") as f:
                f.write(hub_text if hub_text.endswith("\n") else hub_text + "\n")
        self._workdir = wd
        self._prev_cwd = os.getcwd()
        try:
            os.chdir(wd)
        except OSError:
            pass

        # Load libs. hubtype/game_tags stay sync (module-level calls).
        for name in _RAW_LIBS:
            self._load_raw_lib(name)
        for name in _TRANSFORM_LIBS:
            self._load_transformed_lib(name)
        for name in _GAME_HELPERS:
            self._load_game_helper(name)

        self._bootstrapped = True
        return self

    def _ensure_paths(self):
        for p in (_SHIMS, _DEVICES, _VENDOR_LIB, _PY_DIR):
            if p not in sys.path:
                sys.path.insert(0, p)

    def _install_shims(self):
        for name in _SHIM_MODULES:
            if name in sys.modules and getattr(sys.modules[name], "__sim_shim__", False):
                continue
            mod = self._load_raw_module(name, os.path.join(_SHIMS, name + ".py"),
                                        "py/shims/%s.py" % name)
            mod.__sim_shim__ = True
            sys.modules[name] = mod

    def _install_devices(self):
        for name in _DEVICE_MODULES:
            mod = self._load_raw_module(name, os.path.join(_DEVICES, name + ".py"),
                                        "py/devices/%s.py" % name)
            sys.modules[name] = mod

    def _patch_time(self):
        from time_patch import patch_time_module
        patch_time_module()

    def _read_text(self, rel_key, fs_path):
        if rel_key in self._sources:
            return self._sources[rel_key]
        # Also try basename-only and games/lib shortcuts.
        for alt in (rel_key, os.path.basename(rel_key),
                    rel_key.replace("vendor/", ""),
                    "games/" + os.path.basename(rel_key) if "games" in rel_key else None):
            if alt and alt in self._sources:
                return self._sources[alt]
        if fs_path and os.path.isfile(fs_path):
            with open(fs_path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def _load_raw_module(self, name, fs_path, rel_key):
        src = self._read_text(rel_key, fs_path)
        if src is None:
            raise FileNotFoundError("missing module source: %s (%s)" % (name, rel_key))
        mod = types.ModuleType(name)
        mod.__file__ = fs_path or rel_key
        mod.__sim_shim__ = True
        code = compile(src, mod.__file__, "exec")
        exec(code, mod.__dict__)
        return mod

    def _load_raw_lib(self, name):
        fs_path = os.path.join(_VENDOR_LIB, name + ".py")
        rel_key = "vendor/lib/%s.py" % name
        src = self._read_text(rel_key, fs_path)
        if src is None:
            return None
        if name in sys.modules:
            del sys.modules[name]
        mod = types.ModuleType(name)
        mod.__file__ = fs_path
        sys.modules[name] = mod
        exec(compile(src, fs_path, "exec"), mod.__dict__)
        return mod

    def _load_transformed_lib(self, name):
        from transform import transform_and_compile, runtime_namespace

        fs_path = os.path.join(_VENDOR_LIB, name + ".py")
        rel_key = "vendor/lib/%s.py" % name
        src = self._read_text(rel_key, fs_path)
        if src is None:
            return None

        if name in sys.modules:
            del sys.modules[name]

        try:
            code = transform_and_compile(src, filename=name + ".py")
        except Exception as e:
            if name in _REQUIRED_LIBS:
                raise
            # Optional libs shouldn't abort bootstrap.
            import sim_state
            sim_state.emit_log("skip lib %s: %s" % (name, e))
            return None
        mod = types.ModuleType(name)
        mod.__file__ = fs_path
        ns = runtime_namespace()
        mod.__dict__.update(ns)
        sys.modules[name] = mod
        try:
            exec(code, mod.__dict__)
        except Exception as e:
            del sys.modules[name]
            if name in _REQUIRED_LIBS:
                raise
            import sim_state
            sim_state.emit_log("exec lib %s failed: %s" % (name, e))
            return None
        return mod

    def _load_game_helper(self, name):
        fs_path = os.path.join(_VENDOR_GAMES, name + ".py")
        src = self._read_text("vendor/games/%s.py" % name, fs_path)
        if src is None:
            raise FileNotFoundError("missing game helper module: vendor/games/%s.py" % name)
        mod = types.ModuleType(name)
        mod.__file__ = fs_path
        sys.modules[name] = mod
        exec(compile(src, fs_path, "exec"), mod.__dict__)
        return mod

    # ── Game loading ────────────────────────────────────────────────

    def load_game(self, name_or_source):
        """Load a game by module name (jump, shake, ...) or raw source string."""
        if not self._bootstrapped:
            raise RuntimeError("call bootstrap() first")

        from transform import transform_and_compile, runtime_namespace, reset_watchdog
        reset_watchdog()

        if "\n" in name_or_source or name_or_source.strip().startswith(("import ", '"""', "from ")):
            name = "custom"
            src = name_or_source
        else:
            name = name_or_source.replace(".py", "")
            fs_path = os.path.join(_VENDOR_GAMES, name + ".py")
            rel_key = "vendor/games/%s.py" % name
            src = self._read_text(rel_key, fs_path)
            if src is None:
                raise FileNotFoundError("game not found: %s" % name)

        if name in sys.modules:
            del sys.modules[name]

        code = transform_and_compile(src, filename=name + ".py")
        mod = types.ModuleType(name)
        mod.__file__ = name + ".py"
        ns = runtime_namespace()
        mod.__dict__.update(ns)
        sys.modules[name] = mod
        exec(code, mod.__dict__)
        self._game_mod = mod
        self._game_name = name
        self._display_source = None
        self._game_src = src
        return mod

    def get_commands(self):
        if not self._game_mod:
            return []
        cmds = getattr(self._game_mod, "COMMANDS", None)
        if cmds is None:
            return []
        return sorted(cmds)

    def _tag_order(self, tags):
        """tags in the order the game's code first names them. A word the code
        never spells out (built at run time) goes last, by name. The game's own
        tag in exit_tags_excluding("...") does not count as naming it.
        """
        import ast
        first = {}
        try:
            tree = ast.parse(self._game_src or "")
        except SyntaxError:
            return sorted(tags)
        skip = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and getattr(node.func, "id", getattr(node.func, "attr", "")) == "exit_tags_excluding"):
                skip.update(id(a) for a in node.args)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
                at = (node.lineno, node.col_offset)
                if at < first.get(node.value, (1 << 30, 0)):
                    first[node.value] = at
        return sorted(tags, key=lambda t: (first.get(t, (1 << 30, 0)), t))

    def _game_reads_battery(self):
        """True when the game's play() actually reads its batt parameter.

        Every wand game declares batt now, so the signature no longer
        distinguishes them -- what matters is whether the body uses it.
        Walked with ast rather than matched with a regex so a mention in a
        comment or a string does not count.
        """
        if not self._game_src:
            return False
        import ast
        try:
            tree = ast.parse(self._game_src)
        except SyntaxError:
            return False
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or node.name != "play":
                continue
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and sub.id == "batt" and isinstance(sub.ctx, ast.Load):
                    return True
            return False
        return False

    def _game_reads_accel(self):
        """True when the game's code can reach the accelerometer.

        Counts any identifier, attribute or import containing "accel" or
        "lis2dw" (accel.read(), LIS2DW12(i2c), HUB_CONFIG["accel_int1_pin"]),
        and any use
        of play()'s fourth parameter whatever it is named, since main.py
        passes the accelerometer there positionally. A play() taking *args
        counts. Declaring the parameter without using it does not:
        parameters are ast.arg, not ast.Name.
        """
        if not self._game_src:
            return True
        import ast
        try:
            tree = ast.parse(self._game_src)
        except SyntaxError:
            return True

        def accel_word(name):
            n = (name or "").lower()
            return "accel" in n or "lis2dw" in n

        param = None
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "play":
                if node.args.vararg is not None:
                    return True
                if len(node.args.args) >= 4:
                    param = node.args.args[3].arg
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                if sub.id == param or accel_word(sub.id):
                    return True
            elif isinstance(sub, ast.Attribute) and accel_word(sub.attr):
                return True
            elif (isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant)
                  and isinstance(sub.slice.value, str) and accel_word(sub.slice.value)):
                return True
            elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in sub.names] + [getattr(sub, "module", None) or ""]
                if any(accel_word(m) for m in mods):
                    return True
        return False

    def set_display_source(self, src):
        """The display half of the loaded game, when the host has one (a
        generated game's _icon.py). None: only a vendored display file for
        the game's name counts."""
        self._display_source = src or None

    def _has_display_file(self):
        if self._display_source:
            return True
        if not self._game_name or self._game_name == "custom":
            return False
        rel = "vendor/display/games/%s.py" % self._game_name
        return self._read_text(rel, os.path.join(_VENDOR, "display", "games",
                                                 self._game_name + ".py")) is not None

    def _game_sends_radio(self):
        """True when the game source sends anything over ESP-NOW
        (enow.broadcast(...), enow.send_to(...)): it plays with other wands,
        displays or Splats rather than only listening for the Box."""
        if not self._game_src:
            return False
        import ast
        try:
            tree = ast.parse(self._game_src)
        except SyntaxError:
            return False
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("broadcast", "send_to")):
                return True
        return False

    def _game_sends_dicts(self):
        """True when the game source passes a dict literal to an ESP-NOW send
        (enow.broadcast({...}), enow.send_to(mac, {...})) -- the messages a
        display or another device reads."""
        if not self._game_src:
            return False
        import ast
        try:
            tree = ast.parse(self._game_src)
        except SyntaxError:
            return False
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("broadcast", "send_to")
                    and any(isinstance(a, ast.Dict) for a in node.args)):
                return True
        return False

    def _device_fields(self):
        return {
            "uses_display": self._game_sends_dicts(),
            "uses_radio": self._game_sends_radio(),
            "has_display_file": self._has_display_file(),
        }

    def get_capabilities(self):
        """Return what the loaded game actually uses, for filtering controls.

        nfcTags and battery are derived live from the loaded module; button
        and motion come from _TEACHER_TABLE (see its comment for why). A game
        not in that table (every generated game) gets a tap button, and every
        motion control only if its code reads the accelerometer.

        tagGroups (tags that belong together, or None) and resetTag (the
        game's own tag, where touching it starts the game over) come from the
        table too. ownTag is the game's own tag if its COMMANDS list it.
        """
        if not self._game_mod:
            return {"button": "tap", "motion": list(_ALL_MOTION), "nfcTags": [], "tagGroups": None,
                    "resetTag": None, "ownTag": None, "battery": False,
                    "buzzer": True, "uses_display": False, "uses_radio": False,
                    "has_display_file": False}

        mod = self._game_mod
        import game_tags

        # main.py documents COMMANDS as the name a game unions EXIT_TAGS
        # into, and every vendored game uses it except freeze_dance.py,
        # which calls the same set GAME_COMMANDS. Read either rather than
        # show that game no tags at all — its whole role-select step is
        # tag-driven. (The naming divergence is in the Bag trees, not here.)
        commands = set(getattr(mod, "COMMANDS", None)
                       or getattr(mod, "GAME_COMMANDS", None) or [])
        own_exit_tags = getattr(mod, "_EXIT_TAGS", None)
        # exit_tags_excluding(own_tag) drops exactly one tag from EXIT_TAGS;
        # recover it by diffing rather than re-parsing the game's call site.
        own_tag = (game_tags.EXIT_TAGS - own_exit_tags) if own_exit_tags is not None else set()
        table = _TEACHER_TABLE.get(self._game_name, {})
        # The game's own start tag is not a play card: the Simulator starts
        # the game itself, and the tag is used to reset or clear a game.
        # Only the shipped examples that use it in play (melody's erase,
        # cooking's clear) keep it; a generated game (not in the table) never.
        game_specific = commands - game_tags.EXIT_TAGS
        if self._game_name in _TEACHER_TABLE:
            game_specific |= own_tag & commands
        nfc_tags = self._tag_order(game_specific)

        battery = self._game_reads_battery()

        motion = table.get("motion")
        if motion is None:
            motion = _ALL_MOTION if self._game_reads_accel() else []
        return {
            "button": table.get("button", "tap"),
            "motion": list(motion),
            "nfcTags": nfc_tags,
            "tagGroups": table.get("tag_groups"),
            "resetTag": table.get("reset_tag"),
            "ownTag": next(iter(own_tag & commands), None),
            "battery": battery,
            "buzzer": True,  # every wand game plays sound; not derived
            **self._device_fields(),
        }

    # ── Hardware + run ──────────────────────────────────────────────

    async def _build_hw(self):
        import machine
        from machine import Pin
        from pn532 import PN532
        from lis2dw12 import LIS2DW12, RANGE_4G
        from max17048 import MAX17048
        from opt3002 import OPT3002
        from espnow_manager import ESPNowManager
        from leds import Leds
        from buzzer import Buzzer
        import brightness

        # Ambient light so calibrate (if called) is reasonable; for games that
        # skip calibrate, force a readable MULTIPLIER for the LED grid.
        self.sim_state.set_ambient_lux(max(self.sim_state.ambient_lux, 8000.0))
        brightness.MULTIPLIER = max(getattr(brightness, "MULTIPLIER", 0.05), 0.35)

        i2c = machine.SoftI2C(sda=Pin(22), scl=Pin(23), freq=100_000)
        nfc = PN532(i2c, 0x24)
        try:
            nfc.begin()
        except Exception:
            pass

        accel = LIS2DW12(i2c)
        accel.init(fs_range=RANGE_4G)

        batt = MAX17048(i2c)
        light = OPT3002(i2c)
        light.init()
        try:
            cal = brightness.calibrate(light)
            if asyncio.iscoroutine(cal) or asyncio.isfuture(cal):
                await cal
        except Exception:
            pass

        leds = await self._maybe_await(Leds())
        buz = await self._maybe_await(Buzzer(19))
        enow = await self._maybe_await(ESPNowManager())
        await self._maybe_await(enow.init())

        return {
            "nfc": nfc,
            "leds": leds,
            "buz": buz,
            "accel": accel,
            "i2c": i2c,
            "enow": enow,
            "batt": batt,
        }

    @staticmethod
    async def _maybe_await(value):
        if asyncio.iscoroutine(value) or asyncio.isfuture(value):
            return await value
        return value

    def _redirect_stdout(self):
        self._old_stdout = sys.stdout
        sys.stdout = _PrintStream(self.sim_state.emit_print)

    def _restore_stdout(self):
        if self._old_stdout is not None:
            try:
                sys.stdout.flush()
            except Exception:
                pass
            sys.stdout = self._old_stdout
            self._old_stdout = None

    # Copied from Wand Module/main.py _LOBBY_KEYS: the wand refuses a game
    # declaring any of these at load (lobby, Splat host and wand Splat games
    # are gone; a Splat plays from its companion's own file).
    _LOBBY_KEYS = ("SPLAT_HOST", "SPLATS_MIN", "PLAYERS_MIN", "SPLATS_LOCAL")

    async def _run_play(self):
        from transform import reset_watchdog
        reset_watchdog()
        hw = await self._build_hw()
        self._hw = hw
        play = getattr(self._game_mod, "play", None)
        if play is None:
            raise RuntimeError("game module has no play()")
        bad = [k for k in self._LOBBY_KEYS if hasattr(self._game_mod, k)]
        if bad:
            raise ValueError("%s: lobby/Splat game (%s) not supported"
                             % (self._game_name, ",".join(bad)))
        args = (hw["nfc"], hw["leds"], hw["buz"], hw["accel"], hw["i2c"], hw["enow"])
        try:
            result = play(*args, batt=hw["batt"])
        except TypeError:
            result = play(*args)
        if asyncio.iscoroutine(result) or asyncio.isfuture(result):
            await result

    async def start(self):
        """Start the loaded game as a cancellable task. Returns the task."""
        if not self._game_mod:
            raise RuntimeError("call load_game() first")
        if self._task and not self._task.done():
            await self.stop()

        self._redirect_stdout()

        async def _runner():
            try:
                await self._run_play()
                self.sim_state.emit_end()
            except asyncio.CancelledError:
                raise
            except Exception:
                tb = traceback.format_exc()
                self.sim_state.emit_print(tb)
                self.sim_state.emit_error(tb.splitlines()[-1])
                raise
            finally:
                self._restore_stdout()

        self._task = asyncio.create_task(_runner())
        self._task.add_done_callback(self._reap_task)
        return self._task

    @staticmethod
    def _reap_task(task):
        """Retrieve the task's exception so asyncio never logs "Task exception
        was never retrieved" (which Pyodide can surface as an unhandled JS
        promise rejection) for callers that don't hold onto / await the task
        themselves — e.g. the JS host, which only calls stop() later.
        `_runner()` already logs real failures; a cancellation is expected
        during a normal stop()/game-switch and needs no further handling.
        """
        if task.cancelled():
            return
        task.exception()

    async def stop(self):
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        self._task = None
        self._restore_stdout()
        # A game that doesn't turn its LEDs off on exit leaves its last frame
        # showing; the next game starts dark, as it does after a reboot.
        st = self.sim_state
        if st is not None and st.led_frame and any(any(p) for p in st.led_frame):
            st.emit_led_frame([(0, 0, 0)] * len(st.led_frame))

    def is_running(self):
        return self._task is not None and not self._task.done()


# Module-level singleton helpers for the JS host / tests.
_runtime = None


def get_runtime():
    global _runtime
    if _runtime is None:
        _runtime = Runtime()
    return _runtime


def bootstrap(**kwargs):
    return get_runtime().bootstrap(**kwargs)


def load_game(name_or_source):
    return get_runtime().load_game(name_or_source)


async def start():
    # Deliberately don't return the asyncio Task: Pyodide auto-links a
    # returned Task/Future to a JS promise, and since the JS host doesn't
    # hold onto or await it directly (it only calls stop() later), a normal
    # cancellation on game-switch would otherwise surface as an unhandled
    # promise rejection in the browser console. CPython callers that need
    # the Task (e.g. tests) should use Runtime.start() directly instead.
    await get_runtime().start()


async def stop():
    return await get_runtime().stop()


def get_commands():
    return get_runtime().get_commands()


def get_capabilities():
    return get_runtime().get_capabilities()


def set_display_source(src):
    get_runtime().set_display_source(src)
