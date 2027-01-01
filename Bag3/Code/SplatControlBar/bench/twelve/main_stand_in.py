# main.py of a stand-in Splat. setup_board.py fills in NUMBER and KIND.
NUMBER = 0
KIND = ""
import machine
if KIND == "capsule":
    machine.Pin(46, machine.Pin.OUT).value(1)    # first: without it a Capsule goes off on battery
import ubluetooth
ubluetooth.BLE().active(True)                    # the radio takes its memory before the rest
import sys
ROOT = "/flash" if "flash" in __import__("os").listdir("/") else ""
if ROOT + "/" not in sys.path:
    sys.path.insert(0, ROOT + "/")
import stand_in
stand_in.main(NUMBER, KIND, ROOT)
