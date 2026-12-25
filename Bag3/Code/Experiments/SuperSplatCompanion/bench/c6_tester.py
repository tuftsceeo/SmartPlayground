"""
c6_tester.py -- Bag3 experiment: super splat companion bench, BLE side
======================================================================
Runs on a XIAO ESP32-C6 with MicroPython v1.28.0, connected to one Splat.
Started by splat_bench.py through c6_boot.py; it never starts by itself.

It writes to the Splat directly, not through SplatLink, because the shipped
driver sleeps to keep 50 ms between writes. Each write's real send time is
reported. Only `fake` uses the shipped driver, unmodified.

Line commands in, and the line that ends each one:
  hello                      I {json}
  clock <n>                  K <n> <ticks_us>
  scan <ms>                  V {json}    Splats found, strongest first, by number
  conn <i> [min_us max_us]   J ok|<why>
  disc                       J off
  look                       U done      after U lines: services, values
  w <hex> <resp>             S <ticks_us> <took_us> <error>
  pair <id> <hexA> <hexB> <gap_us> <resp> <hold_ms> <hex,hex..>
                             P <id> <t1> <took1> <err1> <t2> <took2> <err2>
  fake <mode> <tap_ms> <gap_ms> <n> <volume>    X {json}
  unlock                     U unlocked  allows the untested commands
  hold                       J holding   keep the Splat awake without the laptop
  quit                       Q
A connected Splat gets a heartbeat whenever nothing was sent for 3 s: the user
reports that a Splat with about 2 minutes of BLE silence sleeps until it is
power-cycled. So a missing laptop does not end the connection either.
Any time: N <ticks_us> <handle> <hex>      notification from the Splat
          D <ticks_us> <handle> <status>   answer to a write with response
          L <text>                         link events
          E <what>
<resp> is 1 for a write with response, 0 for without (as the driver sends).
"""

import gc
import json
import os
import select
import sys
import time

import ubluetooth

SERVICE = ubluetooth.UUID(0xFFF0)
NOTIFY = ubluetooth.UUID(0xFFF4)
WRITE = ubluetooth.UUID(0xFFF3)

# Two command bytes -> total length. From SplatCompanions/lib/ble_splat.py.
KNOWN = {b"\x01\x00": 2, b"\x03\x00": 2, b"\x05\x00": 2,    # keepAlive allLEDsOff readSwitches
         b"\x01\x10": 3, b"\x00\x20": 4,                    # setVolume playSound
         b"\x01\x50": 7, b"\x00\x40": 6, b"\x01\x40": 6}    # setLEDs noteOn noteOff
UNTESTED = {b"\x06\x00": 2, b"\x00\x10": 3, b"\x01\x20": 4,  # readBattery identifySplat playRecordedSound
            b"\x01\x60": 8, b"\x01\x70": 9}                 # playLEDSequence flashLEDs
# soundOff (02 00) and allTasksOff (04 00) mute the Splat persistently. They
# are in neither table, so check() refuses them.

NOTE_ON = b"\x00\x40"
NOTE_OFF = b"\x01\x40"
NOTE_MAX_MS = 1500          # a note still on after this is stopped here
CLEAN_GAP_MS = 100          # spacing of the tidy-up writes after a pair
HOST_QUIET_MS = 120000      # laptop gone: lights off, hold the Splat without it
HOLD_MAX_MS = 3 * 3600000   # then disconnect and stop
IDLE_MS = 3000              # heartbeat after this long without a write
LOG_MAX = 200


