"""
bar_splats.py -- the bar's Splats: one radio, one spot per Splat
================================================================
NOT VERIFIED ON HARDWARE. Runs on the Bluetooth board. Uses the shared driver as
it is (SplatCompanions/lib: ble_splat, splat_link, splat_api) and takes the place
of its splat_hub, which stops searching while any Splat is connected.

- A new Splat gets the lowest free spot, in the order they are found, and keeps
  it. When it comes back it goes to that spot. With no spot free, it gets the spot of
  the Splat that is away longest, TAKE_SPOT_MS at least, and that one is forgotten.
- The radio searches as long as a Splat is missing or a free spot may be
  filled, lightly while others are connected (bar_config SEARCH_LIGHT).
- A connect starts only for a Splat heard a moment ago. A sleeping Splat sends
  nothing, so it is never tried and holds nobody up. One connect at a time.
- "unpair" frees a spot. Its Splat is then left alone for a while, or it would take a
  free spot again at once.
- service() must run every loop, and never sleeps. next_press() hands out every
  press and release, each Splat's in order. changes lists what happened to the
  links, oldest first.

The Bluetooth stack cannot search while a connect is pending, and reports a
failed connect with an empty address, so this file remembers whose it was.
"""

import errno
import time

import bar_config as cfg
import splat_link
from splat_api import ANIMAL_SOUNDS, COLOR_RGB, LED_PARTS, NOTE_VALUES, Splat
from splat_link import SplatLink, ST_CONNECTING, ST_SETTLING

SEEN_MAX = 8        # adverts waiting for service()
NOBODY = b"\0\0\0\0\0\0"
LONG_AGO_MS = 60_000
DAY_MS = 86_400_000
LET_GO_MS = 100     # after a refused disconnect


class BarLink(SplatLink):
    """SplatLink that drops a connection whose button messages could not be
    turned on. It would light up but never report a press."""

    def __init__(self, loose):
        super().__init__()
        self._loose = loose
        self.last_note = None        # the last note started: 4 bytes

    def _subscribe_to_notifications(self):
        try:
            self._ble.gattc_write(self._conn_handle, self._rx_char_handle + 1, b"\x01\x00")
        except OSError:
            self._loose.append(self._conn_handle)

    def _teardown(self):
        # Not left to the driver: it forgets a connection whose disconnect is refused.
        if self._conn_handle is not None:
            self._loose.append(self._conn_handle)
            self._conn_handle = None
        super()._teardown()


