"""Bag3 experiment: super splat companion bench. Laptop side: USB links, clocks, sensor buffers.

Needs: pip install mpremote numpy (mpremote brings pyserial).
"""
import base64
import collections
import json
import os
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


class BenchError(Exception):
    """A problem the user needs to read; printed without a traceback."""


def mpremote(port, *args, timeout=60):
    """One mpremote call. Always `resume` (see HARDWARE_PROTOCOL.md)."""
    cmd = [sys.executable, "-m", "mpremote", "connect", port, "resume"] + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise BenchError("mpremote gave no answer on %s in %d s. Is another program using the port?"
                         % (port, timeout))
    if p.returncode:
        raise BenchError("mpremote failed on %s:\n%s" % (port, (p.stderr or p.stdout).strip()))
    return p.stdout


class Clock:
    """Maps a board's wrapping ticks_us to laptop time (time.perf_counter)."""

    def __init__(self, period=1 << 30):
        self.period = period
        self.offset = None      # board us minus laptop us, at the last sync
        self.rtt = None

    def update(self, pings):
        """pings: [(sent, received, ticks_us)], laptop times in seconds.
        The quickest round trip gives the least uncertain offset."""
        sent, got, ticks = min(pings, key=lambda p: p[1] - p[0])
        self.rtt = got - sent
        self.offset = ticks - (sent + got) / 2 * 1e6

    def host(self, ticks, near):
        """Laptop time of `ticks`, given any laptop time within 8 min of it."""
        want = near * 1e6 + self.offset
        half = self.period / 2
        return near + ((ticks - want + half) % self.period - half) / 1e6


class Board:
    """One board running a bench program, over USB serial."""

    def __init__(self, port, name, log_path=None):
        self.port, self.name = port, name
        self.clock = Clock()
        self.lines = collections.deque(maxlen=5000)     # (laptop time, line) not yet claimed
        self.cond = threading.Condition()
        self.on_line = None         # callback(t, line) -> True when it used the line
        self.log = open(log_path, "a", encoding="utf-8") if log_path else None
        self.ser = None
        self.dead = None
        self.synced_at = 0

    def open(self, ready="I "):
        import serial
        self.ser = serial.Serial(self.port, 115200, timeout=0.05, write_timeout=2)
        threading.Thread(target=self._read, daemon=True).start()
        for _ in range(10):         # the program may still be starting
            self.send("hello")
            line = self.wait(ready, 1.0, need=False)
            if line:
                info = json.loads(line[len(ready):])
                self.clock.period = info["period"]
                return info
        raise BenchError("The %s program did not answer on %s. Last lines: %s"
                         % (self.name, self.port, [s for _, s in list(self.lines)[-8:]]))

    def _read(self):
        buf = b""
        while self.ser:
            try:
                data = self.ser.read(self.ser.in_waiting or 1)
            except Exception as e:
                self.dead = str(e) or type(e).__name__
                with self.cond:
                    self.cond.notify_all()
                return
            if not data:
                continue
            t = time.perf_counter()
            buf += data
            *done, buf = buf.split(b"\n")
            for raw in done:
                self.feed(t, raw.decode("utf-8", "replace").strip())

    def feed(self, t, line):
        if self.log and not line.startswith("A "):      # audio is too big for the log
            self.log.write("%.6f %s\n" % (t, line))
        if self.on_line and self.on_line(t, line):
            return
        with self.cond:
            self.lines.append((t, line))
            self.cond.notify_all()

    def send(self, cmd):
        if self.dead:
            raise BenchError("USB link to the %s dropped: %s" % (self.name, self.dead))
        self.ser.write((cmd + "\n").encode())

    def wait(self, prefixes, timeout, need=True):
        """The next line starting with a prefix (str or tuple). Others are dropped
        from the queue; every line is in the raw log."""
        end = time.perf_counter() + timeout
        with self.cond:
            while True:
                while self.lines:
                    t, line = self.lines.popleft()
                    if line.startswith(prefixes):
                        self.last_t = t
                        return line
                    if line.startswith("E ") or line.startswith("Traceback"):
                        print("  [%s] %s" % (self.name, line))
                left = end - time.perf_counter()
                if self.dead:
                    raise BenchError("USB link to the %s dropped: %s" % (self.name, self.dead))
                if left <= 0:
                    if need:
                        raise BenchError("No %r from the %s in %.0f s" % (prefixes, self.name, timeout))
                    return None
                self.cond.wait(left)

    def ask(self, cmd, prefixes, timeout=5, need=True):
        self.send(cmd)
        return self.wait(prefixes, timeout, need)

    def sync(self, n=12):
        pings = []
        for i in range(n):
            sent = time.perf_counter()
            line = self.ask("clock %d" % i, "K %d " % i, 2)
            pings.append((sent, self.last_t, int(line.split()[2])))
        self.clock.update(pings)
        self.synced_at = time.perf_counter()
        return self.clock.rtt

    def close(self, last="quit", answer="Q"):
        if self.ser and not self.dead:
            try:
                self.ask(last, answer, 5, need=False)
            except Exception as e:
                print("  [%s] could not send %s: %s" % (self.name, last, e))
        ser, self.ser = self.ser, None
        if ser:
            time.sleep(0.1)
            ser.close()
        if self.log:
            self.log.close()
            self.log = None


