# Bag3 experiment: super splat companion bench. Sent to the C6 by ab_test.py.
# The radio takes its memory before anything else is loaded.
import ubluetooth
ubluetooth.BLE().active(True)
import machine
machine.Pin(3, machine.Pin.OUT).value(0)     # XIAO C6: RF switch on
machine.Pin(14, machine.Pin.OUT).value(0)    # onboard antenna
import sys
sys.path.insert(0, "/ssbench")
import ab_tester
ab_tester.Tester().run()
