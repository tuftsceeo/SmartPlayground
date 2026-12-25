# Splat Bar bench: the spare ESP32's side of start_delay.py. Sent over USB, never saved.
# The radio takes its memory before anything else is loaded.
ANTENNA = 0      # XIAO C6: 0 = onboard, 1 = external (u.FL)
import os
if "C6" in os.uname().machine:
    import machine
    machine.Pin(3, machine.Pin.OUT).value(0)
    machine.Pin(14, machine.Pin.OUT).value(ANTENNA)
import network
import espnow
network.WLAN(network.STA_IF).active(True)
NOW = espnow.ESPNow()
NOW.config(rxbuf=4096)
NOW.active(True)
import json
import select
import sys
import time

ALL = b"\xff" * 6
# As long as a bar message. A type no device knows, so nothing acts on it.
TRAFFIC = json.dumps({"type": "bench_traffic", "x": "." * 91})


class Traffic:
    """Commands: rate N (broadcasts a second), poll, start MAC GAME, stop MAC.
    Lines, t = ms: W MAC KIND GAME (a wand answered), S t ok (Start sent; ok = the wand's
    radio confirmed it), N t sent refused (each second)."""

    def __init__(self, now, read, say=print):
        self.now, self.read, self.say = now, read, say
        self.gap = self.sent = self.refused = 0
        self.next = self.told = self.heard = time.ticks_ms()
        now.add_peer(ALL)
        say("I " + os.uname().machine)

    def to(self, mac, msg):
        mac = bytes([int(x, 16) for x in mac.split(":")])
        try:
            self.now.add_peer(mac)
        except OSError:
            pass                        # known already
        try:
            return bool(self.now.send(mac, json.dumps(msg)))
        except OSError:
            return False

    def command(self, a):
        if a[0] == "rate":
            n = int(a[1])
            self.gap = 1000 // n if n else 0
            self.next = time.ticks_ms()
        elif a[0] == "poll":
            self.now.send(ALL, '{"type": "status_poll"}', False)
        elif a[0] == "start":
            ok = self.to(a[1], {"type": "start_game", "name": a[2]})
            self.say(f"S {time.ticks_ms()} {1 if ok else 0}")
        elif a[0] == "stop":
            self.to(a[1], {"type": "stop"})

    def step(self):
        now = time.ticks_ms()
        line = self.read()
        if line is not None:
            self.heard = now
            if line.strip(" ."):
                self.command(line.split())
        if self.gap and time.ticks_diff(now, self.next) >= 0:
            self.next = time.ticks_add(now, self.gap)
            try:
                self.now.send(ALL, TRAFFIC, False)
                self.sent += 1
            except OSError:
                self.refused += 1
        mac, msg = self.now.recv(0)
        if msg and b"status_report" in msg:
            try:
                d = json.loads(msg)
                self.say("W %s %s %s" % (":".join(["%02X" % b for b in mac]), d.get("kind"), d.get("r")))
            except ValueError:
                pass
        if time.ticks_diff(now, self.told) >= 1000:
            self.told = now
            self.say(f"N {now} {self.sent} {self.refused}")
        return time.ticks_diff(now, self.heard) < 20000      # else the laptop is gone


def main():
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    buf = []

    def read():
        while poll.poll(0):
            c = sys.stdin.read(1)
            if c in "\r\n":
                line = "".join(buf)
                buf.clear()
                return line
            buf.append(c)
    t = Traffic(NOW, read)
    while t.step():
        time.sleep_ms(1)


if __name__ == "__main__":
    main()
