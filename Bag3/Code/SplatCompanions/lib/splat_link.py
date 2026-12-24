"""
splat_link.py -- non-blocking BLE link to one Splat
===================================================
SplatLink subclasses SplatDriver (lib/ble_splat.py) and
replaces its blocking connect() with a state machine advanced by
service(now), so the main loop keeps polling ESP-NOW while BLE scans,
connects, discovers services, and reconnects.

Splat button notifications arrive in the BLE IRQ handler. SplatLink
overrides SplatDriver._handle_button so the IRQ only records raw state
changes with their time. service() debounces them in the main loop and
queues accepted events (1 = press, 0 = release); take_events() hands them
to the caller. After a rejected change the latest raw state is re-checked
once DEBOUNCE_MS has passed, so a tap shorter than DEBOUNCE_MS still ends
in a release without waiting for another notification.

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

import ble_splat
from ble_splat import SplatDriver

# Minimum ms between two commands to one Splat, switch reads and keepalives
# included. A cautious value: the Splat's real limit is not measured.
# ble_splat._write_command reads this module global on every write.
ble_splat._WRITE_PACE_MS = 50


CONNECT_TIMEOUT_MS = 20000
RETRY_BACKOFF_MS = 2000
READY_SETTLE_MS = 200        # lets the IRQ's CCCD subscribe write go out first
DIRECT_CONNECT_MS = 10000    # one connect_direct() attempt's radio timeout
CONN_INTERVAL_US = None      # None = stack default, or (min_us, max_us)
# Direct mode: pause between one failed connect_direct() and the next, so a
# short DIRECT_CONNECT_MS gives bursts with gaps rather than back-to-back
# attempts. 0 = retry at once (the default behavior).
DIRECT_RETRY_GAP_MS = 0
EVENT_QUEUE_MAX = 16
DEBOUNCE_MS = 80             # same window as ble_splat._DEBOUNCE_MS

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
        self._events = []
        self.state = ST_IDLE
        self._t = 0
        self.attempts = 0
        self.connects = 0
        self.drops = 0
        self.failed_attempts = 0
        self.events_dropped = 0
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
            self.events_dropped += 1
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
                self._raw = pressed
                self._accept(t)
        # The latest state wins, so a change dropped from a full queue is not lost.
        self._raw = self._irq_raw
        self._accept(now)

    def _accept(self, t):
        if (self._raw != self.splat_pressed and
                time.ticks_diff(t, self._last_change) >= DEBOUNCE_MS):
            self.splat_pressed = self._raw
            self._last_change = t
            self._events.append(1 if self._raw else 0)

    def take_events(self):
        """Return button events accepted since the last call (oldest first)."""
        ev = self._events
        if not ev:
            return ()
        self._events = []
        return ev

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
                if self._may_begin():
                    self._begin(now)
            else:
                self._debounce(now)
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
                self.connects += 1
                print("  SplatLink: ready, Splat %s (connects=%d)"
                      % (self.mac_address, self.connects))

    def _begin(self, now):
        self._ensure_active()      # see ble_splat._ensure_active
        self._reset_connection_state()
        self._raw_q = []
        self._irq_raw = self._raw = self.splat_pressed = False
        self._events = []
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
