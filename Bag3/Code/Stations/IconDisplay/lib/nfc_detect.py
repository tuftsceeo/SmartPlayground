"""
nfc_detect.py -- find whichever NFC reader is fitted and return it ready.

The v2 display takes either reader the Bag3 devices use:

    PN532   at I2C 0x24  (the wands)          -> pn532.PN532
    WS1850S at I2C 0x28  (Box, Dial, v1 disp) -> nfc_ws1850s.Ws1850sReader

Both objects answer the same four calls nfc_reader.py makes
(read_passive_target, mifare_auth_block, mifare_read_block,
ntag_read_page), so code above this module does not need to know which one
it got.

    reader, kind, info = detect(i2c)
    # kind: "pn532", "ws1850s" or None; info: firmware tuple, version byte,
    # or the list of addresses the scan found when nothing matched.
"""

import time

PN532_ADDR = 0x24
WS1850S_ADDR = 0x28


def _begin_pn532(i2c):
    from pn532 import PN532
    nfc = PN532(i2c, PN532_ADDR)
    # A PN532 that was powered down wakes on the first transfer, which may
    # fail; the wand's main.py retries for the same reason.
    last = None
    for _ in range(3):
        try:
            return nfc, nfc.begin()
        except Exception as e:
            last = e
            time.sleep_ms(50)
    raise last


def _begin_ws1850s(i2c):
    from nfc_ws1850s import Ws1850sReader
    nfc = Ws1850sReader(i2c, WS1850S_ADDR)
    return nfc, nfc.begin()


def detect(i2c):
    try:
        found = i2c.scan()
    except Exception as e:
        print(f"  [NFC] I2C scan failed: {e}")
        return None, None, []
    if PN532_ADDR in found:
        try:
            nfc, fw = _begin_pn532(i2c)
            return nfc, "pn532", fw
        except Exception as e:
            print(f"  [NFC] PN532 at 0x24 did not start: {e}")
    if WS1850S_ADDR in found:
        try:
            nfc, ver = _begin_ws1850s(i2c)
            return nfc, "ws1850s", ver
        except Exception as e:
            print(f"  [NFC] WS1850S at 0x28 did not start: {e}")
    return None, None, found
