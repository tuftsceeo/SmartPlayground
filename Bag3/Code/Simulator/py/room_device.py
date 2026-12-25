"""
One device of a room test (py/room.py), in its own process.

The wand runtime, icon host and companion host each keep their state in
module globals (sim_state, the shims, the vendored libraries), so a room
runs one device per process, as the browser runs one Pyodide per device.

    python3 room_device.py '<json config>'

Config: kind ("wand" | "icon" | "splat"), mac, slug, src (the game file's
text), icons ({name: icon file text}, icon only), workdir, seed, holder (the
play() variable that is true while a wand holds the one thing, or null).

Talks JSON lines: commands on stdin, events on stdout (anything the game
prints to stdout goes to stderr). Event times "t" are virtual ms on the
room clock.

The clock is virtual: the device runs up to the time room.py allows
("to"), answers "done", and waits. No real time passes in a sleep, so the
same seed gives the same run however busy the computer is.

"done" says when the device next has something to do (null: never), so
room.py can leave it alone until then.

Commands:  go {at} | at {ms} | to {ms} | rx {src, p} | tap {card, uid, dwell}
           | button {down} | press | release | quit
Events:    ready {cards} | done {next} | run {on} | tx {dst, p} | splat {op, args}
           | frame {p, k} (icon only) | hold {on} (with holder) | print {text} | error {text}
"""

import asyncio
import json
import os
import random
import selectors
import sys

_PY_DIR = os.path.dirname(os.path.abspath(__file__))
if _PY_DIR not in sys.path:
    sys.path.insert(0, _PY_DIR)

_OUT = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.stdout = sys.stderr

TICK_READ_S = 0.00001     # each clock read takes this long, so a wait that only reads ticks ends
SLEEP_EXTRA_S = 0.003     # sleeps run over by up to this (loop work on a board)


class VirtualLoop(asyncio.SelectorEventLoop):
    """An event loop on the room's clock: waiting moves the clock instead of
    taking time, and at the limit room.py set, it asks for more."""

    def __init__(self, seed):
        self.now = 0.0        # s
        self.limit = 0.0
        self.rng = random.Random(seed)
        self.at_limit = None  # called with nothing left to do before the limit
        loop = self

        class Waiter(selectors.SelectSelector):
            def select(self, timeout=None):
                if timeout is not None and timeout <= 0:
                    return []
                if timeout is not None and loop.now + timeout <= loop.limit:
                    loop.now += timeout
                else:
                    wake = None if timeout is None else loop.now + timeout
                    loop.now = max(loop.now, loop.limit)
                    loop.at_limit(wake)
                return []
        super().__init__(Waiter())

    def time(self):
        return self.now

    def call_later(self, delay, callback, *args, context=None):
        if delay > 0:
            delay += self.rng.uniform(0, SLEEP_EXTRA_S)
        return super().call_later(delay, callback, *args, context=context)

    def ticks(self):
        self.now += TICK_READ_S
        return self.now * 1000


_loop = None


def _now():
    return 0 if _loop is None else int(_loop.now * 1000)


def emit(ev, **kw):
    kw["ev"] = ev
    kw["t"] = _now()
    _OUT.write(json.dumps(kw) + "\n")
    if ev in ("ready", "done"):
        _OUT.flush()


def _mac_str(m):
    if isinstance(m, (bytes, bytearray)):
        return ":".join("%02x" % b for b in m)
    return str(m)


def _play_var(name):
    """The value of a variable of the running play(), None when not running."""
    for task in asyncio.all_tasks(_loop):
        c = task.get_coro()
        while c is not None:
            f = getattr(c, "cr_frame", None)
            if f is not None and f.f_code.co_name == "play" and name in f.f_locals:
                return f.f_locals[name]
            c = getattr(c, "cr_await", None)
    return None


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
    if kind == "icon":
        h.set_frame_callback(lambda p, k: emit("frame", p=p, k=k))
    if kind == "splat":
        import splat_hub
        splat_hub.set_write_callback(
            lambda mac, op, args: emit("splat", op=op, args=json.loads(args)))
    return h, h.sim_state, []


def main():
    global _loop
    cfg = json.loads(sys.argv[1])
    kind = cfg["kind"]
    dev, sim_state, cards = _bootstrap(cfg)
    sim_state.set_radio_tx(
        lambda s, d, p: (emit("tx", dst=_mac_str(d), p=p), 1)[1])
    emit("ready", cards=cards)

    def command():
        line = sys.stdin.readline()
        return json.loads(line) if line else {"cmd": "quit"}

    m = command()
    if m["cmd"] != "go":
        os._exit(0)
    import time_patch
    loop = _loop = VirtualLoop("%s/%s" % (cfg.get("seed", 0), cfg["mac"]))
    random.seed("%s/%s/game" % (cfg.get("seed", 0), cfg["mac"]))
    loop.now = loop.limit = m["at"] / 1000
    asyncio.set_event_loop(loop)
    time_patch.set_time_scale(1.0)
    time_patch.set_clock_source(loop.ticks)
    last = [None]
    held = [False]

    def handle(m):
        c = m["cmd"]
        if c == "rx":
            sim_state.deliver_enow(m["src"], bytes.fromhex(m["p"]))
        elif c == "tap":
            sim_state.tap_nfc(m["card"], uid=m.get("uid"), dwell_ms=m.get("dwell", 600))
        elif c == "button":
            sim_state.set_button(bool(m.get("down")))
        elif c in ("press", "release"):
            import splat_hub
            getattr(splat_hub, c)(dev.splat_mac)

    def at_limit(wake):
        on = dev.is_running() if kind == "wand" else dev.running_game is not None
        if on != last[0]:
            emit("run", on=on)
            last[0] = on
        if cfg.get("holder"):
            has = bool(_play_var(cfg["holder"]))
            if has != held[0]:
                emit("hold", on=has)
                held[0] = has
        emit("done", next=None if wake is None else wake * 1000)
        while True:
            m = command()
            if m["cmd"] == "quit":
                os._exit(0)
            if m["cmd"] == "at":          # idle until now
                loop.now = max(loop.now, m["ms"] / 1000)
                continue
            if m["cmd"] == "to":
                loop.limit = m["ms"] / 1000
                return
            loop.call_soon(handle, m)

    loop.at_limit = at_limit

    async def run():
        await dev.start()
        while kind == "wand" or dev.is_running():
            await asyncio.sleep(0.5)
        emit("error", text="device loop stopped")
        await loop.create_future()

    try:
        loop.run_until_complete(run())
    except Exception as e:
        emit("error", text="%s: %s" % (type(e).__name__, e))
        emit("done", next=None)


if __name__ == "__main__":
    main()
