"""
stick_sense.py -- Bag3 experiment: super splat companion bench, sensor side
===========================================================================
Runs on an M5 StickS3 (UIFlow2) with a Dexter Light & Color sensor
(TCS34725) on Grove. Loaded into RAM by the laptop scripts; not copied to
flash. Streams timestamped colour readings and microphone audio over USB.

Line commands in:            Lines out:
  hello                        I {json}
  clock <n>                    K <n> <ticks_us>
  grove 0|1                    G <0|1>            Grove 5 V output
  find                         F {json}           sensor search, both pin orders
  colour <steps> <gain>        O colour           steps of 2.4 ms, gain 0-3
  stream c|a|ca|off [rate]     O stream           then C and A lines
  quit                         Q
Data: C <ticks_us> <clear> <red> <green> <blue>
      A <ticks_us at end of chunk> <rate> <underruns> <base64 int16>
Errors: E <what>

The speaker is never started: this file only calls Speaker.end().
M5's setExtOutput also saves the setting to the Stick's flash, so `quit`
puts Grove 5 V back as it was found.
"""

import json
import os
import select
import sys
import time

import machine
import ubinascii

import M5

PIN_ORDERS = ((9, 10), (10, 9))     # (sda, scl); M5's board table says 9, 10
I2C_FREQ = 400_000
TCS_ADDR = 0x29
TCS_IDS = (0x44, 0x4D)
PCA_ADDR = 0x24                     # LED switch on Dexter boards v1.1.0 and earlier
CMD = 0xA0                          # command bit + auto-increment
CHUNK = 1024                        # samples per microphone buffer (64 ms at 16 kHz)
BUFFERS = 4