class Tester:
    def __init__(self):
        self.ble = ubluetooth.BLE()
        self.ble.irq(self._irq)
        self.log = []
        self.lost = 0
        self.found = {}
        self.order = []
        self.conn = None
        self.want = None
        self.step = 0           # events of the running discovery or read
        self.services = []
        self.chars = []
        self.descs = []
        self.value = None
        self.tx = self.rx = None
        self.notes = {}         # noteOn data -> ticks_ms it started
        self.unlocked = False
        self.wrote = time.ticks_ms()
        self.beats = 0
        self.away = False       # holding the Splat, nobody listening
        self.again = None       # arguments of the last good connect
        self.done = False
        self.heard = time.ticks_ms()

    # ─── BLE events ───────────────────────────

    def _put(self, *item):
        if len(self.log) < LOG_MAX:
            self.log.append(item)
        else:
            self.lost += 1

    def _irq(self, event, data):
        now = time.ticks_us()
        if event == 5:          # scan result
            addr_type, addr, _, rssi, adv = data
            if self._name(adv) == "Splat":
                self.found[bytes(addr)] = (rssi, addr_type)
        elif event == 7:        # connected
            self.conn = data[0]
            self._put("L", now, "connected")
        elif event == 8:        # disconnected, or a connect attempt that failed
            self.conn = self.tx = self.rx = None
            self.want = False
            self._put("L", now, "disconnected")
        elif event == 9:
            self.services.append((data[1], data[2], ubluetooth.UUID(data[3])))
        elif event == 11:
            self.chars.append((data[2], data[3], ubluetooth.UUID(data[4])))
        elif event == 13:
            self.descs.append((data[1], ubluetooth.UUID(data[2])))
        elif event == 15:
            self.value = bytes(data[2])
        elif event in (10, 12, 14, 16):
            self.step += 1
            if event == 16 and data[2]:
                self.value = data[2]
        elif event == 17:
            self._put("D", now, data[1], data[2])
        elif event in (18, 19):
            self._put("N", now, data[1], bytes(data[2]))
        elif event == 27:
            self._put("L", now, "interval %d us, latency %d, status %d"
                      % (data[1] * 1250, data[2], data[4]))

    @staticmethod
    def _name(adv):
        i = 0
        while i + 1 < len(adv) and adv[i]:
            if adv[i + 1] in (8, 9):
                try:
                    return bytes(adv[i + 2:i + 1 + adv[i]]).decode()
                except UnicodeError:
                    return None
            i += 1 + adv[i]
        return None

    def flush(self):
        """Print logged events. Never called between the writes of a pair."""
        if not self.log:
            return
        log, self.log = self.log, []
        if self.away:
            return
        for e in log:
            if e[0] == "N":
                print("N %d %d %s" % (e[1], e[2], e[3].hex()))
            elif e[0] == "D":
                print("D %d %d %d" % (e[1], e[2], e[3]))
            else:
                print("L %d %s" % (e[1], e[2]))
        if self.lost:
            print("E %d events lost, log full" % self.lost)
            self.lost = 0

    def pause(self, ms):
        """Wait while events keep printing."""
        end = time.ticks_add(time.ticks_ms(), ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            self.flush()
            time.sleep_ms(1)

    # ─── Connection ───────────────────────────

    def scan(self, ms):
        self.found = {}
        self.ble.gap_scan(ms, 30000, 30000)
        self.pause(ms + 200)
        self.order = sorted(self.found, key=lambda a: -self.found[a][0])
        print("V " + json.dumps([{"i": i, "rssi": self.found[a][0]}
                                 for i, a in enumerate(self.order)]))

    def _steps(self, start, timeout=5000):
        """Run one discovery or read call and wait for its DONE event."""
        self.step = 0
        start()
        t = time.ticks_ms()
        while not self.step and self.conn is not None:
            if time.ticks_diff(time.ticks_ms(), t) > timeout:
                return False
            time.sleep_ms(1)
        return self.conn is not None

    def connect(self, i, interval):
        if self.conn is not None:
            self.disconnect()
        addr = self.order[i]
        self.want = True
        self.ble.gap_connect(self.found[addr][1], addr, 10000, *interval)
        t = time.ticks_ms()
        while self.conn is None and self.want and time.ticks_diff(time.ticks_ms(), t) < 11000:
            time.sleep_ms(5)
        if self.conn is None:
            print("J no connection")
            return
        self.services = []
        self.chars = []
        if not self._steps(lambda: self.ble.gattc_discover_services(self.conn)):
            print("J service list failed")
            return
        for start, end, uuid in self.services:
            if uuid == SERVICE:
                self._steps(lambda: self.ble.gattc_discover_characteristics(self.conn, start, end))
        for handle, _, uuid in self.chars:
            if uuid == WRITE:
                self.tx = handle
            elif uuid == NOTIFY:
                self.rx = handle
        if self.tx is None or self.rx is None:
            print("J Splat service not found")
            return
        # As the driver does: the subscribe setting sits right after the value.
        self.ble.gattc_write(self.conn, self.rx + 1, b"\x01\x00")
        self.pause(200)
        self.again = (i, interval)
        self.wrote = time.ticks_ms()
        print("J ok")

    def disconnect(self):
        if self.conn is None:
            return
        self.ble.gap_disconnect(self.conn)
        t = time.ticks_ms()
        while self.conn is not None and time.ticks_diff(time.ticks_ms(), t) < 3000:
            time.sleep_ms(5)

    def look(self):
        """List everything and read what is readable. Writes nothing."""
        for start, end, uuid in self.services:
            print("U service %d-%d %s" % (start, end, uuid))
            self.chars = []
            self._steps(lambda: self.ble.gattc_discover_characteristics(self.conn, start, end))
            chars = self.chars
            self.descs = []
            if end > start:
                self._steps(lambda: self.ble.gattc_discover_descriptors(self.conn, start, end))
            for handle, props, uuid in chars:
                can = [n for bit, n in ((2, "read"), (4, "write-no-response"), (8, "write"),
                                        (16, "notify"), (32, "indicate")) if props & bit]
                print("U  characteristic %d %s %s" % (handle, uuid, ",".join(can)))
                if props & 2:
                    self.read(handle)
            for handle, uuid in self.descs:
                print("U  attribute %d %s" % (handle, uuid))
        print("U done")

    def read(self, handle):
        self.value = None
        ok = self._steps(lambda: self.ble.gattc_read(self.conn, handle))
        v = self.value
        if ok and isinstance(v, bytes):
            print("U  value %d %s %r" % (handle, v.hex(), v))
        else:
            print("U  value %d not read (status %s)" % (handle, v if ok else "timeout"))

    # ─── Writes ───────────────────────────────

    def check(self, data):
        head = data[:2]
        size = KNOWN.get(head) or (UNTESTED.get(head) if self.unlocked else None)
        if size != len(data):
            raise ValueError("refused command %s" % data.hex())
        return data

    def write(self, data, resp):
        """One checked write. Returns (ticks_us just before it, time it took, error)."""
        t = time.ticks_us()
        try:
            self.ble.gattc_write(self.conn, self.tx, data, resp)
            err = 0
        except (OSError, TypeError) as e:       # TypeError: the link just dropped
            err = e.args[0] if isinstance(e, OSError) and e.args else -1
        took = time.ticks_diff(time.ticks_us(), t)
        self.wrote = time.ticks_ms()
        if data[:2] == NOTE_ON:
            self.notes[data[2:]] = time.ticks_ms()
        elif data[:2] == NOTE_OFF and not err:
            self.notes.pop(data[2:], None)
        return t, took, err

    def notes_off(self, older_than=0):
        for n in list(self.notes):
            if time.ticks_diff(time.ticks_ms(), self.notes[n]) < older_than:
                continue
            for _ in range(5):
                if self.conn is None or not self.write(NOTE_OFF + n, 0)[2]:
                    break
                time.sleep_ms(20)
            self.notes.pop(n, None)

    def pair(self, a):
        first, second = self.check(bytes.fromhex(a[2])), self.check(bytes.fromhex(a[3]))
        gap, resp, hold = int(a[4]), int(a[5]), int(a[6])
        clean = [self.check(bytes.fromhex(h)) for h in a[7].split(",")]
        if not 0 < gap <= 1000000 or not 0 <= hold <= 1000:
            raise ValueError("gap or hold out of range")
        self.flush()
        gc.collect()                # so no collection falls between the two writes
        try:
            r1 = self.write(first, resp)
            due = time.ticks_add(r1[0], gap)
            left = time.ticks_diff(due, time.ticks_us())
            if left > 3000:
                time.sleep_ms(left // 1000 - 2)
            while time.ticks_diff(due, time.ticks_us()) > 0:
                pass
            r2 = self.write(second, resp)
            time.sleep_ms(hold)
            for c in clean:
                self.write(c, 0)
                time.sleep_ms(CLEAN_GAP_MS)
        finally:
            self.notes_off()
        self.flush()
        print("P %s %d %d %d %d %d %d" % ((a[1],) + r1 + r2))

    # ─── Fake taps through the shipped driver ─

    def fake(self, mode, tap, gap, n, volume):
        """Feed n made-up taps to the shipped driver on the live link and count
        the presses a game sees. The Splat's own button is ignored meanwhile."""
        import random
        import machine
        import ble_splat
        import splat_link
        import splat_api
        check, notes = self.check, self.notes
        count = [0, 0]                          # writes tried, writes refused by the stack

        class Link(splat_link.SplatLink):
            down = 0

            def _process_notification(self, buf):
                # A readSwitches answer carries the made-up button, not the real one.
                if len(buf) == 3 and buf[0] == 3:
                    self._handle_button(self.down)

            def _write_command(self, data):
                check(bytes(data))              # never soundOff / allTasksOff
                ok = splat_link.SplatLink._write_command(self, data)
                count[0] += 1
                if not ok:
                    count[1] += 1
                elif data[:2] == NOTE_ON:       # so a crash here still ends the note
                    notes[bytes(data[2:])] = time.ticks_ms()
                elif data[:2] == NOTE_OFF:
                    notes.pop(bytes(data[2:]), None)
                return ok

        class Hub:
            pass

        plan = []
        for _ in range(n):
            plan.append((1, tap))
            plan.append((0, int(gap * (0.5 + random.random()))))
        pos = [0]
        timer = machine.Timer(0)

        def edge(_):
            i = pos[0]
            if i >= len(plan):
                return
            pos[0] = i + 1
            link.down = plan[i][0]
            link._handle_button(link.down)
            timer.init(mode=machine.Timer.ONE_SHOT, period=plan[i][1], callback=edge)

        splat_api.SOUND_VOLUME = volume
        seen = rel = longest = 0
        link = Link()                           # takes over the BLE events
        try:
            link._conn_handle, link._tx_char_handle, link._rx_char_handle = self.conn, self.tx, self.rx
            link.connected = True
            link.state = splat_link.ST_READY
            link.scan_gate = lambda _: False    # after a drop: stop, do not reconnect
            hub = Hub()
            hub.links = [link]
            game = splat_api.SplatGroup(hub)
            t0 = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), t0) < 500:
                game.poll()
                time.sleep_ms(1)
            edge(None)
            last = None
            while link.connected:
                t = time.ticks_ms()
                ev = game.poll()
                if ev == "press":
                    seen += 1
                    if mode == "colour":
                        game.play(["turnred", "cat"])
                    elif mode == "piano":       # Splat Piano's own order and sleeps
                        game.off()
                        time.sleep_ms(150)
                        game.note("note_c", hold=True)
                        time.sleep_ms(30)
                        game.color("turnred")
                elif ev == "release":
                    rel += 1
                time.sleep_ms(20 if mode == "piano" else 1)
                longest = max(longest, time.ticks_diff(time.ticks_ms(), t))
                if pos[0] >= len(plan):
                    if last is None:
                        last = time.ticks_ms()
                    elif time.ticks_diff(time.ticks_ms(), last) > 1000:
                        break
            game.off()
        finally:
            timer.deinit()
            self.ble.irq(self._irq)
        # A link that dropped while the driver held the events needs noticing here.
        try:
            self.ble.gattc_write(self.conn, self.tx, b"\x05\x00")
            up = link._conn_handle is not None
        except OSError:
            up = False
        if not up:
            self.conn = self.tx = self.rx = None
        print("X " + json.dumps({
            "mode": mode, "tap_ms": tap, "gap_ms": gap, "sent": pos[0] // 2, "asked": n,
            "seen": seen, "releases": rel, "longest_loop_ms": longest, "writes": count[0],
            "writes_refused": count[1], "raw_queue_dropped": link.events_dropped, "link_up": up}))

    # ─── Keeping the Splat awake ──────────────

    def hold(self):
        if self.conn is not None:
            self.write(b"\x03\x00", 0)
        self.away = True

    def beat(self):
        """What the shipped driver sends while idle, less often."""
        if self.conn is None:
            if self.away and self.again:
                self.connect(*self.again)       # tries for up to 11 s
        elif time.ticks_diff(time.ticks_ms(), self.wrote) > IDLE_MS:
            self.beats += 1
            self.write(b"\x05\x00" if self.beats % 4 else b"\x01\x00", 0)

    # ─── Main loop ────────────────────────────

    def hello(self):
        u = os.uname()
        print("I " + json.dumps({"tool": "c6_tester", "period": time.ticks_add(0, -1) + 1,
                                 "micropython": u.release, "machine": u.machine}))

    def handle(self, line):
        a = line.split()
        if not a:
            return
        c = a[0]
        self.away = False
        try:
            if c == "hello":
                self.hello()
            elif c == "clock":
                print("K %s %d" % (a[1], time.ticks_us()))
            elif c == "scan":
                self.scan(int(a[1]))
            elif c == "conn":
                self.connect(int(a[1]), [int(x) for x in a[2:4]])
            elif c == "disc":
                self.disconnect()
                self.again = None
                print("J off")
            elif c == "hold":
                print("J holding")
                self.hold()
            elif c == "unlock":
                self.unlocked = True
                print("U unlocked")
            elif c == "quit":
                self.done = True
            elif c in ("look", "w", "pair", "fake") and self.conn is None:
                print("E %s: not connected" % c)
            elif c == "look":
                self.look()
            elif c == "w":
                print("S %d %d %d" % self.write(self.check(bytes.fromhex(a[1])), int(a[2])))
            elif c == "pair":
                self.pair(a)
            elif c == "fake":
                self.fake(a[1], int(a[2]), int(a[3]), int(a[4]), int(a[5]))
        except Exception as e:
            print("E %s: %s %s" % (c, type(e).__name__, e))
        self.heard = time.ticks_ms()

    def run(self):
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
                    elif ch and ch >= " " and len(line) < 200:
                        line += ch
                self.flush()
                if self.notes:
                    self.notes_off(NOTE_MAX_MS)
                self.beat()
                quiet = time.ticks_diff(time.ticks_ms(), self.heard)
                if quiet > HOLD_MAX_MS:
                    break
                if quiet > HOST_QUIET_MS and not self.away:
                    self.hold()
                time.sleep_ms(1)
        finally:
            self.notes_off()
            if self.conn is not None:
                self.write(b"\x03\x00", 0)
                time.sleep_ms(100)
            self.disconnect()
            print("Q")
