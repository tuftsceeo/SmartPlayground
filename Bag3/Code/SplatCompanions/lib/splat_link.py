"""
splat_link.py -- non-blocking BLE link to one Splat
===================================================
SplatLink subclasses SplatDriver (lib/ble_splat.py) and
replaces its blocking connect() with a state machine advanced by
service(now), so the main loop keeps polling ESP-NOW while BLE scans,
connects, discovers services, and reconnects.

Buttons: messages arrive in the BLE IRQ, which only records raw state
changes with their time. service() debounces them and keeps every press and
release in order; next_event() hands them out one at a time. A link lost while
the Splat is pressed adds the release.

Commands: every command goes into a queue and the call returns at once. True
means queued, False that there is no link or the queue is full. service()
sends at most one per call, WRITE_PACE_MS apart and in order, so it must keep
running for anything to be sent. A command the BLE stack refuses is tried
again; a note's stop is tried until it is accepted, and is sent first after a
reconnect if the note was still sounding.

States: IDLE -> CONNECTING -> SETTLING -> READY. A CONNECTING attempt that
is not ready after CONNECT_TIMEOUT_MS is torn down and retried after
RETRY_BACKOFF_MS. A drop from READY starts a new attempt immediately.

scan_gate, when set (splat_hub.SplatHub sets it), is called as
scan_gate(link) before every new attempt; while it returns False the link
waits in IDLE/BACKOFF.

direct, when True (the hub sets it once it has found this link's Splat and
filled in addr/_addr_type), lets this link connect (connect_direct()); the
address is kept across failures. Without it the link waits: only the hub
scans.
"""

import time

from ble_splat import (SplatDriver, mutes_splat, ASK_BUTTON, KEEP_ALIVE,
                       SET_LEDS, NOTE_ON, NOTE_OFF)

# Minimum ms between two commands to one Splat, of any kind. A cautious value:
# the Splat's real limit is not measured.
WRITE_PACE_MS = 50
QUEUE_MAX = 16               # commands waiting; about 0.8 s. A note's stop is always taken
LED_BACKLOG = 4              # more LED commands waiting than this: skip overwritten ones
LOW_WAIT_MS = 300            # a button question or keep-alive waits this long behind others
RETRY_MS = 10                # after the BLE stack refused a command
RETRIES = 3                  # then it is given up; a note's stop goes on at RETRY_SLOW_MS
RETRY_SLOW_MS = 100

CONNECT_TIMEOUT_MS = 20000
RETRY_BACKOFF_MS = 2000
READY_SETTLE_MS = 200        # lets the IRQ's CCCD subscribe write go out first
DIRECT_CONNECT_MS = 10000    # one connect_direct() attempt's radio timeout
CONN_INTERVAL_US = None      # None = stack default, or (min_us, max_us)
# Direct mode: pause between one failed connect_direct() and the next, so a
# short DIRECT_CONNECT_MS gives bursts with gaps rather than back-to-back
# attempts. 0 = retry at once (the default behavior).
DIRECT_RETRY_GAP_MS = 0
EVENT_QUEUE_MAX = 16         # raw changes from the IRQ, and events not yet handed out
DEBOUNCE_MS = 80

ST_IDLE = 0
ST_CONNECTING = 1
ST_SETTLING = 2
ST_READY = 3
ST_BACKOFF = 4


