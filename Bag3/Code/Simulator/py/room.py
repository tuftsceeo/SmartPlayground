"""
Room test: run one game as many wands, icon displays and Splat companions
on one fake ESP-NOW radio, and check the rules every game must keep
(docs_and_design/2026-12-demo/2026-12-04-fix-plan.md, "The rules").

    python3 room.py GAME [--wands N] [--displays N] [--splats N] [--run-ms MS]
                    [--loss P] [--burst MS] [--delay MS] [--dup P]
                    [--late WHO=MS] [--leave WHO=MS] [--seed N] [--seeds N]

GAME is a game folder (<slug>.py, <slug>_icon.py, <slug>_splat.py), one
game file, a saved chat reply (.txt / .md with [DEVICE: ...] blocks), or
builtin:NAME (a wand built-in from vendor/games, with vendor/display/games'
file of the same name if there is one).

Each device is its own process (py/room_device.py) running the Simulator's
wand runtime, icon host or companion host; this process is the radio and
the clock. The clock is virtual and the devices move along it together in
STEP_MS steps, so a run depends only on its options and --seed, never on
how busy the computer is. Every board reports the same machine.unique_id(), as ESP32-C6
boards do; the radio address (get_unique_id) differs, ending in a multiple
of 4 like a real ESP32 MAC.

What happens: wands start the game at once; displays and companions get
start_game from a controller. Wands are tapped with each of the game's own
cards in turn and have their buttons pressed and held; Splats are pressed.
At --run-ms the controller sends stop.

The radio is perfect unless told otherwise (all seeded by --seed):
  --loss P       each receiver misses a frame with chance P, on its own.
                 By receiver: --loss icon=0.3,wand0=0.1
  --burst MS     losses come in runs: a receiver hears nothing for MS on
                 average, and P of the time in all
  --delay MS     each delivery is 0 to MS late (frames can swap order)
  --dup P        a delivered frame arrives twice with chance P
  --late W=MS    device W (icon0, wand1) is switched on at MS
  --leave W=MS   device W is switched off at MS
The controller's start_game and stop always arrive: real controllers send
them one-to-one with an ACK. A game's own send_to() is lost like a
broadcast; the retries of a real one-to-one send are not simulated.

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
  one holder     only for a game that hands one thing round. Its wand file
                 names the play() variable that is true while the wand has
                 it, in a comment line: "# room test: one holder = holding".
                 No two wands have it at once for more than 3 s (a lost
                 message may take that long to sort out)
  notes off      every Splat noteOn has its noteOff within 1 s
  notes play     no soundOff or allTasksOff (both mute later notes)
  splat lit      each Splat is lit within 2 s of its game starting
  exits on stop  every device's game ends within 1 s of stop
  send checks    ChatBroadcast's send-time checks (js/upload.js
                 validateGameCode and gameFilesProblems), when node is
                 installed; not run on built-ins, which are never sent

Exit code 0 when every rule passed, 1 otherwise.
"""

import argparse
import heapq
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ProcessPoolExecutor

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
HOLDERS_MS = 3000
NOTE_OFF_MS = 1000
LIT_MS = 2000
EXIT_MS = 1000
STEP_MS = 5               # devices run this far, then swap frames
BOOT_SPREAD_MS = 250      # devices do not start on the same millisecond
EPISODE_GAP_MS = 1500     # clashes closer than this are one dispute
HANG_S = 60               # real time one virtual second may take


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


def holder_var(src):
    """The variable a wand file names for the "one holder" rule, or None."""
    m = re.search(r"^#\s*room test:\s*one holder\s*=\s*(\w+)\s*$", src, re.M | re.I)
    return m.group(1) if m else None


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
        self.on = False           # switched on, and not off again
        self.left_at = None       # switched off by --leave
        self.wake = 0             # when it next has something to do (ms), None: never
        self.told = False         # something was sent to it this step
        self.cards = []
        self.inputs = []          # (start, end) virtual ms
        self.started_at = None    # first run on
        self.ended_at = None      # first run off after start

    @property
    def label(self):
        return "%s%d" % (self.kind, self.copy)

    def send(self, msg):
        self.told = True
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
        except (BrokenPipeError, ValueError, OSError):
            pass

    def flush(self):
        try:
            self.proc.stdin.flush()
        except (BrokenPipeError, ValueError, OSError):
            pass


