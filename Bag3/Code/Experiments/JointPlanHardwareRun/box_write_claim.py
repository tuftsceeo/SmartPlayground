# box_write_claim.py -- run ON the Box via `mpremote resume run` (bench, joint hardware run).
# Writes the text in TEXT to the next tag held on the Box's reader, using the Box's own
# card_writer (same pins as bbox_server._init_nfc), then reads it back. Radio off first:
# NFC and the radio never run together on the Box. Waits up to WAIT_S for a tag.
import time
import machine
import network
from card_writer import NfcWriter, existing_text, write_text

TEXT = "claim@004c"
WAIT_S = 240

for i in (network.STA_IF, network.AP_IF):
    try:
        network.WLAN(i).active(False)
    except Exception as e:
        print("radio off:", e)
i2c = machine.SoftI2C(sda=machine.Pin(9), scl=machine.Pin(10), freq=100_000)
nfc = NfcWriter(i2c, 0x28)
nfc.init()
nfc.antenna_on()
print("READY: hold a tag on the Box reader")
t0 = time.time()
tag = None
while time.time() - t0 < WAIT_S:
    tag = nfc.detect_tag(500)
    if tag:
        break
    time.sleep_ms(1)
if not tag:
    print("RESULT: no tag in %d s" % WAIT_S)
else:
    print("tag", tag['uid_hex'], tag['tag_type'], "before:", repr(existing_text(nfc, tag)))
    ok = write_text(nfc, tag, TEXT)
    time.sleep_ms(200)
    tag2 = nfc.detect_tag(1000) or tag
    print("RESULT: write %s, read back %r" % ("OK" if ok else "FAILED", existing_text(nfc, tag2)))
nfc.antenna_off()
