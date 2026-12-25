"""
fake_air.py -- ESP-NOW between a bar and many wands
===================================================
Import after fakes. Each device has the shared ESPNowManager (SplatCompanions/lib)
on a made-up radio. Messages may be lost, doubled and held back, so that they overtake
each other; how often is chosen by the test, not measured. Rules from the ESP-NOW docs:
20 peers, 250 bytes, and only a peer can be sent to directly.
"""

import sys
from fakes import Random, clock

BROADCAST = b"\xff" * 6
RX_BYTES = 4096          # espnow_manager's receive buffer
MAX_BYTES = 240          # our own limit


class Pin:
    OUT = 1

    def __init__(self, *a):
        pass

    def value(self, v=None):
        pass


class WLAN:
    mac = None               # of the device that is being built

    def __init__(self, *a):
        pass

    def active(self, *a):
        return True

    def config(self, what):
        return WLAN.mac


class Module:
    pass


sys.modules["machine"].Pin = Pin
sys.modules["network"] = network = Module()
network.WLAN, network.STA_IF = WLAN, 0
sys.modules["espnow"] = Module()
from espnow_manager import ESPNowManager, mac_bytes_to_str


class Air:
    def __init__(self, lost=0, twice=0, late=0, seed=1):
        self.lost, self.twice, self.late = lost, twice, late     # percent
        self.rnd = Random(seed)
        self.radios = []
        self.sent = 0
        self.us = 0              # time on the air
        self.longest = 0
        self.stop = None         # stop(sender, receiver, text): True = never arrives

    def percent(self, p):
        return self.rnd.below(100) < p

    def carry(self, sender, mac, text):
        """True if a receiver's radio got it."""
        self.sent += 1
        # 1 Mbit/s: preamble 192 us, about 43 bytes around the text, 300 us between frames.
        self.us += 492 + (len(text) + 43) * 8
        self.longest = max(self.longest, len(text))
        if len(text) > MAX_BYTES:
            raise ValueError(f"message of {len(text)} bytes: {text}")
        got = False
        for r in self.radios:
            if r is sender or not r.on or mac not in (BROADCAST, r.mac):
                continue
            if self.stop and self.stop(sender, r, text):
                continue
            for _ in range(2 if self.percent(self.twice) else 1):
                if self.percent(self.lost):
                    continue
                got = True
                wait = self.rnd.below(150) if self.percent(self.late) else 1
                if sum([len(m[3]) + 12 for m in r.box]) + len(text) + 12 <= RX_BYTES:
                    r.box.append((clock.ticks_ms() + wait, self.sent, sender.mac, text))
                else:
                    r.dropped += 1
        return got


class Radio:
    """The espnow.ESPNow of one device. near: signal at any receiver."""

    def __init__(self, air, mac, near=-50):
        self.air, self.mac, self.near = air, mac, near
        self.on = True
        self.box = []
        self.peers = [BROADCAST]
        self.dropped = 0
        self.busy = 0            # refuse this many sends
        self.peers_table = {}
        air.radios.append(self)

    def add_peer(self, mac):
        if mac in self.peers:
            raise OSError(-12395)
        if len(self.peers) >= 20:
            raise OSError(-12392)
        self.peers.append(mac)

    def del_peer(self, mac):
        if mac not in self.peers:
            raise OSError(-12393)
        self.peers.remove(mac)

    def send(self, mac, text, sync=True):
        if mac not in self.peers:
            raise OSError(-12393)
        if self.busy:
            self.busy -= 1
            raise OSError(-12391)
        return self.air.carry(self, mac, text.encode()) or not sync

    def irecv(self, timeout):
        now = clock.ticks_ms()
        first = None
        for m in self.box:
            if m[0] <= now and (first is None or m[:2] < first[:2]):
                first = m
        if first is None:
            return None, None
        self.box.remove(first)
        for r in self.air.radios:
            if r.mac == first[2]:
                self.peers_table[first[2]] = [r.near, now]
        return first[2], first[3]


def device(air, n, cls=None, near=-50):
    """An ESPNowManager of its own, with address number n."""
    WLAN.mac = bytes([0x58, 0xE6, 0xC5, 0, n >> 8, n & 255])
    mgr = ESPNowManager()
    mgr.enow = Radio(air, WLAN.mac, near)
    mgr._active = True
    mgr._own_mac_str = mac_bytes_to_str(WLAN.mac)
    mgr.cls = cls
    return mgr
