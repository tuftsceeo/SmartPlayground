# stall_hub.py -- TEST ONLY (issue 1 reproduction, test S). Not device code.
# Runs on whichever wand is plugged in, in place of its main.py, then the
# wand's own main.py is put back. It announces itself as a teacher hub and
# sends a heartbeat every 5 s, but never reads its USB input, so the app's
# writes fill the USB receive buffer and stall: a send stuck on Sending.
# Uses no radio.
import json
import time


def say(obj):
    print(json.dumps(obj))


say({"type": "identity", "device": "broadcast_dial", "version": "stall-stub",
     "w": 240, "h": 240, "nfc": False, "nfc_kind": None,
     "host_id": "0000", "upload": 1})
while True:
    say({"type": "heartbeat", "up": time.ticks_ms(), "mem": 0})
    time.sleep_ms(5000)
