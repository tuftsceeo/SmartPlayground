"""
pretend_splats.py -- one ESP32 board that acts as up to 4 Splats
================================================================
NOT VERIFIED ON HARDWARE. Runs from memory: link_limit.py starts it with "mpremote run",
nothing is saved on the board, and a reset brings the board's own program back.
Any ESP32 board with MicroPython and Bluetooth: written for the C6 and the S3.

It takes a new random address before each advert, as Espressif's ble_multi_conn_prph
example does, so one board can hold several connections. Only what the bar's driver uses
is imitated: the name, the two characteristics, the button question and the press
messages. Each pretend Splat presses itself. Byte 2 of a press message counts up, so the
bar's side can see that one is missing. Real Splats do not count.

It answers the button question at once; a real Splat takes about 130 ms.
Lines: "S ms links presses refused free gap", "F ms text" (a fault). gap = the longest
time between two colors that reached one of its Splats since the last S line, ms.
"""

import gc
import os
import time

COUNT = 4               # the laptop script changes this; stock firmware stops at 4
ADVERT_US = 100_000
PRESS_MS = 200          # how long each press lasts
# "Splat" is what the bar looks for; "PRET" tells the bench it is not a real one.
ADVERT = b"\x02\x01\x06\x06\x09Splat\x07\xff\xff\xffPRET"
MUTES = (b"\x02\x00", b"\x04\x00")


class Pretend:
    def __init__(self, ble, count, uuid, say=print):
        self.ble, self.count, self.say = ble, count, say
        self.links = {}          # connection -> [down, ms of the next change, counter, last color]
        self.gap = 0
        self.advertising = False
        self.wait = self.told = time.ticks_ms()
        self.presses = self.refused = 0
        self.faults = []         # from the interrupt
        self.seed = 7
        ble.active(True)
        ble.irq(self._irq)
        # fff3: write, with or without response. fff4: notify.
        service = (uuid(0xFFF0), ((uuid(0xFFF3), 0x0008 | 0x0004), (uuid(0xFFF4), 0x0010)))
        ((self.rx, self.tx),) = ble.gatts_register_services((service,))

    def _irq(self, event, data):
        try:
            if event == 1:           # the bar connected; the advert ends by itself
                self.links[data[0]] = [0, time.ticks_add(time.ticks_ms(), 2000), 0, None]
                self.advertising = False
            elif event == 2:
                self.links.pop(data[0], None)
            elif event == 3 and data[1] == self.rx:
                d = bytes(self.ble.gatts_read(self.rx))
                if d[:2] == b"\x05\x00":
                    down = self.links[data[0]][0]
                    self.ble.gatts_notify(data[0], self.tx, bytes((5, 0, 15 if down else 0)))
                elif d[:2] == b"\x01\x50":
                    k, now = self.links[data[0]], time.ticks_ms()
                    if k[3] is not None:
                        self.gap = max(self.gap, time.ticks_diff(now, k[3]))
                    k[3] = now
                elif d[:2] in MUTES:
                    self.faults.append("A MUTE COMMAND WAS SENT")
        except Exception as e:
            if len(self.faults) < 5:
                self.faults.append(f"{event}: {e!r}")

    def _next(self, now):
        """0.9 to 2.4 s until the next press."""
        self.seed = (self.seed * 1103515245 + 12345) & 0x7FFFFFFF
        return time.ticks_add(now, 900 + (self.seed >> 8) % 1500)

    def step(self):
        now = time.ticks_ms()
        if (not self.advertising and len(self.links) < self.count
                and time.ticks_diff(now, self.wait) >= 0):
            try:
                self.ble.config(addr_mode=1)     # a new random address
                self.ble.gap_advertise(ADVERT_US, ADVERT)
                self.advertising = True
            except OSError as e:
                self.say(f"F {now} advert refused with {len(self.links)} links: {e}")
                self.wait = time.ticks_add(now, 2000)
        for conn, k in list(self.links.items()):
            if time.ticks_diff(now, k[1]) < 0:
                continue
            down = 1 - k[0]
            try:
                self.ble.gatts_notify(conn, self.tx, bytes((3, k[2], 15 if down else 0)))
            except OSError:
                self.refused += 1        # tried again, so no gap in the count
                k[1] = time.ticks_add(now, 10)
                continue
            k[0] = down
            k[2] = (k[2] + 1) & 255
            self.presses += down
            k[1] = time.ticks_add(now, PRESS_MS) if down else self._next(now)
        while self.faults:
            self.say(f"F {now} {self.faults.pop(0)}")
        if time.ticks_diff(now, self.told) >= 2000:
            self.told = now
            gc.collect()
            free = gc.mem_free() if hasattr(gc, "mem_free") else -1
            self.say(f"S {now} {len(self.links)} {self.presses} {self.refused} {free} {self.gap}")
            self.gap = 0


def main():
    import ubluetooth
    if "C6" in os.uname().machine:
        import machine               # XIAO C6: RF switch on, onboard antenna
        machine.Pin(3, machine.Pin.OUT).value(0)
        machine.Pin(14, machine.Pin.OUT).value(0)
    try:                             # memory the board's own program may hold
        import network
        network.WLAN(network.STA_IF).active(False)
        ubluetooth.BLE().active(False)
    except (ImportError, OSError):
        pass
    gc.collect()
    p = Pretend(ubluetooth.BLE(), COUNT, ubluetooth.UUID)
    print("I", os.uname().release, os.uname().machine)
    while True:
        p.step()
        time.sleep_ms(1)


if __name__ == "__main__":
    main()