class Sense:
    """Recent colour readings and audio, by laptop time. Filled by a Stick or a laptop mic."""
    KEEP_S = 30         # longer than ab_test's 12 light taps: at 12 the first one was lost

    def __init__(self):
        self.lock = threading.Lock()
        self.colours = collections.deque()      # (t, clear, red, green, blue)
        self.chunks = collections.deque()       # (t of last sample, rate, int16 array)
        self.underruns = 0
        self.errors = 0

    def add_colour(self, row):
        with self.lock:
            self.colours.append(row)
            while self.colours[0][0] < row[0] - self.KEEP_S:
                self.colours.popleft()

    def add_audio(self, t_end, rate, samples):
        with self.lock:
            self.chunks.append((t_end, rate, samples))
            while self.chunks[0][0] < t_end - self.KEEP_S:
                self.chunks.popleft()

    def colour(self, t0, t1):
        with self.lock:
            return [c for c in self.colours if t0 <= c[0] <= t1]

    def audio(self, t0, t1):
        """(samples, rate) between two laptop times; missing audio shortens it."""
        out, rate = [], 0
        with self.lock:
            for end, rate_c, s in self.chunks:
                start = end - len(s) / rate_c
                if end <= t0 or start >= t1:
                    continue
                rate = rate_c
                a = max(0, int(round((t0 - start) * rate)))
                b = min(len(s), int(round((t1 - start) * rate)))
                out.append(s[a:b])
        return (np.concatenate(out) if out else np.zeros(0, np.int16)), rate

    def wait_past(self, kind, t, timeout=3):
        """Wait until data later than laptop time t has arrived."""
        end = time.perf_counter() + timeout
        while True:
            with self.lock:
                q = self.colours if kind == "colours" else self.chunks
                if q and q[-1][0] >= t:
                    return
            if time.perf_counter() > end:
                raise BenchError("The sensor stream stopped (no %s data for %.0f s)."
                                 % ("colour" if kind == "colours" else "audio", timeout))
            time.sleep(0.005)


class StickSense(Sense):
    """A Stick running stick_sense.py from RAM."""

    def __init__(self, port, log_path=None):
        super().__init__()
        self.board = Board(port, "Stick", log_path)
        self.board.on_line = self._line

    def start(self):
        mpremote(self.board.port, "run", "--no-follow", os.path.join(HERE, "stick_sense.py"),
                 timeout=180)       # a busy M5 board took 85 s to break into
        self.info = self.board.open()
        self.board.sync()
        return self.info

    def _line(self, t, line):
        if line[:2] not in ("C ", "A ") or self.board.clock.offset is None:
            return False
        p = line.split()
        try:
            if p[0] == "C" and len(p) == 6:
                v = [int(x) for x in p[1:]]
                self.add_colour((self.board.clock.host(v[0], t),) + tuple(v[1:]))
            elif p[0] == "A" and len(p) == 5:
                s = np.frombuffer(base64.b64decode(p[4], validate=True), "<i2")
                self.underruns = int(p[3])
                self.add_audio(self.board.clock.host(int(p[1]), t), int(p[2]), s)
            else:
                self.errors += 1
        except ValueError:
            self.errors += 1            # a line cut by a USB hiccup
        return True

    def grove(self, on):
        if self.board.ask("grove %d" % on, "G ", 5) != "G %d" % on:
            raise BenchError("The Stick did not switch its Grove 5 V output.")

    def find(self):
        return json.loads(self.board.ask("find", "F ", 10)[2:])

    def stream(self, what, rate=16000):
        """what: "c", "a", "ca" or "off"."""
        got = self.board.ask("stream %s %d" % (what, rate), "O stream", 5)
        if got != "O stream":
            raise BenchError(got[2:])

    def sync(self):
        return self.board.sync()

    def close(self):
        self.board.close()


class LaptopMic(Sense):
    """Backup microphone: the laptop's own (pip install sounddevice)."""

    def __init__(self, rate=16000):
        super().__init__()
        try:
            import sounddevice
        except ImportError:
            raise BenchError("The laptop microphone needs: pip install sounddevice")

        def got(data, frames, info, status):
            if status:
                self.underruns += 1
            # Sample time on the audio clock, moved onto perf_counter.
            t = time.perf_counter() - (info.currentTime - info.inputBufferAdcTime) + frames / rate
            self.add_audio(t, rate, data[:, 0].copy())

        self.dev = sounddevice.InputStream(samplerate=rate, channels=1, dtype="int16",
                                           blocksize=512, callback=got)

    def start(self):
        self.dev.start()
        return {"machine": "laptop microphone"}

    def stream(self, what, rate=16000):
        pass

    def sync(self):
        pass

    def close(self):
        self.dev.close()


def new_run_dir(kind):
    path = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S_") + kind)
    os.makedirs(path)
    return path


def list_ports():
    from serial.tools import list_ports as lp
    return ["%s  %s" % (p.device, p.description) for p in lp.comports() if p.vid is not None]


def yes(question):
    return input(question + " [y/n] ").strip().lower().startswith("y")