class BarSplats:
    def __init__(self, limit=cfg.SPLAT_LIMIT):
        # The driver reads these when it uses them. This board runs nothing else.
        splat_link.DIRECT_CONNECT_MS = cfg.CONNECT_MS
        splat_link.CONNECT_TIMEOUT_MS = cfg.READY_MS
        splat_link.RETRY_BACKOFF_MS = 0      # RETRY_MS here decides
        self._loose = []             # connections to be closed
        self._loose_at = 0
        self.links = [BarLink(self._loose) for _ in range(limit)]
        self.splats = [Splat(link) for link in self.links]
        for link in self.links:
            link.scan_gate = self._may_connect
        self.pairing = True          # may a new Splat take a free spot?
        self.changes = []            # (spot, "new" | "back" | "lost")
        self._was_ready = [False] * limit
        self._worked = [False] * limit   # has been connected on this spot
        self.leds = [bytearray(42) for _ in range(limit)]    # what each Splat shows, RGB
        self._leaving = {}           # spot -> (ticks_ms to disconnect at the latest, free it?)
        self._left_alone = {}        # addr -> ticks_ms when it was disconnected
        self._away_since = [None] * limit
        self._gone_at = [0] * limit  # the same, also for a saved Splat never here since the start
        self._before = [None] * limit    # whose spot a new Splat is trying to get
        self._tried = {}             # addr -> [ticks_ms of the last try, failures]
        self._seen = []              # (addr, addr_type, ticks_ms), from the IRQ
        self._heard = {}             # the same, by addr, for service()
        self._go = None              # the link that may connect now
        self._pending = None         # the link whose connect the radio still holds
        self._pending_at = 0
        self._scan = None            # the running search's timing
        self._scan_ends = 0          # "search done" messages still to come
        self._scan_wait = 0
        self._next = 0
        self.closed = False
        self.errors = 0              # errors caught in the interrupt
        self._errors_told = 0
        self._ble = self.links[0]._ble
        self._ble.irq(self._guard)   # last: every SplatLink above set its own

    # ─── For the main loop ────────────────────

    def service(self):
        now = time.ticks_ms()
        if self.errors != self._errors_told:
            self._errors_told = self.errors
            print(f"  [ERR] bar: {self.errors} errors in the Bluetooth interrupt")
        self._let_go(now)
        if (self._pending and not self._pending._connecting
                and time.ticks_diff(now, self._pending_at) > cfg.CONNECT_MS + 1500):
            self._pending = None         # the end of the connect was never reported
        for spot in list(self._leaving):
            until, free = self._leaving[spot]
            if (not self.links[spot].ready or self.links[spot].idle
                    or time.ticks_diff(now, until) >= 0):
                del self._leaving[spot]
                self._leave(spot, free, now)
        for spot, link in enumerate(self.links):
            if (link.state == ST_CONNECTING and not link.connected
                    and not link._connecting):
                link._give_up(now)       # the radio's own timeout, or refused
            self.splats[spot].service()
            if link._sounding is not None:
                link.last_note = link._sounding
            if not 0 <= time.ticks_diff(now, link._last_change) < DAY_MS:
                # ticks_ms wraps: after 6 days this would look like the future.
                link._last_change = time.ticks_add(now, -LONG_AGO_MS)
                link._told_at = link._last_change
            self._note_change(spot, link)
        if not self.closed:
            self._search(now)

    def next_press(self):
        """The next (spot, True for a press or False for a release), or None."""
        n = len(self.links)
        for k in range(n):
            spot = (self._next + k) % n
            ev = self.links[spot].next_event()
            if ev is not None:
                self._next = (spot + 1) % n
                return spot, ev
        return None

    def do(self, spot, name, option=None):
        """A command as bar_relay.py gives it: a name of splat_api or "note_off";
        option: a part of the LEDs, "hold" or None. Also "unpair" and "reset".
        False for a name or spot that makes no sense, or a Splat that is away."""
        if not 0 <= spot < len(self.links):
            return False
        splat = self.splats[spot]
        if name in ("unpair", "reset"):
            splat.clear()
            self._leaving[spot] = (time.ticks_add(time.ticks_ms(), cfg.LEAVE_MS), name == "unpair")
            return True
        if name == "note_off":
            return splat.note_off()
        if name in COLOR_RGB:
            if not splat.color(name, option):
                return False
            for i in range(14) if option is None else LED_PARTS[option]:
                self.leds[spot][i * 3:i * 3 + 3] = bytes(COLOR_RGB[name])
            return True
        if name in ANIMAL_SOUNDS:
            return splat.sound(name)
        return name in NOTE_VALUES and splat.note(name, option == "hold")

    def load(self, addrs):
        """The saved Splats, by spot; None for a free one. Before any was found."""
        for spot, addr in enumerate(addrs[:len(self.links)]):
            if addr:
                self._name(spot, bytes(addr))
                self._worked[spot] = True
                self._gone_at[spot] = time.ticks_ms()

    def addrs(self):
        """Whose spot it is. A new Splat on another's spot counts once it has connected."""
        return [old or link.addr for old, link in zip(self._before, self.links)]

    def state(self, spot):
        """One of bar_link.LINK_STATES."""
        link = self.links[spot]
        if link.ready:
            return "ready"
        if not link.addr:
            return "free"
        t, away = self._tried.get(link.addr), self._away_since[spot]
        if t and t[1] >= cfg.ERROR_TRIES:
            return "error"
        if away is not None and time.ticks_diff(time.ticks_ms(), away) >= cfg.ERROR_AWAY_MS:
            return "error"
        return "looking"

    @property
    def missing(self):
        """Spots whose Splat is away."""
        return [i for i, k in enumerate(self.links) if k.addr and not k.ready]

    @property
    def searching(self):
        return self._scan is not None

    def close_all(self, timeout_ms=1000):
        """Let every Splat go, for a planned stop. One left connected stays that way
        for minutes, and cannot be found. This one may wait."""
        self.closed = True
        self._stop_search()
        for link in self.links:
            link.close()
        end = time.ticks_add(time.ticks_ms(), timeout_ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            self._let_go(time.ticks_ms())
            time.sleep_ms(1)

    # ─── Links ────────────────────────────────

    def _let_go(self, now):
        while self._loose and time.ticks_diff(now, self._loose_at) >= 0:
            try:
                self._ble.gap_disconnect(self._loose[0])
            except OSError as e:
                if e.args[0] not in (errno.ENOTCONN, errno.EALREADY):
                    self._loose_at = time.ticks_add(now, LET_GO_MS)
                    return               # no memory for it now: tried again
            self._loose.pop(0)

    def _name(self, spot, addr):
        link = self.links[spot]
        link.addr = addr
        link.mac_address = addr and ":".join(["%02X" % b for b in addr])

    def _leave(self, spot, free, now):
        link = self.links[spot]
        if self._pending is link and link._connecting:
            self._pending_at = now       # its end is still to be reported
        if link.splat_pressed:
            link._change(False)          # its release can never arrive
        link.close()
        self._note_change(spot, link)
        self._away_since[spot] = None
        self._gone_at[spot] = now
        self._tried.pop(link.addr, None)
        self._before[spot] = None
        if free and link.addr:
            self._left_alone[link.addr] = now
            self._heard.pop(link.addr, None)
            self._name(spot, None)
            self._worked[spot] = False
            link.last_note = None

    def _note_change(self, spot, link):
        if link.ready == self._was_ready[spot]:
            return
        self._was_ready[spot] = link.ready
        if link.ready:
            self.changes.append((spot, "back" if self._worked[spot] else "new"))
            self._worked[spot] = True
            self._before[spot] = None
            self._away_since[spot] = None
            self._tried.pop(link.addr, None)
            if link.last_note is not None:
                # Its stop may have gone into the dead connection.
                link.stop_note(*link.last_note)
                link.last_note = None
        else:
            self.changes.append((spot, "lost"))
            self._away_since[spot] = self._gone_at[spot] = time.ticks_ms()
        self.leds[spot] = bytearray(42)

    def _may_connect(self, link):
        return link is self._go

    def _spot_of(self, addr):
        for spot, link in enumerate(self.links):
            if link.addr == addr:
                return spot
        return None

    def _free_spot(self, now):
        """For a new Splat: a free spot, or else that of the Splat away longest."""
        spot = self._spot_of(None)
        if spot is not None:
            return spot
        most = cfg.TAKE_SPOT_MS
        for i in self.missing:
            away = time.ticks_diff(now, self._gone_at[i])
            if (away >= most and self._before[i] is None and i not in self._leaving
                    and self.links[i].addr not in self._heard):      # that one is just coming back
                if spot is None or away > most:
                    spot, most = i, away
        return spot

    def _search(self, now):
        for spot, link in enumerate(self.links):
            t = self._tried.get(link.addr)
            if (t and t[1] >= cfg.NEW_TRIES and not self._worked[spot]
                    and link.state not in (ST_CONNECTING, ST_SETTLING)):
                # Never worked: free the spot, or give it back.
                old, self._before[spot] = self._before[spot], None
                if old and self._spot_of(old) is not None:
                    old = None           # it came back, and got another one
                self._name(spot, old)
                self._worked[spot] = old is not None
                self._away_since[spot] = self._gone_at[spot] if old else None
        seen, self._seen = self._seen, []
        for addr, kind, t in seen:
            self._heard[addr] = (kind, t)
        for addr in list(self._heard):
            if time.ticks_diff(now, self._heard[addr][1]) > cfg.HEARD_MS:
                del self._heard[addr]
        for addr in list(self._left_alone):
            if time.ticks_diff(now, self._left_alone[addr]) >= cfg.FORGET_MS:
                del self._left_alone[addr]
        wanted = self.missing or (self.pairing and self._spot_of(None) is not None)
        if not wanted:
            self._stop_search()
            return
        if self._pending:
            return                       # the radio cannot search now
        if not any(k.state in (ST_CONNECTING, ST_SETTLING) for k in self.links):
            addr = self._pick(now)
            if addr:
                self._connect(addr, now)
                return
        want = cfg.SEARCH_LIGHT if any(k.connected for k in self.links) else cfg.SEARCH_FULL
        if self._scan and self._scan != want:
            self._stop_search()
        if not self._scan and time.ticks_diff(now, self._scan_wait) >= 0:
            try:
                self._ble.gap_scan(cfg.SEARCH_RUN_MS, want[0], want[1])
                self._scan = want
                self._scan_ends += 1
            except OSError as e:
                print(f"  [ERR] bar: search did not start: {e}")
                self._scan_wait = time.ticks_add(now, 500)

    def _pick(self, now):
        """The heard Splat to connect to: missing ones first, then the one
        whose last try is longest ago."""
        best = None
        for addr in self._heard:
            spot = self._spot_of(addr)
            if spot is None:
                if not self.pairing or addr in self._left_alone or self._free_spot(now) is None:
                    continue
            elif self.links[spot].ready:
                continue
            t = self._tried.get(addr)
            ago = time.ticks_diff(now, t[0]) if t else 1 << 28
            rank = (spot is not None and self._worked[spot], ago)
            if ago >= cfg.RETRY_MS and (best is None or rank > best[0]):
                best = (rank, addr)
        return best and best[1]

    def _connect(self, addr, now):
        spot = self._spot_of(addr)
        kind = self._heard.pop(addr)[0]
        if spot is None:
            spot = self._free_spot(now)
            if self._worked[spot]:
                self._before[spot] = self.links[spot].addr
                self._tried.pop(self.links[spot].addr, None)
                self._worked[spot] = False
                self._away_since[spot] = self.links[spot].last_note = None
        link = self.links[spot]
        self._name(spot, addr)
        link._addr_type = kind
        t = self._tried.setdefault(addr, [now, 0])
        t[0] = now
        t[1] += 1
        self._stop_search()
        self._go = self._pending = link
        self._pending_at = now
        link.service(now)
        self._go = None
        if not link._connecting and not link.connected:
            self._pending = None         # refused at once

    def _stop_search(self):
        if self._scan:
            self._scan = None
            self._quietly(self._ble.gap_scan, None)

    def _quietly(self, call, arg):
        try:
            call(arg)
        except OSError as e:
            print(f"  bar: Bluetooth refused: {e}")

    # ─── In the Bluetooth interrupt ───────────

    def _guard(self, event, data):
        # After any error in it, MicroPython never calls the callback again.
        try:
            self._irq(event, data)
        except Exception:
            self.errors += 1

    def _irq(self, event, data):
        if event == 5:               # an advert
            addr = bytes(data[1])
            for link in self.links:
                if link.addr == addr:
                    break
            else:
                if not self.pairing or self.links[0]._parse_adv_name(data[4]) != "Splat":
                    return
            for s in self._seen:
                if s[0] == addr:
                    return
            if len(self._seen) < SEEN_MAX:
                self._seen.append((addr, data[0], time.ticks_ms()))
        elif event == 6:             # a search ended
            self._scan_ends = max(0, self._scan_ends - 1)
            if not self._scan_ends:
                self._scan = None
        elif event == 7:             # connected
            link = self._pending
            if link and link.addr == bytes(data[2]):
                self._pending = None
                if link.state == ST_CONNECTING:
                    link._irq_handler(event, data)
                    return
            self._loose.append(data[0])      # too late, or never asked for
        elif event == 8:             # disconnected, or a connect that failed
            for link in self.links:
                if link._conn_handle is not None and link._conn_handle == data[0]:
                    link._irq_handler(event, data)
                    return
            if bytes(data[2]) == NOBODY and self._pending:
                self._pending._connecting = False
                self._pending = None
        elif 9 <= event <= 18:
            for link in self.links:
                if link._conn_handle == data[0]:
                    link._irq_handler(event, data)
                    return
