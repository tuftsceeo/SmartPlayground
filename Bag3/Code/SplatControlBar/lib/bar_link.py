"""
bar_link.py -- the serial link between the two boards
=====================================================
NOT VERIFIED ON HARDWARE. Both boards run this file.

Frame: A5 5A, type, sequence, length, data (0-128), CRC-16 (low byte first).
Anything else on the wire fails a check and is skipped.

send() is for messages that must arrive, in order: they are repeated until the
other board acknowledges them, and a repeat is delivered once. send_now() is
for messages the next one replaces (STATE). HELLO carries each board's random
boot number, so either board notices that the other restarted.
"""

import os
import time
import bar_config as cfg

VERSION = 1
MAX_DATA = 128

HELLO, ACK, SPOTS, CMD, EVENT, STATE = 1, 2, 3, 4, 5, 6

_CRC = tuple(((n << 12) ^ (n << 5) ^ n) & 0xFFFF for n in range(16))


def crc16(data):
    """CRC-16/CCITT-FALSE."""
    c = 0xFFFF
    for b in data:
        c = ((c << 4) & 0xFFFF) ^ _CRC[(c >> 12) ^ (b >> 4)]
        c = ((c << 4) & 0xFFFF) ^ _CRC[(c >> 12) ^ (b & 15)]
    return c


def frame(kind, seq, data=b""):
    body = bytes([kind, seq, len(data)]) + data
    c = crc16(body)
    return b"\xA5\x5A" + body + bytes([c & 255, c >> 8])


class Parser:
    def __init__(self):
        self._buf = b""
        self.bad = 0             # false starts and broken frames skipped

    def feed(self, data):
        """List of (type, sequence, data) completed by these bytes."""
        buf = self._buf + data
        out = []
        at = 0
        while True:
            i = buf.find(b"\xA5", at)
            if i < 0:
                at = len(buf)
                break
            at = i
            left = len(buf) - i
            if left < 2:
                break
            if buf[i + 1] != 0x5A:
                at = i + 1
                continue
            if left < 5:
                break
            n = buf[i + 4]
            end = i + 7 + n
            if n <= MAX_DATA and end > len(buf):
                break
            if n > MAX_DATA or crc16(buf[i + 2:end - 2]) != buf[end - 2] | buf[end - 1] << 8:
                self.bad += 1
                at = i + 1       # a real frame may start inside this one
                continue
            out.append((buf[i + 2], buf[i + 3], buf[i + 5:end - 2]))
            at = end
        self._buf = buf[at:]
        return out


def open_uart():
    import machine
    return machine.UART(cfg.LINK_UART, cfg.LINK_BAUD, tx=cfg.LINK_TX, rx=cfg.LINK_RX,
                        txbuf=2048, rxbuf=cfg.LINK_RX_BUFFER)


