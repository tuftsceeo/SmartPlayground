"""
One device of a room test (py/room.py), in its own process.

The wand runtime, icon host and companion host each keep their state in
module globals (sim_state, the shims, the vendored libraries), so a room
runs one device per process, as the browser runs one Pyodide per device.

    python3 room_device.py '<json config>'

Config: kind ("wand" | "icon" | "splat"), mac, slug, src (the game file's
text), icons ({name: icon file text}, icon only), workdir.

Talks JSON lines: commands on stdin, events on stdout (anything the game
prints to stdout goes to stderr). Event times "t" are virtual ms on the
room clock, which every device mirrors from the same monotonic start.

Commands:  go {t0, scale} | rx {src, p} | tap {card, uid, dwell}
           | button {down} | press | release | quit
Events:    ready {cards} | run {on} | tx {dst, p} | splat {op, args}
           | print {text} | error {text}
"""

import asyncio
import json
import os
import sys
import threading
import time as _rt

_PY_DIR = os.path.dirname(os.path.abspath(__file__))
if _PY_DIR not in sys.path:
    sys.path.insert(0, _PY_DIR)

_OUT = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)
sys.stdout = sys.stderr
_lock = threading.Lock()
_anchored = False


def _now():
    if not _anchored:
        return 0
    import time_patch
    return int(time_patch._virtual_ms())


def emit(ev, **kw):
    kw["ev"] = ev
    kw["t"] = _now()
    line = json.dumps(kw)
    with _lock:
        _OUT.write(line + "\n")
        _OUT.flush()


def _mac_str(m):
    if isinstance(m, (bytes, bytearray)):
        return ":".join("%02x" % b for b in m)
    return str(m)


def _bootstrap(cfg):
    kind = cfg["kind"]
    wd = cfg["workdir"]
    os.makedirs(wd, exist_ok=True)
    if kind == "wand":
        from runtime import Runtime
        rt = Runtime()
        rt.bootstrap(workdir=wd)
        rt.sim_state.set_own_mac(cfg["mac"])
        rt.load_game(cfg["src"])
        try:
            import game_tags
            exits = set(game_tags.exit_tags_excluding(cfg["slug"]))
        except Exception:
            exits = set()
        cmds = rt.get_commands() or sorted(getattr(rt._game_mod, "GAME_COMMANDS", ()))
        cards = [c for c in cmds if c not in exits and c != "stop"]
        rt.sim_state.set_print_callback(lambda text: emit("print", text=str(text)))
        rt.sim_state.set_error_callback(lambda text: emit("error", text=str(text)))
        return rt, rt.sim_state, cards
    if kind == "icon":
        from icon_host import IconHost
        h = IconHost()
    else:
        from companion_host import CompanionHost
        h = CompanionHost()
    h.set_print_callback(lambda text: emit("print", text=str(text)))
    h.bootstrap(workdir=wd, mac=cfg["mac"])
    h.set_game(cfg["slug"], cfg["src"])
    if kind == "icon" and cfg.get("icons"):
        h.set_icons(cfg["slug"], cfg["icons"])
    if kind == "splat":
        import splat_hub
        splat_hub.set_write_callback(
            lambda mac, op, args: emit("splat", op=op, args=json.loads(args)))
        # A "hold" after the noteOn of a note the driver holds while the Splat
        # is pressed: room.py allows it until the release.
        import splat_api
        real_note = splat_api.SplatAPI.note

        def note(self, name, hold=False):
            ok = real_note(self, name, hold)
            if ok and self._held:
                emit("splat", op="hold", args=[])
            return ok
        splat_api.SplatAPI.note = note
    return h, h.sim_state, []


def main():
    cfg = json.loads(sys.argv[1])
    kind = cfg["kind"]
    dev, sim_state, cards = _bootstrap(cfg)
    sim_state.set_radio_tx(
        lambda s, d, p: (emit("tx", dst=_mac_str(d), p=p), 1)[1])

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    go = loop.create_future()

    def handle(m):
        c = m.get("cmd")
        if c == "go":
            if not go.done():
                go.set_result(m)
        elif c == "rx":
            sim_state.deliver_enow(m["src"], bytes.fromhex(m["p"]))
        elif c == "tap":
            sim_state.tap_nfc(m["card"], uid=m.get("uid"), dwell_ms=m.get("dwell", 600))
        elif c == "button":
            sim_state.set_button(bool(m.get("down")))
        elif c in ("press", "release"):
            import splat_hub
            getattr(splat_hub, c)(dev.splat_mac)
        elif c == "quit":
            _OUT.flush()
            os._exit(0)

    def reader():
        for line in sys.stdin:
            line = line.strip()
            if line:
                loop.call_soon_threadsafe(handle, json.loads(line))
        loop.call_soon_threadsafe(handle, {"cmd": "quit"})

    threading.Thread(target=reader, daemon=True).start()

    async def run():
        global _anchored
        emit("ready", cards=cards)
        m = await go
        import time_patch
        time_patch.set_time_scale(m["scale"])
        time_patch._ANCHOR = (float(m["t0"]), 0.0, float(m["scale"]))
        _anchored = True
        await dev.start()
        last = None
        while True:
            on = dev.is_running() if kind == "wand" else dev.running_game is not None
            if on != last:
                emit("run", on=on)
                last = on
            if kind != "wand" and not dev.is_running():
                emit("error", text="device loop stopped")
                return
            await asyncio.sleep(0.004)

    try:
        loop.run_until_complete(run())
    except Exception as e:
        emit("error", text="%s: %s" % (type(e).__name__, e))
    _OUT.flush()
    _rt.sleep(0.2)


if __name__ == "__main__":
    main()
