"""
Room test: run one game as many wands, icon displays and Splat companions
on one fake ESP-NOW radio, and check the rules every game must keep
(docs_and_design/2026-12-demo/2026-12-04-fix-plan.md, "The rules").

    python3 room.py GAME [--wands N] [--displays N] [--splats N] [--run-ms MS]

GAME is a game folder (<slug>.py, <slug>_icon.py, <slug>_splat.py), one
game file, a saved chat reply (.txt / .md with [DEVICE: ...] blocks), or
builtin:NAME (a wand built-in from vendor/games, with vendor/display/games'
file of the same name if there is one).

Each device is its own process (py/room_device.py) running the Simulator's
wand runtime, icon host or companion host; this process is the radio and
the clock. Every board reports the same machine.unique_id(), as ESP32-C6
boards do; the radio address (get_unique_id) differs, ending in a multiple
of 4 like a real ESP32 MAC.

What happens: wands start the game at once; displays and companions get
start_game from a controller. Wands are tapped with each of the game's own
cards in turn and have their buttons pressed and held; Splats are pressed.
At --run-ms the controller broadcasts stop.

Rules (requirements only, never colours, pictures or timings within the
limits):
  game errors    no device's game crashes or fails to start
  one decider    of 2 or more copies of a file, only one decides at a
                 time: after 3 s, no two copies send decisions within
                 750 ms of each other (a device in charge repeats its
                 state about once a second, so two in charge always do).
                 A decision is any message except presence (e "here" /
                 "seen", a type ending "hello"), reports (sent during or within 600 ms after an
                 input to that device) and later repeats of a report (a
                 message the device first sent during an input)
  notes off      every Splat noteOn has its noteOff within 1 s; a held note
                 (note(name, hold=True)) within 1 s of the Splat's release
  notes play     no soundOff or allTasksOff (both mute later notes)
  splat lit      each Splat is lit within 2 s of its game starting
  exits on stop  every device's game ends within 1 s of stop
  send checks    ChatBroadcast's send-time checks (js/upload.js
                 validateGameCode and gameFilesProblems), when node is
                 installed; not run on built-ins, which are never sent

Exit code 0 when every rule passed, 1 otherwise.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

PY_DIR = os.path.dirname(os.path.abspath(__file__))
SIM_ROOT = os.path.dirname(PY_DIR)
CODE = os.path.dirname(SIM_ROOT)
ICONS = os.path.join(CODE, "Stations", "IconDisplay", "icons")
UPLOAD_JS = os.path.join(CODE, "ChatBroadcast", "js", "upload.js")

CONTROLLER = "02:00:00:00:00:01"
BROADCAST = "ff:ff:ff:ff:ff:ff"
ROLES = ("wand", "icon", "splat")
PRESENCE = ("here", "seen")

DECIDE_AFTER_MS = 3000
REPORT_MS = 600
TOGETHER_MS = 750
NOTE_OFF_MS = 1000
LIT_MS = 2000
EXIT_MS = 1000


# ── Loading a game ──────────────────────────────────────────────────

def _slug(text):
    s = re.sub(r"[^a-z0-9_]+", "_", text.lower()).strip("_")
    return s or "game"


def role_of(name, src):
    if name.endswith("_icon.py"):
        return "icon"
    if name.endswith("_splat.py") or re.search(r"^SPLATS_LOCAL\s*=\s*1", src, re.M):
        return "splat"
    if re.search(r"def\s+play\s*\(\s*nfc\s*,\s*panel\s*,\s*enow", src):
        return "icon"
    return "wand"


def parse_reply(text):
    """{role: code} from a chat reply, as ChatBroadcast's extractCodeBlocks
    reads it: a block belongs to the last [DEVICE: x] marker before it,
    wand when there is none."""
    files, role = {}, "wand"
    parts = text.split("```")
    for i, part in enumerate(parts):
        if i % 2 == 0:
            marks = re.findall(r"\[DEVICE:\s*([a-z_]+)\s*\]", part, re.I)
            if marks:
                role = marks[-1].lower()
            continue
        lines = part.split("\n")
        code = "\n".join(lines[1:]) if lines and re.match(r"^\s*[a-z]*\s*$", lines[0]) else part
        if code.strip() and role in ROLES:
            files[role] = code.strip() + "\n"
    return files


def _guess_slug(files, fallback):
    for code in files.values():
        m = re.search(r"exit_tags_excluding\(\s*[\"']([a-z0-9_]+)[\"']", code)
        if m:
            return m.group(1)
    for code in files.values():
        m = re.search(r"[\"']type[\"']\s*:\s*[\"']([a-z0-9_]+)[\"']", code)
        if m:
            return m.group(1)
    return _slug(fallback)


def load_game(spec):
    """(name, slug, {role: code}, {role: extra icon dir}, builtin)."""
    icon_dirs = {}
    if spec.startswith("builtin:"):
        name = spec.split(":", 1)[1]
        files = {}
        with open(os.path.join(SIM_ROOT, "vendor", "games", name + ".py")) as f:
            files["wand"] = f.read()
        disp = os.path.join(SIM_ROOT, "vendor", "display", "games", name + ".py")
        if os.path.isfile(disp):
            with open(disp) as f:
                files["icon"] = f.read()
            d = os.path.join(SIM_ROOT, "vendor", "display", "games", name + "_icons")
            if os.path.isdir(d):
                icon_dirs["icon"] = d
        return spec, name, files, icon_dirs, True
    if os.path.isdir(spec):
        files = {}
        for fn in sorted(os.listdir(spec)):
            if fn.endswith(".py"):
                with open(os.path.join(spec, fn)) as f:
                    src = f.read()
                files[role_of(fn, src)] = src
        d = [x for x in os.listdir(spec) if x.endswith("_icons")]
        if d:
            icon_dirs["icon"] = os.path.join(spec, d[0])
        base = os.path.basename(os.path.normpath(spec))
        return base, _guess_slug(files, base), files, icon_dirs, False
    with open(spec) as f:
        text = f.read()
    stem = os.path.splitext(os.path.basename(spec))[0]
    if spec.endswith(".py"):
        files = {role_of(os.path.basename(spec), text): text}
    else:
        files = parse_reply(text)
    return stem, _guess_slug(files, stem), files, icon_dirs, False


def icons_for(src, extra_dir=None):
    """Icon files the display game names: every quoted name with a file in
    IconDisplay/icons, plus the game's own <slug>_icons folder."""
    out = {}
    for d in (ICONS, extra_dir):
        if not d or not os.path.isdir(d):
            continue
        have = {fn[:-3] for fn in os.listdir(d) if fn.endswith(".py")}
        names = have if d == extra_dir else set(re.findall(r"[\"']([a-z0-9_]+)[\"']", src)) & have
        for n in names:
            with open(os.path.join(d, n + ".py")) as f:
                out[n] = f.read()
    return out


