"""
ws1850s.py - MicroPython driver for the M5Stack RFID 2 Unit (WS1850S)

The WS1850S is an I2C-only contactless reader IC, register-compatible with
the well-known NXP MFRC522. Default I2C address is 0x28.

Tested on ESP32-S3 (e.g. M5 AtomS3) with SoftI2C(scl=7, sda=6).

Typical use:

    from machine import Pin, SoftI2C
    from ws1850s import WS1850S

    i2c = SoftI2C(scl=Pin(7), sda=Pin(6), freq=100000)
    rfid = WS1850S(i2c)

    while True:
        uid = rfid.read_uid()
        if uid:
            print("Card:", ":".join("%02X" % b for b in uid))
"""

import time


class WS1850S:
    # --- I2C address ---
    DEFAULT_ADDR = 0x28

    # --- Registers (same map as MFRC522) ---
    CommandReg      = 0x01
    ComIEnReg       = 0x02
    DivIEnReg       = 0x03
    ComIrqReg       = 0x04
    DivIrqReg       = 0x05
    ErrorReg        = 0x06
    Status1Reg      = 0x07
    Status2Reg      = 0x08
    FIFODataReg     = 0x09
    FIFOLevelReg    = 0x0A
    ControlReg      = 0x0C
    BitFramingReg   = 0x0D
    CollReg         = 0x0E
    ModeReg         = 0x11
    TxModeReg       = 0x12
    RxModeReg       = 0x13
    TxControlReg    = 0x14
    TxASKReg        = 0x15
    CRCResultRegH   = 0x21
    CRCResultRegL   = 0x22
    RFCfgReg        = 0x26
    TModeReg        = 0x2A
    TPrescalerReg   = 0x2B
    TReloadRegH     = 0x2C
    TReloadRegL     = 0x2D
    VersionReg      = 0x37

    # --- PCD (reader) commands ---
    PCD_IDLE        = 0x00
    PCD_CALCCRC     = 0x03
    PCD_TRANSCEIVE  = 0x0C
    PCD_AUTHENT     = 0x0E
    PCD_RESETPHASE  = 0x0F

    # --- PICC (card) commands ---
    PICC_REQIDL     = 0x26
    PICC_REQALL     = 0x52
    PICC_ANTICOLL   = 0x93
    PICC_SELECTTAG  = 0x93
    PICC_AUTHENT1A  = 0x60
    PICC_AUTHENT1B  = 0x61
    PICC_READ       = 0x30
    PICC_WRITE      = 0xA0
    PICC_HALT       = 0x50

    # --- Status codes ---
    MI_OK       = 0
    MI_NOTAGERR = 1
    MI_ERR      = 2

    DEFAULT_KEY = b"\xFF\xFF\xFF\xFF\xFF\xFF"

    # ------------------------------------------------------------------
    # Construction / low-level register access
    # ------------------------------------------------------------------
    def __init__(self, i2c, addr=DEFAULT_ADDR):
        self.i2c = i2c
        self.addr = addr
        self.init()

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val & 0xFF]))

    def _r(self, reg):
        return self.i2c.readfrom_mem(self.addr, reg, 1)[0]

    def _set_bits(self, reg, mask):
        self._w(reg, self._r(reg) | mask)

    def _clr_bits(self, reg, mask):
        self._w(reg, self._r(reg) & (~mask & 0xFF))

    # ------------------------------------------------------------------
    # Init / antenna / reset
    # ------------------------------------------------------------------
    def reset(self):
        self._w(self.CommandReg, self.PCD_RESETPHASE)
        time.sleep_ms(50)

    def antenna_on(self):
        if not (self._r(self.TxControlReg) & 0x03):
            self._set_bits(self.TxControlReg, 0x03)

    def antenna_off(self):
        self._clr_bits(self.TxControlReg, 0x03)

    def set_antenna_gain(self, gain):
        """gain: 0..7, written to bits 4..6 of RFCfgReg (0x00..0x70)."""
        self._w(self.RFCfgReg, (gain & 0x07) << 4)

    def init(self):
        self.reset()
        # Timer: f_timer = 13.56 MHz / (2*TPrescaler+1)
        self._w(self.TModeReg, 0x8D)
        self._w(self.TPrescalerReg, 0x3E)
        self._w(self.TReloadRegL, 30)
        self._w(self.TReloadRegH, 0)
        self._w(self.TxASKReg, 0x40)   # force 100% ASK
        self._w(self.ModeReg, 0x3D)    # CRC preset 0x6363
        self.antenna_on()

    def version(self):
        """Return raw VersionReg byte. WS1850S commonly reports 0xB2."""
        return self._r(self.VersionReg)

    # ------------------------------------------------------------------
    # Core transceive
    # ------------------------------------------------------------------
    def _to_card(self, command, send_data):
        back = []
        back_bits = 0
        status = self.MI_ERR
        irq_en = 0x00
        wait_irq = 0x00

        if command == self.PCD_AUTHENT:
            irq_en, wait_irq = 0x12, 0x10
        elif command == self.PCD_TRANSCEIVE:
            irq_en, wait_irq = 0x77, 0x30

        self._w(self.ComIEnReg, irq_en | 0x80)
        self._clr_bits(self.ComIrqReg, 0x80)
        self._set_bits(self.FIFOLevelReg, 0x80)   # flush FIFO
        self._w(self.CommandReg, self.PCD_IDLE)

        for b in send_data:
            self._w(self.FIFODataReg, b)

        self._w(self.CommandReg, command)
        if command == self.PCD_TRANSCEIVE:
            self._set_bits(self.BitFramingReg, 0x80)  # StartSend

        # Wait for completion or timer expiry
        i = 2000
        while True:
            n = self._r(self.ComIrqReg)
            i -= 1
            if not ((i != 0) and not (n & 0x01) and not (n & wait_irq)):
                break

        self._clr_bits(self.BitFramingReg, 0x80)

        if i != 0:
            if (self._r(self.ErrorReg) & 0x1B) == 0x00:
                status = self.MI_OK
                if n & irq_en & 0x01:
                    status = self.MI_NOTAGERR
                if command == self.PCD_TRANSCEIVE:
                    n = self._r(self.FIFOLevelReg)
                    last_bits = self._r(self.ControlReg) & 0x07
                    back_bits = (n - 1) * 8 + last_bits if last_bits else n * 8
                    if n == 0:
                        n = 1
                    if n > 16:
                        n = 16
                    for _ in range(n):
                        back.append(self._r(self.FIFODataReg))

        return status, back, back_bits

    def _calc_crc(self, data):
        self._clr_bits(self.DivIrqReg, 0x04)
        self._set_bits(self.FIFOLevelReg, 0x80)
        for b in data:
            self._w(self.FIFODataReg, b)
        self._w(self.CommandReg, self.PCD_CALCCRC)
        i = 0xFF
        while True:
            n = self._r(self.DivIrqReg)
            i -= 1
            if not ((i != 0) and not (n & 0x04)):
                break
        return [self._r(self.CRCResultRegL), self._r(self.CRCResultRegH)]

    # ------------------------------------------------------------------
    # PICC operations
    # ------------------------------------------------------------------
    def request(self, mode=PICC_REQIDL):
        """Probe for a card. Returns (status, ATQA-bits)."""
        self._w(self.BitFramingReg, 0x07)
        status, _, bits = self._to_card(self.PCD_TRANSCEIVE, [mode])
        if status != self.MI_OK or bits != 0x10:
            status = self.MI_ERR
        return status, bits

    def anticoll(self):
        """Run anticollision. Returns (status, [uid0..uid3, bcc])."""
        self._w(self.BitFramingReg, 0x00)
        status, back, _ = self._to_card(
            self.PCD_TRANSCEIVE, [self.PICC_ANTICOLL, 0x20]
        )
        if status == self.MI_OK:
            if len(back) == 5:
                chk = 0
                for i in range(4):
                    chk ^= back[i]
                if chk != back[4]:
                    status = self.MI_ERR
            else:
                status = self.MI_ERR
        return status, back

    def select_tag(self, uid):
        """Select a previously identified tag. Returns SAK byte or 0."""
        buf = [self.PICC_SELECTTAG, 0x70] + list(uid[:5])
        crc = self._calc_crc(buf)
        buf += crc
        status, back, bits = self._to_card(self.PCD_TRANSCEIVE, buf)
        if status == self.MI_OK and bits == 0x18:
            return back[0]
        return 0

    def auth(self, mode, block, key, uid):
        """Authenticate a sector. mode = PICC_AUTHENT1A or PICC_AUTHENT1B."""
        buf = [mode, block] + list(key) + list(uid[:4])
        status, _, _ = self._to_card(self.PCD_AUTHENT, buf)
        if status != self.MI_OK or not (self._r(self.Status2Reg) & 0x08):
            status = self.MI_ERR
        return status

    def stop_crypto1(self):
        self._clr_bits(self.Status2Reg, 0x08)

    def halt(self):
        buf = [self.PICC_HALT, 0x00]
        buf += self._calc_crc(buf)
        self._to_card(self.PCD_TRANSCEIVE, buf)
        self.stop_crypto1()

    def read_block(self, block):
        """Read one 16-byte block (must auth first). Returns (status, data)."""
        buf = [self.PICC_READ, block]
        buf += self._calc_crc(buf)
        status, back, _ = self._to_card(self.PCD_TRANSCEIVE, buf)
        if status != self.MI_OK or len(back) != 16:
            return self.MI_ERR, None
        return status, back

    def write_block(self, block, data):
        """Write 16 bytes to a block (must auth first)."""
        if len(data) != 16:
            raise ValueError("block data must be exactly 16 bytes")
        buf = [self.PICC_WRITE, block]
        buf += self._calc_crc(buf)
        status, back, bits = self._to_card(self.PCD_TRANSCEIVE, buf)
        if status != self.MI_OK or bits != 4 or (back[0] & 0x0F) != 0x0A:
            return self.MI_ERR
        payload = list(data)
        payload += self._calc_crc(payload)
        status, back, bits = self._to_card(self.PCD_TRANSCEIVE, payload)
        if status != self.MI_OK or bits != 4 or (back[0] & 0x0F) != 0x0A:
            return self.MI_ERR
        return self.MI_OK

    # ------------------------------------------------------------------
    # High-level convenience
    # ------------------------------------------------------------------
    def read_uid(self):
        """Return the 4-byte UID as a bytes object, or None if no card."""
        status, _ = self.request(self.PICC_REQIDL)
        if status != self.MI_OK:
            return None
        status, back = self.anticoll()
        if status != self.MI_OK or len(back) < 4:
            return None
        return bytes(back[:4])

    def is_present(self):
        """Non-destructive presence check."""
        status, _ = self.request(self.PICC_REQIDL)
        return status == self.MI_OK