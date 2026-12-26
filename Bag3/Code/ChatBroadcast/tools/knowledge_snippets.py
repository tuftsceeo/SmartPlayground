"""
Run every ```python block in the knowledge that the chat model is sent.

Usage: python3 knowledge_snippets.py FILE.md ... (tools/knowledge_snippets_test.mjs
passes the files). Exit 1 when a block fails.

A block with a play() body is a whole game: it is run with taps, presses and
messages until "stop". Any other block runs as part of a game loop: what comes
before a line holding only "..." once, the rest once per message. A block that
is only `def play(...):` is compiled with a pass body. Devices are fakes that
accept only the methods and arguments the real source files define, so an
invented call, a missing import or a name that is never set fails here.
"""
import ast
import importlib.util
import os
import re
import sys
import types

CODE = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
WAND = os.path.join(CODE, "Wand Module/lib")
DISP = os.path.join(CODE, "Stations/IconDisplay")
SPLAT = os.path.join(CODE, "SplatCompanions/lib")
RUN_MS = 20000          # fake time one block may use before "stop" arrives
MAX_POLLS = 5000


class Clock:
    now = 60000


def source_class(path, name, returns, base=object):
    """A class with `name`'s methods and arguments; each returns returns.get(method)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    ns = {}
    for fn in cls.body:
        if not isinstance(fn, ast.FunctionDef) or fn.name == "__init__":
            continue
        a = fn.args
        a.defaults = [ast.Constant(None) for _ in a.defaults]
        a.kw_defaults = [d and ast.Constant(None) for d in a.kw_defaults]
        for arg in a.args + a.kwonlyargs:
            arg.annotation = None
        lam = ast.Expression(ast.Lambda(args=a, body=ast.Constant(None)))
        shape = eval(compile(ast.fix_missing_locations(lam), path, "eval"))

        def method(self, *args, _shape=shape, _name=fn.name, **kw):
            _shape(self, *args, **kw)
            r = returns.get(_name)
            return r(self, *args, **kw) if callable(r) else r
        prop = any(isinstance(d, ast.Name) and d.id == "property" for d in fn.decorator_list)
        ns[fn.name] = property(method) if prop else method
    return type(name, (base,), ns)


def constants(path):
    """Module-level names of a file and the simple values among them."""
    out = {}
    for n in ast.parse(open(path, encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
            try:
                out[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                out[n.targets[0].id] = n.targets[0].id
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out[n.name] = lambda *a, **k: None
    return out


def module(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name] = m
    return m


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


class Pin:
    IN, OUT, PULL_UP = 0, 1, 2

    def __init__(self, pin, mode=0, pull=None, value=1):
        self.v, self.out, self.reads = value, mode == 1, 0

    def value(self, v=None):
        if v is not None:
            self.v = v
        elif not self.out:                  # a button, pressed now and then
            self.reads += 1
            return int(self.reads % 7 != 3)
        return self.v


def setup_modules(display):
    """What a game on this device may import, and nothing else of ours."""
    for n in ("leds", "nfc_reader", "game_tags", "display_tags", "icon_store", "shapes", "draw16",
              "chart16", "icon_matrix", "espnow_manager", "signals", "actions"):
        sys.modules.pop(n, None)

    def ticks_ms():
        Clock.now += 1
        return Clock.now

    def sleep_ms(ms):
        Clock.now += int(ms)
    module("time", ticks_ms=ticks_ms, sleep_ms=sleep_ms, sleep=lambda s: sleep_ms(s * 1000),
           ticks_diff=lambda a, b: a - b, ticks_add=lambda a, b: a + b)
    module("machine", Pin=Pin, unique_id=lambda: b"\x01\x02\x03\x04\x05\x08")
    module("espnow_manager", get_unique_id=lambda: b"\x01\x02\x03\x04\x05\x08")

    class NfcReader:
        def __init__(self, nfc, commands, prefixes=()):
            self.tags = sorted(commands)
            self.left = [t for t in self.tags if t not in EXIT] * 2

        def read_command(self, timeout=250, on_detect=None, on_progress=None, on_complete=None):
            sleep_ms(timeout)
            return (self.left.pop(), "04a1") if self.left else (None, None)
    module("nfc_reader", NfcReader=NfcReader)
    if not display:
        module("leds", **constants(os.path.join(WAND, "leds.py")))
        module("signals", **constants(os.path.join(WAND, "signals.py")))
        EXIT = load("game_tags", os.path.join(WAND, "game_tags.py")).EXIT_TAGS
        return NfcReader
    EXIT = load("display_tags", os.path.join(DISP, "lib/display_tags.py")).EXIT_TAGS
    module("icon_matrix", W=16, H=16, N=256, MAX_INTENSITY=0.5)

    store = load("icon_store", os.path.join(DISP, "icon_store.py"))

    def read_icon(name, into=None):
        if not os.path.exists(os.path.join(DISP, "icons", name + ".py")):
            raise OSError("no icon " + name)
        return into
    store.read_icon = read_icon
    load("shapes", os.path.join(DISP, "lib/shapes.py"))
    load("draw16", os.path.join(DISP, "lib/draw16.py"))
    load("chart16", os.path.join(DISP, "lib/chart16.py"))
    return NfcReader


SENDERS = ({"from": "caller", "for": "players"}, {"from": "<device>"}, {"from": "wand"}, {"from": "icon"},
           {"from": "splat"}, {})


def messages(types_):
    """(msg_type, data, mac) a game may meet: its own types from several senders, and odd ones."""
    out = [(None, None, None), ("raw", b"hello", "aa"), ("raw", ["x"], "aa"), ("raw", {"type": "other"}, "aa")]
    for t in types_:
        for extra in SENDERS:
            for src in (None, 3, 0xFFFFFF):
                for e in ("here", "go", "goal"):
                    d = dict(extra, type=t, e=e, team="green", n=7)
                    if src:
                        d["src"] = src
                    out.append(("raw", d, "bb"))
    return out


class Enow:
    def __init__(self, types_):
        self.queue, self.sent, self.polls, self.t0 = messages(types_), [], 0, Clock.now
        self.stopped = False

    def poll(self):
        self.polls += 1
        if self.stopped:
            raise AssertionError("play() went on after stop")
        if self.polls > MAX_POLLS or Clock.now - self.t0 > RUN_MS:
            self.stopped = True
            return ("stop", ["stop"], "cc")
        return self.queue.pop(0) if self.queue else (None, None, None)

    def broadcast(self, data):
        assert isinstance(data, (dict, list)), "broadcast takes a dict or list"
        self.sent.append(data)
        return True


def devices(display):
    reader_cls = setup_modules(display)
    if display:
        def draw(self, src, *a):
            assert len(src) == 768
        panel_cls = source_class(os.path.join(DISP, "icon_matrix.py"), "Matrix", {"draw_bytes": draw})
        panel = panel_cls()
        panel.src = bytearray(768)
        return {"panel": panel, "leds": panel, "reader_cls": reader_cls}
    leds = source_class(os.path.join(WAND, "leds.py"), "Leds", {})()
    buz = source_class(os.path.join(WAND, "buzzer.py"), "Buzzer", {})()
    presses = [("press", 0)] * 3

    class Accel:
        def read(self):
            Clock.now += 1
            if Clock.now % 5 == 0:
                raise OSError("sensor")
            return (0.1, 0.2, 1.0)
    unit = source_class(os.path.join(SPLAT, "splat_api.py"), "SplatAPI", {})()
    splats = source_class(os.path.join(SPLAT, "splat_api.py"), "SplatGroup",
                          {"unit": unit, "poll": lambda self, *a: presses.pop() if presses else None})()
    return {"leds": leds, "buz": buz, "accel": Accel(), "splats": splats, "reader_cls": reader_cls}


def run_block(code, display):
    tree = ast.parse(code)
    types_ = sorted(set(re.findall(r'"type"\)?\s*(?::|==)\s*"([^"]+)"', code))) or ["your_game"]
    dev = devices(display)
    enow = Enow(types_)
    play = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "play"), None)
    if play:
        ns = {"__name__": "game"}
        exec(compile(tree, "snippet", "exec"), ns)
        args = {"nfc": dev["reader_cls"](None, {"stop"}) if display and len(play.args.args) == 3 else object(),
                "enow": enow, "i2c": object(), "batt": None, "buz": None, "accel": None}
        args.update({k: v for k, v in dev.items() if k != "reader_cls"})
        ns["play"](*[args[a.arg] for a in play.args.args])
        assert enow.stopped, "play() returned before stop"
        return
    # Part of a loop. Names a game made from the page's template already has.
    ns = dict(sys.modules["leds"].__dict__ if not display else {}, enow=enow, time=sys.modules["time"],
              Pin=Pin, buz=dev.get("buz"), leds=dev["leds"], panel=dev.get("panel"), frame=0,
              me=0x040509, score=7, green=2, blue=3)
    parts = re.split(r"^\.\.\.\s*$", code, maxsplit=1, flags=re.M)
    if len(parts) == 2:
        exec(compile(parts[0], "setup", "exec"), ns)
    loop = compile(parts[-1], "loop", "exec")
    for i, (mt, data, mac) in enumerate(messages(types_) if len(parts) == 2 else [(None, None, None)]):
        Clock.now += 300
        ns.update(msg_type=mt, data=data, mac=mac, cmd=("caller", "player", None)[i % 3])
        exec(loop, ns)


def main(paths):
    failed = count = 0
    for path in paths:
        text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
        display = path.endswith("icon_display.md")
        for m in re.finditer(r"^( *)```python\n(.*?)^\1```", text, re.M | re.S):
            count += 1
            line = text[:m.start()].count("\n") + 1
            code = re.sub("^" + m.group(1), "", m.group(2), flags=re.M)
            if re.fullmatch(r"def play\([^)]*\):\s*", code):
                compile(code + "    pass\n", "signature", "exec")
                code = None
            name = "%s:%d" % (os.path.basename(path), line)
            try:
                if code:
                    run_block(code, display)
                print("ok   " + name)
            except Exception as e:
                failed += 1
                print("FAIL %s: %s: %s" % (name, type(e).__name__, e))
    print("%d blocks, %d failed" % (count, failed))
    return 1 if failed or not count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
