# Splat control bar, main board: this file goes to /main.py there. NOT VERIFIED ON HARDWARE.
# The radio takes its memory before anything else is loaded (AGENTS.md).
try:
    import network, espnow
    from machine import Pin
    Pin(3, Pin.OUT).value(0)       # XIAO C6: RF switch on
    import time
    time.sleep_ms(100)
    Pin(14, Pin.OUT).value(0)      # onboard antenna
    network.WLAN(network.STA_IF).active(True)
    _e = espnow.ESPNow()
    _e.config(rxbuf=4096)
    _e.active(True)
    del _e
except Exception as _err:
    print("  [WARN] radio:", _err)

import bar_main
bar_main.start()