def per_device(spec, what="value"):
    """{"": default, who: value} from "0.1" or "icon=0.3,wand0=0.1"."""
    if isinstance(spec, dict):
        return spec
    if spec is None or isinstance(spec, (int, float)):
        return {"": float(spec or 0)}
    out = {"": 0.0}
    for part in str(spec).split(","):
        who, eq, val = part.rpartition("=")
        if eq and not re.match(r"(wand|icon|splat)\d*$", who):
            raise ValueError("%s: unknown device %r" % (what, who))
        out[who] = float(val)
    return out


class Radio:
    """What the air does to a frame. frame() gives the delivery delays (ms)
    for one frame to one receiver: [] when lost, two when duplicated. Each
    link has its own random stream, so a change on one link leaves the
    others' losses alone."""

    def __init__(self, seed=0, loss=0, burst=0, delay=0, dup=0):
        self.seed, self.burst, self.delay, self.dup = seed, float(burst), float(delay), float(dup)
        self.loss = per_device(loss, "loss")
        self.links, self.deaf = {}, {}

    def loss_for(self, dev):
        for who in (dev.label, dev.kind):
            if who in self.loss:
                return self.loss[who]
        return self.loss[""]

    def _is_deaf(self, dev, t, p):
        """Burst loss: a receiver alternates hearing and deaf spells."""
        if dev.label not in self.deaf:
            self.deaf[dev.label] = [random.Random("%s/deaf/%s" % (self.seed, dev.label)), True, 0.0]
        st = self.deaf[dev.label]          # rng, deaf now, until
        while t >= st[2]:
            st[1] = not st[1]
            st[2] += st[0].expovariate(1.0 / (self.burst if st[1] else self.burst * (1 - p) / p))
        return st[1]

    def frame(self, src, dev, t):
        key = (src, dev.label)
        rng = self.links.setdefault(key, random.Random("%s/link/%s/%s" % (self.seed, src, dev.label)))
        miss, late, twice, late2 = (rng.random() for _ in range(4))
        p = self.loss_for(dev)
        if p > 0 and (p >= 1 or (self._is_deaf(dev, t, p) if self.burst else miss < p)):
            return []
        out = [late * self.delay]
        if twice < self.dup:
            out.append(late2 * self.delay)
        return out


def macs(kind, n):
    base = {"wand": (0x80, 0x10, 0x04), "icon": (0x80, 0x20, 0x30), "splat": (0x8F, 0xE6, 0x20)}[kind]
    return ["b4:3a:45:%02x:%02x:%02x" % (base[0], base[1], base[2] + 4 * i) for i in range(n)]


