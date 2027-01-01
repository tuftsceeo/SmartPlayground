"""
stand_in.py -- one board that acts as one Splat, for the 12 Splat Test
======================================================================
Saved on the board with main_stand_in.py as its main.py, so it starts by itself on
battery. Copied from ../pretend_splats.py and cut to one Splat; what differs:
- It keeps the board's own Bluetooth address, so it comes back like a real Splat.
- Its advert ends with its number and how often it has started (2 bytes). The count is
  kept in /stand_in.txt. That tells a restart from a lost connection.
- It answers 7E 01 with its state (STATE below).
Like the old one it answers the button question at once, which a real Splat does not, and
presses itself. Byte 1 of a press message counts up. It makes no sound.
"""

import gc
import struct
import time

ADVERT_US = 100_000
PRESS_MS = 200          # how long each press lasts
DIM = 24                # a color's 255 becomes 255 // DIM
ASK_STATE = b"\x7e\x01"
# 7E, number, starts, seconds running, connections lost, colors taken, reset cause, faults
STATE = "<BBHHHHBB"
MUTES = (b"\x02\x00", b"\x04\x00")
# kind: (NeoPixel pin, pixels to clear, plain LED pin, its "on" level, pins to hold low)
KINDS = {
    "wand": (20, 25, None, 0, (19, 21)),      # buzzer and motor off
    "proto": (20, 25, None, 0, ()),           # wand prototype board: low on 21 RUNS its motor
    "c6": (None, 0, 15, 0, ()),
    "capsule": (21, 1, None, 0, (2,)),        # buzzer off
    "stick": (None, 0, None, 0, (38,)),       # screen light off
    "s3": (None, 0, None, 0, ()),
    "stamp": (21, 1, None, 0, ()),
    "c3": (None, 0, None, 0, ()),             # Smart Motor board: motor pins left alone
    "c5": (None, 0, 27, 0, ()),
}


class StandIn:
    def __init__(self, ble, uuid, number, starts, cause=0, show=None):
        self.ble, self.number, self.starts, self.cause = ble, number, starts, cause
        self.show = show
        self.advert = (b"\x02\x01\x06\x06\x09Splat\x08\xff\xff\xffSI"
                       + struct.pack("<BH", number, starts & 0xFFFF))
        self.conn = None
        self.advertising = False
        self.down = self.count = 0
        self.lost = self.colors = self.faults = 0
        self.color = None
        self.asked = False
        self.born = self.at = self.wait = time.ticks_ms()
        self.seed = 7 + number * 7919
        self.ran = self.ran_at = 0
        ble.irq(self._irq)
        # fff3: write, with or without response. fff4: notify.
        service = (uuid(0xFFF0), ((uuid(0xFFF3), 0x0008 | 0x0004), (uuid(0xFFF4), 0x0010)))
        ((self.rx, self.tx),) = ble.gatts_register_services((service,))

    def _irq(self, event, data):
        try:
            if event == 1:               # the bar connected; the advert ends by itself
                self.conn = data[0]
                self.advertising = False
                self.down = 0
                self.at = time.ticks_add(time.ticks_ms(), 2000)
            elif event == 2:
                if data[0] == self.conn:
                    self.conn = None
                    self.color = None
                    self.lost += 1
            elif event == 3 and data[1] == self.rx:
                d = bytes(self.ble.gatts_read(self.rx))
                if d[:2] == b"\x05\x00":
                    self.ble.gatts_notify(data[0], self.tx, bytes((5, 0, 15 if self.down else 0)))
                elif d[:2] == b"\x01\x50":
                    self.colors += 1
                    self.color = (d[-3], d[-2], d[-1])
                elif d[:2] == ASK_STATE:
                    self.asked = True
                elif d[:2] in MUTES:
                    self.faults += 1
        except Exception:
            self.faults += 1

    def state(self, now):
        # Seconds are added up: ticks_ms alone wraps.
        return struct.pack(STATE, 0x7E, self.number, self.starts & 0xFFFF, self.ran & 0xFFFF,
                           self.lost & 0xFFFF, self.colors & 0xFFFF, self.cause & 255,
                           min(self.faults, 255))

    def _next(self, now):
        """0.9 to 2.4 s until the next press."""
        self.seed = (self.seed * 1103515245 + 12345) & 0x7FFFFFFF
        return time.ticks_add(now, 900 + (self.seed >> 8) % 1500)

    def step(self):
        now = time.ticks_ms()
        self.ran_at += max(0, time.ticks_diff(now, self.born))
        self.born = now
        while self.ran_at >= 1000:
            self.ran_at -= 1000
            self.ran += 1
        if self.conn is None:
            if not self.advertising and time.ticks_diff(now, self.wait) >= 0:
                try:
                    self.ble.gap_advertise(ADVERT_US, self.advert)
                    self.advertising = True
                except OSError:
                    self.faults += 1
                    self.wait = time.ticks_add(now, 500)
        else:
            self._play(now)
        if self.show:
            # Connected: the bar's color. Waiting for the bar: a short blue blink.
            self.show(self.color if self.conn is not None else
                      (0, 0, 255) if now % 2000 < 60 else None)

    def _play(self, now):
        conn = self.conn
        try:
            if self.asked:
                self.ble.gatts_notify(conn, self.tx, self.state(now))
                self.asked = False
            if time.ticks_diff(now, self.at) < 0:
                return
            down = 1 - self.down
            self.ble.gatts_notify(conn, self.tx, bytes((3, self.count, 15 if down else 0)))
        except OSError:
            self.at = time.ticks_add(now, 10)     # tried again, so no gap in the count
            return
        self.down = down
        self.count = (self.count + 1) & 255
        self.at = time.ticks_add(now, PRESS_MS) if down else self._next(now)


