"""
ble_splat.py -- BLE driver for one Splat
========================================
Connects to a known address, finds the Splat's service, reads its button
messages and writes its commands. splat_link.SplatLink builds the link's
state machine on it; splat_hub.SplatHub finds addresses and routes the one
radio's IRQ events to the link they belong to.

- Disconnect and GATT events are acted on only when their conn_handle is
  this instance's.
- Scans are counted (_scans_pending): each started scan delivers exactly
  one SCAN_DONE, so a late SCAN_DONE from a stopped scan does not clear
  the flag of a newer one.
- Nothing here calls active(True) on a radio that is already on
  (_ensure_active()): that restarts the stack and drops every other
  connection.
- connect_direct() connects to a known address (addr, _addr_type) with no
  scan; a failed attempt (a disconnect event for this address with no
  connection handle yet) clears _connecting.
"""

import ubluetooth
import time


UUID_SERVICE = ubluetooth.UUID(0xfff0)
UUID_CHARACTERISTIC_RECV = ubluetooth.UUID(0xfff4)
UUID_CHARACTERISTIC_WRITE = ubluetooth.UUID(0xfff3)


# Command constants
KEEP_ALIVE = 0x01, 0x00
ASK_BUTTON = 0x05, 0x00
SET_VOLUME = 0x01, 0x10
PLAY_SOUND = 0x00, 0x20
SET_LEDS = 0x01, 0x50
NOTE_ON = 0x00, 0x40
NOTE_OFF = 0x01, 0x40

# A ask_button reply takes about 150 ms, so one asked for before a button
# change can arrive after it with the old state, and the first reply after a
# connection can be wrong. A reply changes the state only this long after the
# last button change message, and when REPLIES_AGREE replies in a row say so.
REPLY_STALE_MS = 300
REPLIES_AGREE = 2

# Minimum ms between BLE writes; splat_link.py sets its own value
_WRITE_PACE_MS = 20