# ── The room ────────────────────────────────────────────────────────

class Device:
    def __init__(self, idx, kind, mac, copy):
        self.idx, self.kind, self.mac, self.copy = idx, kind, mac.lower(), copy
        self.proc = None
        self.wlock = threading.Lock()
        self.ready = threading.Event()
        self.cards = []
        self.inputs = []          # (start, end) virtual ms
        self.presses = []         # [down, up] virtual ms, a Splat's button
        self.started_at = None    # first run on
        self.ended_at = None      # first run off after start

    @property
    def label(self):
        return "%s%d" % (self.kind, self.copy)

    def send(self, msg):
        line = json.dumps(msg) + "\n"
        with self.wlock:
            try:
                self.proc.stdin.write(line)
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError):
                pass


def macs(kind, n):
    base = {"wand": (0x80, 0x10, 0x04), "icon": (0x80, 0x20, 0x30), "splat": (0x8F, 0xE6, 0x20)}[kind]
    return ["b4:3a:45:%02x:%02x:%02x" % (base[0], base[1], base[2] + 4 * i) for i in range(n)]


class Room:
    def __init__(self, slug, files, counts, icon_dirs=None, scale=4.0, run_ms=20000):
        self.slug, self.files, self.scale, self.run_ms = slug, files, scale, run_ms
        self.icon_dirs = icon_dirs or {}
        self.devices = []
        self.events = []          # (dev idx, event dict)
        self.lock = threading.Lock()
        self.t0 = None
        self.stop_at = None
        for kind in ROLES:
            if kind not in files:
                continue
            for i, mac in enumerate(macs(kind, counts.get(kind, 0))):
                self.devices.append(Device(len(self.devices), kind, mac, i))

    def now(self):
        return (time.monotonic() - self.t0) * 1000 * self.scale

    def _reader(self, dev):
        for line in dev.proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            kind = ev.get("ev")
            if kind == "ready":
                dev.cards = ev.get("cards", [])
                dev.ready.set()
                continue
            with self.lock:
                self.events.append((dev.idx, ev))
                if kind == "run":
                    if ev["on"] and dev.started_at is None:
                        dev.started_at = ev["t"]
                    elif not ev["on"] and dev.started_at is not None and dev.ended_at is None:
                        dev.ended_at = ev["t"]
            if kind == "tx":
                dst = ev["dst"].lower()
                for other in self.devices:
                    if other is not dev and (dst == BROADCAST or dst == other.mac):
                        other.send({"cmd": "rx", "src": dev.mac, "p": ev["p"]})
        dev.ready.set()

    def _spawn(self, workroot):
        for dev in self.devices:
            cfg = {"kind": dev.kind, "mac": dev.mac, "slug": self.slug,
                   "src": self.files[dev.kind],
                   "workdir": os.path.join(workroot, dev.label)}
            if dev.kind == "icon":
                cfg["icons"] = icons_for(self.files["icon"], self.icon_dirs.get("icon"))
            dev.proc = subprocess.Popen(
                [sys.executable, os.path.join(PY_DIR, "room_device.py"), json.dumps(cfg)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1)
            threading.Thread(target=self._reader, args=(dev,), daemon=True).start()

    def _controller(self, dev, msg):
        dev.send({"cmd": "rx", "src": CONTROLLER, "p": json.dumps(msg).encode().hex()})

    def _schedule(self):
        """(virtual ms, fn) inputs over the run."""
        acts = []
        end = self.run_ms - 2000
        wands = [d for d in self.devices if d.kind == "wand"]
        splats = [d for d in self.devices if d.kind == "splat"]
        for d in self.devices:
            if d.kind != "wand":
                acts.append((200, lambda d=d: self._controller(d, {"type": "start_game", "name": self.slug})))
        for w in wands:
            t, k, hold = 1500 + 300 * w.copy, 0, False
            while t < end:
                if w.cards and k % 2 == 0:
                    card = w.cards[(k // 2 + w.copy) % len(w.cards)]
                    acts.append((t, lambda w=w, c=card, t=t: self._tap(w, c, t)))
                else:
                    ms = 1500 if hold else 200
                    hold = not hold
                    acts.append((t, lambda w=w, t=t, ms=ms: self._button(w, True, t, ms)))
                    acts.append((t + ms, lambda w=w: self._button(w, False)))
                k += 1
                t += 1800
        for s in splats:
            t, k = 1200 + 350 * s.copy, 0
            while t < end:
                ms = 1500 if k % 3 == 1 else 300      # every third press is a hold
                acts.append((t, lambda s=s, t=t, ms=ms: self._press(s, True, t, ms)))
                acts.append((t + ms, lambda s=s: self._press(s, False)))
                k += 1
                t += 1400 + ms
        return sorted(acts, key=lambda a: a[0])

    def _tap(self, w, card, t):
        w.inputs.append((t, t + 600 + REPORT_MS))
        w.send({"cmd": "tap", "card": card, "uid": "%s-%s-%d" % (w.label, card, t), "dwell": 600})

    def _button(self, w, down, t=None, ms=0):
        if down:
            w.inputs.append((t, t + ms + REPORT_MS))
        w.send({"cmd": "button", "down": down})

    def _press(self, s, down, t=None, ms=0):
        if down:
            s.inputs.append((t, t + ms + REPORT_MS))
            s.presses.append((t, t + ms))
        s.send({"cmd": "press" if down else "release"})

    def run(self):
        workroot = tempfile.mkdtemp(prefix="room_")
        try:
            self._spawn(workroot)
            deadline = time.monotonic() + 120
            for d in self.devices:
                d.ready.wait(max(0.1, deadline - time.monotonic()))
            self.t0 = time.monotonic()
            for d in self.devices:
                d.send({"cmd": "go", "t0": self.t0, "scale": self.scale})
            for at, fn in self._schedule():
                self._sleep_until(at)
                fn()
            self._sleep_until(self.run_ms)
            self.stop_at = self.now()
            for d in self.devices:
                self._controller(d, {"type": "stop"})
            limit = self.run_ms + EXIT_MS + 2000
            while self.now() < limit and any(
                    d.started_at is not None and d.ended_at is None for d in self.devices):
                time.sleep(0.01)
            time.sleep(0.05)
        finally:
            for d in self.devices:
                if d.proc:
                    d.send({"cmd": "quit"})
            for d in self.devices:
                if d.proc:
                    try:
                        d.proc.wait(5)
                    except subprocess.TimeoutExpired:
                        d.proc.kill()
            shutil.rmtree(workroot, ignore_errors=True)
        return self

    def _sleep_until(self, at):
        while True:
            left = (at - self.now()) / 1000 / self.scale
            if left <= 0:
                return
            time.sleep(min(left, 0.01))

    # ── Rules ───────────────────────────────────────────────────────

    def evs(self, kind=None):
        with self.lock:
            return [(self.devices[i], e) for i, e in self.events if kind is None or e["ev"] == kind]

    def rule_errors(self):
        bad = []
        for d, e in self.evs():
            text = e.get("text", "")
            if e["ev"] == "error" or (e["ev"] == "print" and ("Traceback" in text or "[FAIL]" in text)):
                bad.append("%s: %s" % (d.label, text.strip().splitlines()[-1] if text.strip() else text))
        for d in self.devices:
            if d.started_at is None:
                bad.append("%s: game never started" % d.label)
        return sorted(set(bad))

    def rule_one_decider(self):
        bad = []
        for kind in ROLES:
            copies = [d for d in self.devices if d.kind == kind]
            if len(copies) < 2:
                continue
            decisions = []        # (t, device label, what)
            first = {}            # (device label, payload) -> first sent during an input
            for d, e in sorted(self.evs("tx"), key=lambda x: x[1]["t"]):
                if d.kind != kind:
                    continue
                payload = bytes.fromhex(e["p"])
                if any(a <= e["t"] <= b for a, b in d.inputs):
                    first.setdefault((d.label, payload), True)
                    continue
                if first.setdefault((d.label, payload), False):
                    continue      # a repeat of this device's own report
                if e["t"] < DECIDE_AFTER_MS or (self.stop_at and e["t"] >= self.stop_at):
                    continue
                try:
                    msg = json.loads(payload)
                except ValueError:
                    msg = None
                if isinstance(msg, dict):
                    if msg.get("e") in PRESENCE or str(msg.get("type", "")).endswith("hello"):
                        continue
                    what = "%s/%s" % (msg.get("type"), msg.get("e", msg.get("from", "")))
                else:
                    what = "bytes %r" % payload[:8]
                decisions.append((e["t"], d.label, what))
            clash = None
            for i, (t, who, what) in enumerate(decisions):
                for t2, who2, what2 in decisions[i + 1:]:
                    if t2 - t >= TOGETHER_MS:
                        break
                    if who2 != who:
                        clash = (t, who, what, t2, who2, what2)
                        break
                if clash:
                    break
            if clash:
                senders = sorted({w for _t, w, _x in decisions})
                bad.append("%s %s at %d ms and %s %s at %d ms (copies deciding: %s)" % (
                    clash[1], clash[2], clash[0], clash[4], clash[5], clash[3], ", ".join(senders)))
        return bad

    def _writes(self):
        out = {}
        for d, e in self.evs("splat"):
            out.setdefault(d.label, []).append(e)
        return out

    def rule_notes_off(self):
        bad = []
        presses = {d.label: d.presses for d in self.devices}
        for label, ws in sorted(self._writes().items()):
            for i, w in enumerate(ws):
                if w["op"] != "noteOn":
                    continue
                limit = w["t"] + NOTE_OFF_MS
                if i + 1 < len(ws) and ws[i + 1]["op"] == "hold":
                    limit = max([limit] + [up + NOTE_OFF_MS for down, up in presses[label] if down <= w["t"]])
                off = [x for x in ws[i + 1:] if x["op"] == "noteOff" and x["args"] == w["args"]]
                if not off or off[0]["t"] > limit:
                    late = "never" if not off else "after %d ms" % (off[0]["t"] - w["t"])
                    bad.append("%s: noteOn %s at %d ms, noteOff %s" % (label, w["args"], w["t"], late))
        return bad

    def rule_notes_play(self):
        return ["%s: %s at %d ms" % (label, w["op"], w["t"])
                for label, ws in sorted(self._writes().items())
                for w in ws if w["op"] in ("soundOff", "tasksOff")]

    def rule_splat_lit(self):
        bad = []
        writes = self._writes()
        for d in self.devices:
            if d.kind != "splat" or d.started_at is None:
                continue
            lit = None
            for w in writes.get(d.label, []):
                if w["t"] < d.started_at:
                    continue
                a = w["args"]
                rgb = a[:3] if w["op"] == "leds" else a[1:4] if w["op"] == "ledsIdx" else ()
                if any(rgb):
                    lit = w["t"]
                    break
            if lit is None or lit - d.started_at > LIT_MS:
                bad.append("%s: %s" % (d.label, "never lit" if lit is None
                                       else "first lit %d ms after start" % (lit - d.started_at)))
        return bad

    def rule_exits(self):
        bad = []
        for d in self.devices:
            if d.started_at is None:
                continue
            if d.ended_at is not None and d.ended_at < self.stop_at:
                continue      # ended by itself before stop; not this rule
            if d.ended_at is None or d.ended_at - self.stop_at > EXIT_MS:
                bad.append("%s: %s" % (d.label, "still running" if d.ended_at is None
                                       else "ended %d ms after stop" % (d.ended_at - self.stop_at)))
        return bad

    def early_exits(self):
        return ["%s ended by itself at %d ms" % (d.label, d.ended_at) for d in self.devices
                if d.ended_at is not None and self.stop_at and d.ended_at < self.stop_at]


def send_checks(files):
    """ChatBroadcast's send-time checks over the game's files, via node.
    None when node or upload.js is missing."""
    node = shutil.which("node")
    if not node or not os.path.isfile(UPLOAD_JS):
        return None
    script = (
        "import { readFileSync } from 'node:fs';"
        "const m = await import(process.argv[1]);"
        "const files = JSON.parse(readFileSync(0, 'utf8'));"
        "const out = [];"
        "for (const [role, code] of Object.entries(files)) {"
        "  const [ok, err] = m.validateGameCode(code, role);"
        "  if (!ok) out.push('[' + role + '] ' + err.replace(/\\n/g, ' '));"
        "}"
        "if (m.gameFilesProblems) out.push(...m.gameFilesProblems(files));"
        "console.log(JSON.stringify(out));")
    r = subprocess.run([node, "--input-type=module", "-e", script, "file://" + UPLOAD_JS],
                       input=json.dumps(files), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return ["node failed: %s" % r.stderr.strip().splitlines()[-1:]]
    return json.loads(r.stdout)


RULES = (
    ("game errors", "rule_errors"),
    ("one decider", "rule_one_decider"),
    ("notes off", "rule_notes_off"),
    ("notes play", "rule_notes_play"),
    ("splat lit", "rule_splat_lit"),
    ("exits on stop", "rule_exits"),
)


def check(room, files=None, builtin=False):
    """[(rule, problems or None when not applicable)] for a finished room."""
    kinds = {d.kind for d in room.devices}
    out = []
    for name, meth in RULES:
        if name in ("notes off", "notes play", "splat lit") and "splat" not in kinds:
            out.append((name, None))
        elif name == "one decider" and not any(
                sum(1 for d in room.devices if d.kind == k) > 1 for k in kinds):
            out.append((name, None))
        else:
            out.append((name, getattr(room, meth)()))
    if files is not None and not builtin:
        out.append(("send checks", send_checks(files)))
    return out


def run_game(spec, wands=None, displays=None, splats=None, run_ms=20000, scale=4.0, quiet=False):
    name, slug, files, icon_dirs, builtin = load_game(spec)
    counts = {"wand": 2 if wands is None else wands,
              "icon": 2 if displays is None else displays,
              "splat": 3 if splats is None else splats}
    room = Room(slug, files, counts, icon_dirs, scale=scale, run_ms=run_ms).run()
    results = check(room, files, builtin)
    ok = all(not p for _n, p in results if p is not None)
    if not quiet:
        have = ", ".join("%d %s" % (sum(1 for d in room.devices if d.kind == k), k)
                         for k in ROLES if k in files)
        print("room %s (slug %s): %s; %d s virtual" % (name, slug, have, run_ms // 1000))
        for rule, probs in results:
            if probs is None:
                print("  ----  %s (not applicable)" % rule)
            else:
                print("  %s  %s" % ("PASS" if not probs else "FAIL", rule))
                for p in probs[:6]:
                    print("          %s" % p)
                if len(probs) > 6:
                    print("          ... %d more" % (len(probs) - 6))
        for note in room.early_exits():
            print("  note  %s" % note)
        print("room %s: %s" % (name, "OK" if ok else "FAIL (%s)" % ", ".join(
            r for r, p in results if p)))
    return ok, results, room


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("games", nargs="+")
    ap.add_argument("--wands", type=int)
    ap.add_argument("--displays", type=int)
    ap.add_argument("--splats", type=int)
    ap.add_argument("--run-ms", type=int, default=20000)
    ap.add_argument("--scale", type=float, default=4.0)
    ap.add_argument("--expect-fail", action="store_true",
                    help="exit 0 only if every game fails (for known-bad games)")
    a = ap.parse_args(argv)
    oks = [run_game(g, a.wands, a.displays, a.splats, a.run_ms, a.scale)[0] for g in a.games]
    if a.expect_fail:
        return 0 if not any(oks) else 1
    return 0 if all(oks) else 1


if __name__ == "__main__":
    sys.exit(main())