class Stick:
    def __init__(self):
        self.i2c = None
        self.steps = 2
        self.want_c = False
        self.want_a = False
        self.due = 0
        self.rate = 16000
        self.pending = []
        self.free = []
        self.underruns = 0
        self.i2c_errors = 0
        self.grove_was = None
        self.done = False

    # ─── Commands ─────────────────────────────

    def hello(self):
        info = {"tool": "stick_sense", "period": time.ticks_add(0, -1) + 1}
        u = os.uname()
        info["micropython"] = u.release
        info["build"] = u.version
        info["machine"] = u.machine
        info["mic_api"] = [n for n in ("begin", "end", "record", "isRecording")
                           if hasattr(getattr(M5, "Mic", None), n)]
        info["grove_api"] = hasattr(M5.Power, "setExtOutput")
        try:
            info["grove_on"] = bool(M5.Power.getExtOutput())
        except Exception as e:
            info["grove_on"] = None
            info["grove_err"] = str(e)
        print("I " + json.dumps(info))

    def grove(self, on):
        if self.grove_was is None:
            try:
                self.grove_was = bool(M5.Power.getExtOutput())
            except Exception:
                self.grove_was = False
        if not on:
            self.grove_was = False      # switched off on purpose: `quit` leaves it off
        M5.Power.setExtOutput(on)
        time.sleep_ms(200)
        print("G %d" % (1 if M5.Power.getExtOutput() else 0))

    def find(self):
        self.i2c = None
        out = {"found": False, "tried": []}
        for sda, scl in PIN_ORDERS:
            try:
                bus = machine.SoftI2C(sda=machine.Pin(sda), scl=machine.Pin(scl),
                                      freq=I2C_FREQ, timeout=5000)
                seen = bus.scan()
                # A bus with no pull-ups or a held line can answer everywhere.
                out["tried"].append({"sda": sda, "scl": scl, "count": len(seen),
                                     "addr": ["0x%02X" % a for a in seen[:8]]})
                if TCS_ADDR not in seen or len(seen) > 20:
                    continue
                chip = bus.readfrom_mem(TCS_ADDR, CMD | 0x12, 1)[0]
            except OSError as e:
                out["tried"].append({"sda": sda, "scl": scl, "err": str(e)})
                continue
            out["id"] = "0x%02X" % chip
            if chip not in TCS_IDS:
                continue
            self.i2c = bus
            out.update({"found": True, "sda": sda, "scl": scl,
                        "led_switch": "PCA9570" if PCA_ADDR in seen else "chip"})
            if PCA_ADDR in seen:
                bus.writeto(PCA_ADDR, b"\x01")      # Dexter: 0x01 = LED off
            self.colour(self.steps, 2, quiet=True)
            break
        print("F " + json.dumps(out))

    def _reg(self, reg, value):
        self.i2c.writeto_mem(TCS_ADDR, CMD | reg, bytes((value,)))

    def colour(self, steps, gain, quiet=False):
        """steps * 2.4 ms integration; gain 0-3 = 1x, 4x, 16x, 60x."""
        self.steps = max(1, min(256, steps))
        self._reg(0x00, 0x01)               # power on; interrupt bit clear = LED off
        time.sleep_ms(10)
        self._reg(0x01, 256 - self.steps)
        self._reg(0x0F, gain & 3)
        self._reg(0x00, 0x03)               # power + measure, LED still off
        if not quiet:
            print("O colour")

    def stream(self, what, rate):
        want_a = "a" in what
        if self.want_a:
            self.want_a = False
            M5.Mic.end()
            self.pending = []
        self.want_c = "c" in what and self.i2c is not None
        self.due = time.ticks_us()
        if want_a:
            self.rate = rate
            self.underruns = 0
            M5.Speaker.end()                # shares the audio port with the microphone
            if not M5.Mic.begin():
                print("O stream failed: Mic.begin() returned False")
                return
            self.free = [bytearray(CHUNK * 2) for _ in range(BUFFERS)]
            self.pending = []
            for _ in range(2):              # M5's microphone queue holds two buffers
                self._queue()
            self.want_a = True
        print("O stream")

    # ─── Streaming ────────────────────────────

    def _queue(self):
        buf = self.free.pop(0)
        if M5.Mic.record(buf, self.rate, False):
            self.pending.append(buf)
        else:
            self.free.append(buf)
            print("E mic record returned False")

    def service_colour(self):
        now = time.ticks_us()
        if time.ticks_diff(now, self.due) < 0:
            return
        # One measurement = 2.4 ms start-up + steps * 2.4 ms.
        cycle = 2400 * (self.steps + 1)
        self.due = time.ticks_add(self.due, cycle)
        if time.ticks_diff(now, self.due) > 0:
            self.due = time.ticks_add(now, cycle)
        try:
            d = self.i2c.readfrom_mem(TCS_ADDR, CMD | 0x14, 8)
        except OSError as e:
            self.i2c_errors += 1
            if self.i2c_errors <= 5:
                print("E i2c %s" % e)
            return
        print("C %d %d %d %d %d" % (now, d[0] | d[1] << 8, d[2] | d[3] << 8,
                                    d[4] | d[5] << 8, d[6] | d[7] << 8))

    def service_audio(self):
        left = M5.Mic.isRecording()         # buffers not filled yet: 0, 1 or 2
        if len(self.pending) <= left:
            if not self.pending:
                self._queue()
            return
        now = time.ticks_us()
        if left == 0:
            self.underruns += 1             # queue ran dry: samples were lost
        full = []
        for _ in range(len(self.pending) - left):
            full.append(self.pending.pop(0))
            self._queue()                   # refill before the slow USB write
        for buf in full:
            back = full[-1] is not buf      # an older chunk ended one chunk earlier
            t = time.ticks_add(now, -(CHUNK * 1000000 // self.rate)) if back else now
            print("A %d %d %d %s" % (t, self.rate, self.underruns,
                                     ubinascii.b2a_base64(buf).decode().strip()))
            self.free.append(buf)

    # ─── Main loop ────────────────────────────

    def handle(self, line):
        a = line.split()
        if not a:
            return
        try:
            if a[0] == "hello":
                self.hello()
            elif a[0] == "clock":
                print("K %s %d" % (a[1], time.ticks_us()))
            elif a[0] == "grove":
                self.grove(a[1] == "1")
            elif a[0] == "find":
                self.find()
            elif a[0] == "colour":
                self.colour(int(a[1]), int(a[2]))
            elif a[0] == "stream":
                self.stream(a[1], int(a[2]) if len(a) > 2 else 16000)
            elif a[0] == "quit":
                self.done = True
        except Exception as e:
            print("E %s: %s %s" % (a[0], type(e).__name__, e))

    def close(self):
        try:
            M5.Lcd.setBrightness(100)
        except Exception as e:
            print("E screen: %s" % e)
        if self.want_a:
            M5.Mic.end()
        if self.grove_was is not None:
            M5.Power.setExtOutput(self.grove_was)
        print("Q")

    def run(self):
        M5.begin()
        for quiet in (lambda: M5.Speaker.end(), lambda: M5.Lcd.setBrightness(0)):
            try:
                quiet()                     # screen off: its light would reach the sensor
            except Exception as e:
                print("E start: %s" % e)
        poll = select.poll()
        poll.register(sys.stdin, select.POLLIN)
        line = ""
        self.hello()
        try:
            while not self.done:
                while poll.poll(0):
                    ch = sys.stdin.read(1)
                    if ch in ("\n", "\r"):
                        self.handle(line)
                        line = ""
                    elif ch and ch >= " " and len(line) < 100:
                        line += ch
                    if self.want_a or self.want_c:
                        break               # one character a pass keeps sampling on time
                if self.want_c:
                    self.service_colour()
                if self.want_a:
                    self.service_audio()
                time.sleep_ms(1)
        finally:
            self.close()


if __name__ == "__main__":
    Stick().run()