class SplatDriver():
    def __init__(self, mac_address=None):
        self._ble = ubluetooth.BLE()
        self._ensure_active()
        self._ble.irq(self._irq_handler)

        self.mac_address = mac_address
        self.addr = None
        self._addr_type = None

        self.connected = False
        self._connecting = False
        self._scanning = False
        self._scans_pending = 0     # started scans whose SCAN_DONE is still due
        self._reset_connection_state()

        self._irq_raw = False       # button state believed now, before debounce
        self._told_at = 0           # ticks_ms of the last button change message (03)
        self._replies_against = 0      # ask_button replies in a row against _irq_raw

        self._last_write_ms = 0

    def _ensure_active(self):
        """Turn BLE on only if it is off.

        On MicroPython 1.29 (ESP32-C6), active(True) on an active radio
        restarts the stack: every open connection drops and the peer is
        not notified, so a Splat stays in its connected state.
        """
        if not self._ble.active():
            self._ble.active(True)

    def _irq_handler(self, event, data):
        """Handle BLE IRQ events"""
        if event == 6:  # _IRQ_SCAN_DONE
            if self._scans_pending > 0:
                self._scans_pending -= 1
            if self._scans_pending == 0:
                self._scanning = False

        elif event == 7:  # _IRQ_PERIPHERAL_CONNECT
            conn_handle, addr_type, addr = data
            if ':'.join(['%02X' % i for i in addr]) == self.mac_address:
                self._conn_handle = conn_handle
                self.connected = True
                self._connecting = False
                self._ble.gattc_discover_services(self._conn_handle)

        elif event == 8:  # _IRQ_PERIPHERAL_DISCONNECT
            if data[0] != self._conn_handle:
                # A connect attempt to our address that never completed.
                if (self._connecting and not self.connected
                        and ':'.join(['%02X' % i for i in data[2]]) == self.mac_address):
                    self._connecting = False
                return
            self._reset_connection_state()

        elif 9 <= event <= 18 and data[0] != self._conn_handle:
            return      # GATT event for another connection

        elif event == 9:  # _IRQ_GATTC_SERVICE_RESULT
            conn_handle, start_handle, end_handle, uuid = data
            if uuid == UUID_SERVICE:
                self._start_handle = start_handle
                self._end_handle = end_handle

        elif event == 10:  # _IRQ_GATTC_SERVICE_DONE
            if self._start_handle and self._end_handle:
                self._ble.gattc_discover_characteristics(
                    self._conn_handle, self._start_handle, self._end_handle
                )
            else:
                print("Required service not found")

        elif event == 11:  # _IRQ_GATTC_CHARACTERISTIC_RESULT
            conn_handle, def_handle, value_handle, properties, uuid = data
            if uuid == UUID_CHARACTERISTIC_WRITE:
                self._tx_char_handle = value_handle
            elif uuid == UUID_CHARACTERISTIC_RECV:
                self._rx_char_handle = value_handle

        elif event == 12:  # _IRQ_GATTC_CHARACTERISTIC_DONE
            if self._rx_char_handle:
                self._subscribe_to_notifications()

        elif event == 18:  # _IRQ_GATTC_NOTIFY
            conn_handle, value_handle, notify_data = data
            if value_handle == self._rx_char_handle:
                self._process_notification(notify_data)

    def _parse_adv_name(self, adv_data):
        i = 0
        while i < len(adv_data):
            length = adv_data[i]
            if length == 0:
                break
            ad_type = adv_data[i + 1]
            if ad_type == 0x09 or ad_type == 0x08:
                name_bytes = adv_data[i + 2:i + 1 + length]
                try:
                    return bytes(name_bytes).decode('utf-8')
                except UnicodeError:
                    return None     # not a UTF-8 name, so not a Splat
            i += 1 + length
        return None

    def _reset_connection_state(self):
        self.connected = False
        self._conn_handle = None
        self._connecting = False
        self._tx_char_handle = None
        self._rx_char_handle = None
        self._start_handle = None
        self._end_handle = None
        self._replies_against = 0

    def _process_notification(self, buffer):
        """Runs in the BLE IRQ. Button state, 3 bytes: 03 xx <state> when it
        changes, 05 00 <state> in reply to ask_button; several can arrive
        joined. Any other message is ignored."""
        raw = bytes(buffer)
        n = len(raw)
        if n % 3:
            return
        for i in range(0, n, 3):
            if raw[i] != 3 and (raw[i] != 5 or raw[i + 1] != 0):
                return
        for i in range(0, n, 3):
            self._handle_button(raw[i + 2], raw[i] == 5)

    def _take_state(self, value, polled):
        """Runs in the BLE IRQ. Takes a state message into _irq_raw and returns
        it. A change message (03) counts at once; a ask_button reply (polled)
        only corrects one that was lost (REPLY_STALE_MS)."""
        pressed = bool(value & 0x0F)
        now = time.ticks_ms()
        if not polled:
            self._told_at = now
        elif pressed != self._irq_raw:
            if time.ticks_diff(now, self._told_at) < REPLY_STALE_MS:
                return self._irq_raw
            self._replies_against += 1
            if self._replies_against < REPLIES_AGREE:
                return self._irq_raw
        self._replies_against = 0
        self._irq_raw = pressed
        return pressed

    def _handle_button(self, value, polled):
        """Runs in the BLE IRQ, for every button state message (SplatLink)."""
        raise NotImplementedError

    def _subscribe_to_notifications(self):
        try:
            self._ble.gattc_write(
                self._conn_handle, self._rx_char_handle + 1, b'\x01\x00'
            )
        except Exception as e:
            print("Subscription failed: %s" % str(e))

    def _write_command(self, data):
        """Write command with pacing."""
        # 02 00 and 04 00 mute a Splat: known_issues/2026-12-03-splat-soundoff-alltasksoff-mute.md
        if data[0] in (0x02, 0x04) and data[1] == 0x00:
            print("  [ERR] Splat command %02X 00 refused: it mutes the Splat" % data[0])
            return False
        if not self.connected or self._tx_char_handle is None:
            return False

        now = time.ticks_ms()
        elapsed = time.ticks_diff(now, self._last_write_ms)
        if elapsed < _WRITE_PACE_MS:
            time.sleep_ms(_WRITE_PACE_MS - elapsed)

        try:
            self._ble.gattc_write(self._conn_handle, self._tx_char_handle, data)
            self._last_write_ms = time.ticks_ms()
            return True
        except Exception:
            return False

    # ── Scanning / Connection ──

    def _start_scan(self, duration_ms=0, interval_us=30000, window_us=30000):
        """Start a scan and count it. Raises OSError as gap_scan does (an
        EALREADY means the radio is still scanning)."""
        self._ble.gap_scan(duration_ms, interval_us, window_us)
        self._scans_pending += 1
        self._scanning = True

    def _stop_scan(self):
        """Stop the running scan, if any. Its SCAN_DONE still arrives and
        is counted off in the IRQ."""
        if self._scanning:
            self._ble.gap_scan(None)
            self._scanning = False

    def connect_direct(self, timeout_ms=10000, interval_us=None):
        """Start a connect to the known address (self.addr, self._addr_type,
        learned from an earlier scan) without scanning. Completion arrives
        as _IRQ_PERIPHERAL_CONNECT. interval_us: None for the stack's
        default connection interval, or (min_us, max_us). Raises OSError as
        gap_connect does."""
        if self.addr is None or self._addr_type is None:
            raise OSError("connect_direct: no known address for %s" % self.mac_address)
        self._connecting = True
        try:
            if interval_us is None:
                self._ble.gap_connect(self._addr_type, self.addr, timeout_ms)
            else:
                self._ble.gap_connect(self._addr_type, self.addr, timeout_ms,
                                      interval_us[0], interval_us[1])
        except OSError:
            self._connecting = False
            raise

    # ── Commands ──

    def keep_alive(self):
        return self._write_command(bytearray(KEEP_ALIVE))

    def ask_button(self):
        return self._write_command(bytearray(ASK_BUTTON))

    def set_volume(self, volume):
        return self._write_command(bytearray(SET_VOLUME + (volume,)))

    def play_sound(self, index, volume):
        return self._write_command(bytearray(PLAY_SOUND + (index, volume)))

    def set_all_leds(self, rgb):
        return self.set_leds(range(14), rgb)

    def set_leds(self, leds, rgb):
        """Set the LEDs numbered in `leds` (0..13); the others keep their colour."""
        mask = 0
        for led in leds:
            mask |= 1 << led
        return self._write_command(bytearray(
            SET_LEDS + (mask & 0xFF, mask >> 8) + tuple(rgb)))

    def start_note(self, note, octave, velocity, instrument):
        return self._write_command(bytearray(
            NOTE_ON + (note, octave, velocity, instrument)))

    def stop_note(self, note, octave, velocity, instrument):
        """Stop the note started with the same four values."""
        return self._write_command(bytearray(
            NOTE_OFF + (note, octave, velocity, instrument)))