class Link:
    """uart: .any(), .read(n), .write(bytes). limit: the Splats this board can
    hold (0 on the main board)."""

    def __init__(self, uart, limit=0):
        self.uart = uart
        self.limit = limit
        self.boot = 0
        while not self.boot:
            self.boot = int.from_bytes(os.urandom(2), "little")
        self.peer_boot = 0
        self.peer_limit = 0
        self.peer_version = None
        self.up = False
        self.restarts = 0        # times the other board came back with a new boot number
        self.resends = 0
        self._parser = Parser()
        self._queue = []         # (type, data, key), oldest first
        self._sent = 0           # how many at the front of the queue are on the wire
        self._base = 0           # sequence of the oldest one
        self._expect = 0         # next sequence wanted from the other board
        self._sent_at = 0
        self._heard_at = time.ticks_ms()
        self._hello_at = None

    # ─── Sending ───

    def _write(self, kind, seq, data):
        self.uart.write(frame(kind, seq, data))

    def send(self, kind, data, key=None):
        """Queue a message that must arrive. One with the same key that has not
        gone out yet is replaced, so the newest color wins. False when the
        link is down or the queue is full."""
        if len(data) > MAX_DATA:
            raise ValueError("link: message too long")
        if not self.up:
            return False
        if key is not None:
            for i in range(self._sent, len(self._queue)):
                if self._queue[i][2] == key:
                    del self._queue[i]       # and queue the new one last, in order
                    break
        if len(self._queue) >= cfg.LINK_QUEUE_MAX:
            return False
        self._queue.append((kind, data, key))
        return True

    def send_now(self, kind, data):
        """Send once, without acknowledgment."""
        if self.up:
            self._write(kind, 0, data)

    def waiting(self):
        return len(self._queue)

    def unheard(self, key):
        """Is a message with this key still waiting, or not acknowledged?"""
        return any([x[2] == key for x in self._queue])

    def _hello(self):
        self._hello_at = time.ticks_ms()
        self._write(HELLO, 0, bytes([
            VERSION, self.limit, self.boot & 255, self.boot >> 8,
            self.peer_boot & 255, self.peer_boot >> 8]))

    def _pump(self, now):
        if self._sent and time.ticks_diff(now, self._sent_at) >= cfg.LINK_RESEND_MS:
            self.resends += self._sent
            self._sent = 0
        while self._sent < min(len(self._queue), cfg.LINK_WINDOW):
            kind, data, _key = self._queue[self._sent]
            self._write(kind, (self._base + self._sent) & 255, data)
            self._sent += 1
            self._sent_at = now

    # ─── Receiving ───

    def _on_hello(self, d, out):
        if len(d) < 6:
            return
        self.peer_version, self.peer_limit = d[0], d[1]
        boot = d[2] | d[3] << 8
        if boot != self.peer_boot:
            # A new boot on the other side: both start counting from 0 again.
            if self.peer_boot:
                self.restarts += 1
            self.peer_boot = boot
            self.up = False
            self._queue = []
            self._sent = self._base = self._expect = 0
            self._hello()
        if d[4] | d[5] << 8 == self.boot and d[0] == VERSION and not self.up:
            self.up = True
            self._hello()
            out.append(("up", b""))

    def _on_ack(self, seq):
        done = (seq - self._base) & 255
        if 0 < done <= self._sent:
            del self._queue[:done]
            self._base = seq
            self._sent -= done
            self._sent_at = time.ticks_ms()

    def poll(self):
        """Service the link; list of (type, data) received. ("up", b"") means
        the link just came up, after a start, a restart or a silence: send
        everything the other board needs, because send() refused messages
        while it was down. Call every loop pass."""
        out = []
        n = self.uart.any()
        data = self.uart.read(min(n, 512)) if n else None
        ack = False
        for kind, seq, d in self._parser.feed(data) if data else ():
            self._heard_at = time.ticks_ms()
            if kind == HELLO:
                self._on_hello(d, out)
            elif not self.up:
                continue
            elif kind == ACK:
                self._on_ack(seq)
            elif kind == STATE:
                out.append((kind, d))
            else:
                ack = True
                if seq == self._expect:
                    self._expect = (seq + 1) & 255
                    out.append((kind, d))
        now = time.ticks_ms()
        if self.up and time.ticks_diff(now, self._heard_at) >= cfg.LINK_SILENT_MS:
            self.up = False
        if ack:
            self._write(ACK, self._expect, b"")
        if self.up:
            self._pump(now)
        # Never skipped for other traffic: a board that is down comes back up only by a HELLO.
        if self._hello_at is None or time.ticks_diff(now, self._hello_at) >= cfg.LINK_HELLO_MS:
            self._hello()
        return out


# ─── What the messages carry ──────────────────

NO_SPLAT = bytes(6)


def pack_spots(addrs):
    """12 addresses of 6 bytes, or None for a free spot."""
    return b"".join([a or NO_SPLAT for a in addrs])


def unpack_spots(d):
    return [None if d[i:i + 6] == NO_SPLAT else d[i:i + 6] for i in range(0, len(d), 6)]


ALL = 255       # a CMD or EVENT that is about no spot


def pack_cmd(spot, name, option=None):
    """What bar_splats does with a spot: a name of splat_api, "note_off", "unpair" or
    "reset". With ALL: "mark" (option a number)."""
    return bytes([spot]) + (f"{name} {option}" if option is not None else name).encode()


def unpack_cmd(d):
    name, _, option = d[1:].decode().partition(" ")
    return d[0], name, option or None


def pack_event(spot, pressed, count):
    return bytes([spot, 1 if pressed else 0, count & 255])


def unpack_event(d):
    return d[0], bool(d[1]), d[2]


LINK_STATES = ("free", "looking", "ready", "error")


def pack_state(spot, state, pressed, count, leds):
    """One spot per message: 14 LEDs are 42 bytes, so 12 spots don't fit in one."""
    return bytes([spot, LINK_STATES.index(state), 1 if pressed else 0, count & 255]) + leds


def unpack_state(d):
    return d[0], LINK_STATES[d[1]], bool(d[2]), d[3], d[4:46]