def count_start(path):
    """One more start, kept in flash."""
    n = 0
    for p in (path, path + ".old"):          # .old: power went away during a write
        try:
            with open(p) as f:
                n = max(n, int(f.read() or 0))
        except (OSError, ValueError):
            pass
    n += 1
    for p in (path + ".old", path):
        with open(p, "w") as f:
            f.write(str(n))
    return n


class Pixels:
    """neopixel.NeoPixel, for UIFlow builds that leave it out."""

    def __init__(self, pin, n):
        import machine
        pin.init(machine.Pin.OUT)
        self.pin, self.buf, self.send = pin, bytearray(n * 3), machine.bitstream

    def __setitem__(self, i, c):
        self.buf[i * 3:i * 3 + 3] = bytes((c[1], c[0], c[2]))

    def write(self):
        self.send(self.pin, 0, (400, 850, 800, 450), self.buf)


class Light:
    def __init__(self, kind):
        import machine
        pin, pixels, plain, self.on, low = KINDS[kind]
        for p in low:
            machine.Pin(p, machine.Pin.OUT).value(0)
        self.np = self.led = None
        self.was = 0
        if pin is not None:
            try:
                from neopixel import NeoPixel
            except ImportError:
                NeoPixel = Pixels
            self.np = NeoPixel(machine.Pin(pin), pixels)
            self.np.write()
        elif plain is not None:
            self.led = machine.Pin(plain, machine.Pin.OUT)
            self.led.value(1 - self.on)

    def __call__(self, color):
        if color == self.was:
            return
        self.was = color
        if self.np:
            self.np[0] = tuple([c // DIM for c in color]) if color else (0, 0, 0)
            self.np.write()
        elif self.led:
            self.led.value(self.on if color and any(color) else 1 - self.on)


def main(number, kind, root):
    import machine
    import ubluetooth
    if kind in ("wand", "proto", "c6"):           # XIAO C6: RF switch on, onboard antenna
        machine.Pin(3, machine.Pin.OUT).value(0)
        machine.Pin(14, machine.Pin.OUT).value(0)
    cause = machine.reset_cause()
    starts = count_start(root + "/stand_in.txt")
    try:
        machine.freq(80_000_000)         # lasts longer on a small battery
    except (ValueError, OSError):
        pass
    s = StandIn(ubluetooth.BLE(), ubluetooth.UUID, number, starts, cause, Light(kind))
    print(f"stand-in {number}, start {starts}")
    gc.collect()
    try:
        while True:
            s.step()
            time.sleep_ms(2)
    except Exception as e:               # not Ctrl-C: that must stop it
        with open(root + "/stand_in_error.txt", "a") as f:
            f.write(f"start {starts}: {e!r}\n")
        machine.reset()                  # counted as a restart
