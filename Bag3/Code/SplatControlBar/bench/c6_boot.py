# Splat Bar bench: sent to the C6 by four_splats.py, never saved on it.
# The radio takes its memory before anything else is loaded.
import ubluetooth
ubluetooth.BLE().active(True)
ANTENNA = 0      # 0 = onboard, 1 = external (u.FL)
import machine
machine.Pin(3, machine.Pin.OUT).value(0)     # XIAO C6: RF switch on
machine.Pin(14, machine.Pin.OUT).value(ANTENNA)
import sys
sys.path.insert(0, "/barbench")
import c6_four
c6_four.cfg.SPLAT_LIMIT = 4
c6_four.Tester().run()