class Room:
    def __init__(self, slug, files, counts, icon_dirs=None, run_ms=20000, seed=0,
                 loss=0, burst=0, delay=0, dup=0, late=None, leave=None):
        self.slug, self.files, self.run_ms, self.seed = slug, files, run_ms, seed
        self.icon_dirs = icon_dirs or {}
        self.radio = Radio(seed, loss, burst, delay, dup)
        self.late, self.leave = per_device(late, "late"), per_device(leave, "leave")
        self.devices = []
        self.events = []          # (dev idx, event dict)
        self.air = []             # (t, sender, receiver, "ok" | "LOST" | "twice", payload)
        self.stop_at = None
        self.t = 0
        self._due = []            # heap of (ms, n, fn)
        self._n = 0
        for kind in ROLES:
            if kind not in files:
                continue
            for i, mac in enumerate(macs(kind, counts.get(kind, 0))):
                self.devices.append(Device(len(self.devices), kind, mac, i))
        for who in list(self.late) + list(self.leave):
            if who and who not in [d.label for d in self.devices]:
                raise ValueError("no device %r in this room" % who)

    def now(self):
        return self.t

    def _at(self, ms, fn):
        self._n += 1
        heapq.heappush(self._due, (ms, self._n, fn))

    def _read(self, dev):
        """This device's events up to its next "ready" or "done"."""
        while True:
            line = dev.proc.stdout.readline()
            if not line:
                self.events.append((dev.idx, {"ev": "error", "t": self.t, "text": "device process died"}))
                dev.on = False
                return
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            kind = ev.get("ev")
            if kind == "ready":
                dev.cards = ev.get("cards", [])
                return
            if kind == "done":
                dev.wake = ev["next"]
                return
            self.events.append((dev.idx, ev))
            if kind == "run":
                if ev["on"] and dev.started_at is None:
                    dev.started_at = ev["t"]
                elif not ev["on"] and dev.started_at is not None and dev.ended_at is None:
                    dev.ended_at = ev["t"]
            if kind == "tx":
                self._transmit(dev, ev)

    def _transmit(self, dev, ev):
        dst = ev["dst"].lower()
        for other in self.devices:
            if other is dev or not other.on or dst not in (BROADCAST, other.mac):
                continue
            delays = self.radio.frame(dev.label, other, ev["t"])
            self.air.append((ev["t"], dev.label, other.label,
                             ("LOST", "ok", "twice")[len(delays)], ev["p"]))
            for late in delays:
                self._at(ev["t"] + late, lambda o=other: o.on and self._input(
                    o, {"cmd": "rx", "src": dev.mac, "p": ev["p"]}))

    def _spawn(self, workroot):
        env = dict(os.environ, PYTHONHASHSEED="0")
        for dev in self.devices:
            cfg = {"kind": dev.kind, "mac": dev.mac, "slug": self.slug, "seed": self.seed,
                   "src": self.files[dev.kind],
                   "workdir": os.path.join(workroot, dev.label)}
            if dev.kind == "wand":
                cfg["holder"] = holder_var(self.files["wand"])
            if dev.kind == "icon":
                cfg["icons"] = icons_for(self.files["icon"], self.icon_dirs.get("icon"))
            dev.proc = subprocess.Popen(
                [sys.executable, os.path.join(PY_DIR, "room_device.py"), json.dumps(cfg)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, env=env)

    def _boot_ms(self, dev):
        return self.late.get(dev.label) or random.Random(
            "%s/boot/%s" % (self.seed, dev.label)).uniform(0, BOOT_SPREAD_MS)

    def _power(self, dev, on):
        dev.on = on
        if on:
            dev.send({"cmd": "go", "at": self.t})
        else:
            dev.left_at = self.t

    def _input(self, dev, msg):
        """Something happens to a device now; it may have been idle a while."""
        if not dev.told:
            dev.send({"cmd": "at", "ms": self.t})
        dev.send(msg)

    def _controller(self, dev, msg):
        self._input(dev, {"cmd": "rx", "src": CONTROLLER, "p": json.dumps(msg).encode().hex()})

    def _schedule(self):
        """(virtual ms, fn) inputs over the run."""
        acts = []
        end = self.run_ms - 2000
        wands = [d for d in self.devices if d.kind == "wand"]
        splats = [d for d in self.devices if d.kind == "splat"]
        for d in self.devices:
            boot = self._boot_ms(d)
            acts.append((boot, lambda d=d: self._power(d, True)))
            if self.leave.get(d.label):
                acts.append((self.leave[d.label], lambda d=d: self._power(d, False)))
            if d.kind != "wand":
                acts.append((boot + 200, lambda d=d: self._controller(d, {"type": "start_game", "name": self.slug})))
        for w in wands:
            t, k, hold = 1500 + 300 * w.copy, 0, False
            while t < end:
                if t < self._boot_ms(w) + 900 or t >= self.leave.get(w.label, end):
                    k, t = k + 1, t + 1800
                    continue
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
            t = 1200 + 350 * s.copy
            while t < end:
                if t < self._boot_ms(s) + 900 or t >= self.leave.get(s.label, end):
                    t += 1700
                    continue
                acts.append((t, lambda s=s, t=t: self._press(s, True, t)))
                acts.append((t + 300, lambda s=s: self._press(s, False)))
                t += 1700
        return acts

    def _tap(self, w, card, t):
        w.inputs.append((t, t + 600 + REPORT_MS))
        self._input(w, {"cmd": "tap", "card": card, "uid": "%s-%s-%d" % (w.label, card, t), "dwell": 600})

    def _button(self, w, down, t=None, ms=0):
        if down:
            w.inputs.append((t, t + ms + REPORT_MS))
        self._input(w, {"cmd": "button", "down": down})

    def _press(self, s, down, t=None):
        if down:
            s.inputs.append((t, t + 300 + REPORT_MS))
        self._input(s, {"cmd": "press" if down else "release"})

    def _watch(self):
        """Kill the devices if the next virtual second never ends."""
        if self._hang:
            self._hang.cancel()
        self._hang = threading.Timer(HANG_S, lambda: [d.proc.kill() for d in self.devices])
        self._hang.daemon = True
        self._hang.start()

    def _step(self):
        """Hand over what is due, then let every device run STEP_MS."""
        for d in self.devices:
            d.told = False
        while self._due and self._due[0][0] <= self.t:
            heapq.heappop(self._due)[2]()
        self.t += STEP_MS
        if self.t % 1000 == 0:
            self._watch()
        live = [d for d in self.devices if d.on and
                (d.told or (d.wake is not None and d.wake <= self.t))]
        for d in live:
            d.send({"cmd": "to", "ms": self.t})
            d.flush()
        for d in live:
            self._read(d)

    def run(self):
        workroot = tempfile.mkdtemp(prefix="room_")
        self._hang = None
        try:
            self._spawn(workroot)
            for d in self.devices:
                self._read(d)
            for at, fn in self._schedule():
                self._at(at, fn)
            while self.t < self.run_ms:
                self._step()
            self.stop_at = self.t
            for d in self.devices:
                if d.on:
                    self._at(self.t, lambda d=d: self._controller(d, {"type": "stop"}))
            limit = self.run_ms + EXIT_MS + 2000
            while self.t < limit and any(
                    d.on and d.started_at is not None and d.ended_at is None for d in self.devices):
                self._step()
        finally:
            if self._hang:
                self._hang.cancel()
            for d in self.devices:
                if d.proc:
                    d.send({"cmd": "quit"})
                    d.flush()
            for d in self.devices:
                if d.proc:
                    try:
                        d.proc.wait(5)
                    except subprocess.TimeoutExpired:
                        d.proc.kill()
            shutil.rmtree(workroot, ignore_errors=True)
        return self

    # ── Rules ───────────────────────────────────────────────────────

    def evs(self, kind=None):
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

    def decisions(self, kind, after=DECIDE_AFTER_MS):
        """[(t, device label, what)]: every decision copies of *kind* sent
        between *after* and stop (see "one decider" above)."""
        out = []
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
            if e["t"] < after or (self.stop_at and e["t"] >= self.stop_at):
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
            out.append((e["t"], d.label, what))
        return out

    def _copied_kinds(self):
        return [k for k in ROLES if sum(1 for d in self.devices if d.kind == k) > 1]

    def rule_one_decider(self):
        bad = []
        for kind in self._copied_kinds():
            decisions = self.decisions(kind)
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

    def disputes(self):
        """[(start, end, kind)]: each time two copies decided at once, from
        the first clashing decision to the last. A measurement, not a rule."""
        out = []
        for kind in self._copied_kinds():
            ds = self.decisions(kind)
            for (t, who, _w), (t2, who2, _w2) in zip(ds, ds[1:]):
                if who2 == who or t2 - t >= TOGETHER_MS:
                    continue
                if out and out[-1][2] == kind and t - out[-1][1] < EPISODE_GAP_MS:
                    out[-1] = (out[-1][0], t2, kind)
                else:
                    out.append((t, t2, kind))
        return out

    def two_holders(self):
        """[(start, end, labels)]: each time two or more wands had the thing."""
        out, have, since = [], set(), None
        evs = sorted(((e["t"], d.label, e["on"]) for d, e in self.evs("hold")), key=lambda x: x[0])
        evs += [(d.left_at, d.label, False) for d in self.devices if d.left_at is not None]
        end = self.stop_at or self.t
        for t, who, on in sorted(evs, key=lambda x: x[0]) + [(end, None, False)]:
            t = min(t, end)
            before = sorted(have)
            have = (have | {who}) if on else (have - {who} if who else set())
            if len(before) < 2 <= len(have):
                since = t
            elif len(before) >= 2 > len(have) and t > since:
                out.append((since, t, before))
        return out

    def rule_one_holder(self):
        return ["%s both hold it from %d ms, for %d ms" % (" and ".join(who), a, b - a)
                for a, b, who in self.two_holders() if b - a > HOLDERS_MS]

    def takeover_ms(self):
        """How long after a --leave another copy sent its first decision."""
        out = []
        for gone in self.devices:
            if gone.left_at is None or gone.kind not in self._copied_kinds():
                continue
            after = [t for t, who, _w in self.decisions(gone.kind) if t > gone.left_at and who != gone.label]
            out.append(after[0] - gone.left_at if after else None)
        return out

    def _writes(self):
        out = {}
        for d, e in self.evs("splat"):
            out.setdefault(d.label, []).append(e)
        return out

    def rule_notes_off(self):
        bad = []
        for label, ws in sorted(self._writes().items()):
            for i, w in enumerate(ws):
                if w["op"] != "noteOn":
                    continue
                off = [x for x in ws[i + 1:] if x["op"] == "noteOff" and x["args"] == w["args"]]
                if not off or off[0]["t"] - w["t"] > NOTE_OFF_MS:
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
            if d.started_at is None or d.left_at is not None:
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


_checked = {}


def send_checks(files):
    """ChatBroadcast's send-time checks over the game's files, via node.
    None when node or upload.js is missing. Kept, for sweeps."""
    key = json.dumps(files, sort_keys=True)
    if key not in _checked:
        _checked[key] = _send_checks(files)
    return _checked[key]


def _send_checks(files):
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
    ("one holder", "rule_one_holder"),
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
        elif name == "one holder" and (len([d for d in room.devices if d.kind == "wand"]) < 2
                                       or not holder_var(room.files["wand"])):
            out.append((name, None))
        elif name == "one decider" and not any(
                sum(1 for d in room.devices if d.kind == k) > 1 for k in kinds):
            out.append((name, None))
        else:
            out.append((name, getattr(room, meth)()))
    if files is not None and not builtin:
        out.append(("send checks", send_checks(files)))
    return out


def run_game(spec, wands=None, displays=None, splats=None, run_ms=20000, quiet=False, log=None, **radio):
    """radio: seed, loss, burst, delay, dup, late, leave (see Room)."""
    name, slug, files, icon_dirs, builtin = load_game(spec)
    counts = {"wand": 2 if wands is None else wands,
              "icon": 2 if displays is None else displays,
              "splat": 3 if splats is None else splats}
    room = Room(slug, files, counts, icon_dirs, run_ms=run_ms, **radio).run()
    results = check(room, files, builtin)
    ok = all(not p for _n, p in results if p is not None)
    if log:
        with open(log, "w") as f:
            for t, src, dst, fate, p in room.air:
                f.write("%6d %-6s > %-6s %-5s %s\n" % (
                    t, src, dst, fate, bytes.fromhex(p).decode("utf-8", "replace")))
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
        for start, end, kind in room.disputes():
            print("  note  two %s copies deciding from %d ms, for %d ms" % (kind, start, end - start))
        for ms in room.takeover_ms():
            print("  note  %s" % ("nobody took over" if ms is None else "taken over after %d ms" % ms))
        print("room %s: %s" % (name, "OK" if ok else "FAIL (%s)" % ", ".join(
            r for r, p in results if p)))
    return ok, results, room


def _seed_row(job):
    spec, kw = job
    ok, results, room = run_game(spec, quiet=True, **kw)
    secs = room.run_ms / 1000
    return {"seed": kw["seed"], "ok": ok, "failed": [r for r, p in results if p],
            "first": next((p[0] for _r, p in results if p), ""),
            "dispute_ms": max([b - a for a, b, _k in room.disputes()], default=0),
            "disputes": len(room.disputes()),
            "takeover_ms": room.takeover_ms(),
            "per_s": sum(1 for _d, e in room.evs("tx") if e["t"] < room.run_ms) / secs}


def sweep(spec, seeds, jobs=None, **kw):
    """One row per seed, several rooms at a time."""
    work = [(spec, dict(kw, seed=s)) for s in seeds]
    with ProcessPoolExecutor(jobs or os.cpu_count()) as pool:
        return list(pool.map(_seed_row, work))


def print_sweep(spec, rows):
    failed = {}
    for r in rows:
        for name in r["failed"]:
            failed.setdefault(name, []).append(r["seed"])
    took = [ms for r in rows for ms in r["takeover_ms"] if ms is not None]
    print("%-12s %d of %d runs failed; longest dispute %d ms; %.1f messages/s%s" % (
        os.path.basename(os.path.normpath(spec)), sum(1 for r in rows if not r["ok"]), len(rows),
        max(r["dispute_ms"] for r in rows), sum(r["per_s"] for r in rows) / len(rows),
        "; taken over after %d to %d ms" % (min(took), max(took)) if took else ""))
    for name, seeds in sorted(failed.items()):
        print("    %s: seeds %s" % (name, " ".join(map(str, seeds))))
    for r in [r for r in rows if not r["ok"]][:3]:
        print("    seed %d: %s" % (r["seed"], r["first"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("games", nargs="+")
    ap.add_argument("--wands", type=int)
    ap.add_argument("--displays", type=int)
    ap.add_argument("--splats", type=int)
    ap.add_argument("--run-ms", type=int, default=20000)
    ap.add_argument("--loss", default="0", help="chance a receiver misses a frame, or icon=0.3,wand0=0.1")
    ap.add_argument("--burst", type=float, default=0, help="losses come in runs this long (ms)")
    ap.add_argument("--delay", type=float, default=0, help="deliveries up to this late (ms)")
    ap.add_argument("--dup", type=float, default=0, help="chance a delivered frame arrives twice")
    ap.add_argument("--late", help="switch a device on later: icon0=8000")
    ap.add_argument("--leave", help="switch a device off: icon0=20000")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seeds", type=int, help="run this many seeds from --seed on and print a summary")
    ap.add_argument("--jobs", type=int, help="rooms at a time with --seeds (default: every core)")
    ap.add_argument("--log", help="write every delivery and loss to this file (one game, one seed)")
    ap.add_argument("--expect-fail", action="store_true",
                    help="exit 0 only if every game fails (for known-bad games)")
    a = ap.parse_args(argv)
    kw = dict(wands=a.wands, displays=a.displays, splats=a.splats, run_ms=a.run_ms, loss=a.loss,
              burst=a.burst, delay=a.delay, dup=a.dup, late=a.late, leave=a.leave)
    oks = []
    for g in a.games:
        if a.seeds:
            rows = sweep(g, range(a.seed, a.seed + a.seeds), a.jobs, **kw)
            print_sweep(g, rows)
            oks.append(all(r["ok"] for r in rows))
        else:
            oks.append(run_game(g, seed=a.seed, log=a.log, **kw)[0])
    if a.expect_fail:
        return 0 if not any(oks) else 1
    return 0 if all(oks) else 1


if __name__ == "__main__":
    sys.exit(main())