class SplatLink(SplatDriver):
    def __init__(self, mac_address=None):
        super().__init__(mac_address=mac_address)
        self._raw_q = []             # (ticks_ms, pressed), appended in the IRQ
        self.heard_at = 0            # ticks_ms of the last button state heard, changed or not
        self._raw = False            # last raw state seen by the main loop
        self.splat_pressed = False   # the debounced state
        self._last_change = 0
        self._events = []            # True (press) / False (release), oldest first
        self._queue = []             # (data, ticks_ms queued), oldest first
        self._low = []               # the same, sent when nothing else waits
        self._retrying = None        # the list whose first command was refused
        self._tries = 0
        self._retry_at = 0
        self._last_write_ms = 0
        self._sounding = None        # the 4 note bytes started on the Splat and not stopped
        self.on_note_start = None    # called when a start_note leaves the queue
        self.stats = {"raw_dropped": 0, "presses": 0, "events_dropped": 0,
                      "delivered": 0, "sent": 0, "retried": 0, "replaced": 0,
                      "failed": 0, "full": 0, "longest_queue": 0, "longest_wait_ms": 0}
        self.state = ST_IDLE
        self._t = 0
        self.attempts = 0
        self.connects = 0
        self.drops = 0
        self.failed_attempts = 0
        self.scan_gate = None
        self.direct = False
        self._attempt_at = 0

    # ─── IRQ side ─────────────────────────────

    def _handle_button(self, value, polled):
        """Override: runs in the BLE IRQ. Records the time of every state
        message, and raw changes."""
        now = time.ticks_ms()
        self.heard_at = now
        was = self._irq_raw
        pressed = self._take_state(value, polled)
        if pressed == was:
            return
        if len(self._raw_q) >= EVENT_QUEUE_MAX:
            self.stats["raw_dropped"] += 1
            return
        self._raw_q.append((now, pressed))

    # ─── Main-loop side ───────────────────────

    @property
    def ready(self):
        return self.state == ST_READY

    def _debounce(self, now):
        q = self._raw_q
        if q:
            self._raw_q = []
            for t, pressed in q:
                # A change held back by the debounce took effect before this one.
                due = time.ticks_add(self._last_change, DEBOUNCE_MS)
                if time.ticks_diff(t, due) >= 0:
                    self._accept(due)
                self._raw = pressed
                self._accept(t)
        # The latest state wins, so a change dropped from a full queue is not lost.
        self._raw = self._irq_raw
        self._accept(now)

    def _accept(self, t):
        if (self._raw != self.splat_pressed and
                time.ticks_diff(t, self._last_change) >= DEBOUNCE_MS):
            self._last_change = t
            self._change(self._raw)

    def _change(self, pressed):
        self.splat_pressed = pressed
        if pressed:
            self.stats["presses"] += 1
        ev = self._events
        if len(ev) >= EVENT_QUEUE_MAX:       # drop the oldest press with its release
            i = 0 if ev[0] else 1
            del ev[i:i + 2]
            self.stats["events_dropped"] += 1
        ev.append(pressed)

    def next_event(self):
        """The oldest button event: True (press), False (release) or None."""
        if not self._events:
            return None
        self.stats["delivered"] += 1
        return self._events.pop(0)

    # ─── Command queue ────────────────────────

    @property
    def idle(self):
        """True when no command waits."""
        return not self._queue

    def _write_command(self, data):
        if mutes_splat(data):
            return self._send_now(data)      # refuses it and says so
        if not self.ready:
            return False
        now = time.ticks_ms()
        kind = (data[0], data[1])
        if kind == ASK_BUTTON or kind == KEEP_ALIVE:
            if not any(d == data for d, t in self._low):
                self._low.append((data, now))
        else:
            if len(self._queue) >= QUEUE_MAX and kind != NOTE_OFF:
                self.stats["full"] += 1
                return False
            self._queue.append((data, now))
            if kind == SET_LEDS:
                self._skip_overwritten()
            if len(self._queue) > self.stats["longest_queue"]:
                self.stats["longest_queue"] = len(self._queue)
        self._send_next(now)
        return True

    def _skip_overwritten(self):
        """With more than LED_BACKLOG LED commands waiting, drop the oldest that
        a later one overwrites completely."""
        q = self._queue
        leds = [i for i in range(len(q)) if (q[i][0][0], q[i][0][1]) == SET_LEDS]
        if len(leds) <= LED_BACKLOG:
            return
        for k in range(len(leds)):
            d = q[leds[k]][0]
            if leds[k] == 0 and self._retrying is q:
                continue
            for j in leds[k + 1:]:
                later = q[j][0]
                if d[2] & ~later[2] == 0 and d[3] & ~later[3] == 0:
                    del q[leds[k]]
                    self.stats["replaced"] += 1
                    return

    def _send_next(self, now):
        if time.ticks_diff(now, self._last_write_ms) < WRITE_PACE_MS:
            return
        src = self._retrying
        if src is not None:
            if time.ticks_diff(now, self._retry_at) < 0:
                return
        elif self._low and (not self._queue
                            or time.ticks_diff(now, self._low[0][1]) >= LOW_WAIT_MS):
            src = self._low
        elif self._queue:
            src = self._queue
        else:
            return
        data, queued_at = src[0]
        kind = (data[0], data[1])
        st = self.stats
        ok = self._send_now(data)
        if not ok:
            self._tries += 1
            if self._tries <= RETRIES or kind == NOTE_OFF:
                self._retrying = src
                self._retry_at = time.ticks_add(
                    now, RETRY_MS if self._tries <= RETRIES else RETRY_SLOW_MS)
                st["retried"] += 1
                return
            st["failed"] += 1
            if st["failed"] == 1:
                print("  [ERR] Splat command %02X %02X given up: BLE refused it" % kind)
        else:
            self._last_write_ms = now
            st["sent"] += 1
            wait = time.ticks_diff(now, queued_at)
            if src is self._queue and wait > st["longest_wait_ms"]:
                st["longest_wait_ms"] = wait
            if kind == NOTE_ON:
                self._sounding = data[2:]
            elif kind == NOTE_OFF:
                self._sounding = None
        src.pop(0)
        self._retrying = None
        self._tries = 0
        if kind == NOTE_ON and self.on_note_start:
            self.on_note_start()

    def drop_waiting(self):
        """Forget every waiting command. A note still sounding is stopped."""
        self._queue = []
        self._low = []
        self._retrying = None
        self._tries = 0
        if self._sounding is not None and self.ready:
            self.stop_note(*self._sounding)

    def flush(self, timeout_ms):
        """Send what waits, for at most timeout_ms. True when nothing is left."""
        end = time.ticks_add(time.ticks_ms(), timeout_ms)
        while self._queue and self.ready and time.ticks_diff(end, time.ticks_ms()) > 0:
            self.service(time.ticks_ms())
            time.sleep_ms(1)
        return not self._queue

    # ─── Link ─────────────────────────────────

    def _may_begin(self):
        return self.scan_gate is None or self.scan_gate(self)

    def service(self, now):
        st = self.state
        if st == ST_READY:
            if not self.connected:
                self.drops += 1
                print("  SplatLink: connection to %s lost (drops=%d)"
                      % (self.mac_address, self.drops))
                self.state = ST_IDLE
                self._debounce(now)
                if self.splat_pressed:       # its release can never arrive
                    self._change(False)
                self.drop_waiting()
                if self._may_begin():
                    self._begin(now)
            else:
                self._debounce(now)
                self._send_next(now)
            return
        if st == ST_IDLE:
            if self._may_begin():
                self._begin(now)
        elif st == ST_BACKOFF:
            if (time.ticks_diff(now, self._t) >= RETRY_BACKOFF_MS
                    and self._may_begin()):
                self._begin(now)
        elif st == ST_CONNECTING:
            if self.connected and self._tx_char_handle and self._rx_char_handle:
                self.state = ST_SETTLING
                self._t = now
            elif time.ticks_diff(now, self._t) >= CONNECT_TIMEOUT_MS:
                self._give_up(now)
            elif not self.connected and not self._scanning and not self._connecting:
                # The last connect attempt failed; try again after DIRECT_RETRY_GAP_MS.
                if (time.ticks_diff(now, self._attempt_at)
                        >= DIRECT_CONNECT_MS + DIRECT_RETRY_GAP_MS
                        or DIRECT_RETRY_GAP_MS == 0):
                    self._attempt(now)
            elif (self._connecting and not self.connected
                    and time.ticks_diff(now, self._attempt_at) > DIRECT_CONNECT_MS + 500):
                # The stack's own timeout should have ended the attempt;
                # if no event came, end it here.
                print("  SplatLink: connect to %s: no result after %d ms, cancelling"
                      % (self.mac_address, time.ticks_diff(now, self._attempt_at)))
                try:
                    self._ble.gap_connect(None)
                except OSError as e:
                    print("  SplatLink: cancel connect failed: %s" % e)
                self._connecting = False
        elif st == ST_SETTLING:
            if not self.connected:
                self.drops += 1
                print("  SplatLink: dropped while settling")
                self.state = ST_IDLE
                if self._may_begin():
                    self._begin(now)
            elif time.ticks_diff(now, self._t) >= READY_SETTLE_MS:
                self.state = ST_READY
                self.drop_waiting()          # stops a note the drop left sounding
                self.connects += 1
                print("  SplatLink: ready, Splat %s (connects=%d)"
                      % (self.mac_address, self.connects))

    def _begin(self, now):
        self._ensure_active()      # see ble_splat._ensure_active
        self._reset_connection_state()
        self._raw_q = []
        self._irq_raw = self._raw = self.splat_pressed = False
        self.attempts += 1
        self.state = ST_CONNECTING
        self._t = now
        self._attempt(now)

    def _attempt(self, now):
        self._attempt_at = now
        try:
            self.connect_direct(DIRECT_CONNECT_MS, CONN_INTERVAL_US)
        except OSError as e:
            if self.failed_attempts == 0:
                print("  SplatLink: connect to %s failed: %s" % (self.mac_address, e))
            self._give_up(now)

    def _give_up(self, now):
        self.failed_attempts += 1
        self._teardown()
        self.state = ST_BACKOFF
        self._t = now

    def _teardown(self):
        self._stop_scan()
        if self._connecting and not self.connected:
            try:
                self._ble.gap_connect(None)     # cancel the pending connect
            except OSError as e:
                print("  SplatLink: cancel connect failed: %s" % str(e))
        if self._conn_handle is not None:
            try:
                self._ble.gap_disconnect(self._conn_handle)
            except OSError as e:
                print("  SplatLink: disconnect failed: %s" % str(e))
        self._reset_connection_state()

    def close(self):
        """Disconnect. The next service() call starts a new attempt."""
        self._teardown()
        self.state = ST_IDLE
