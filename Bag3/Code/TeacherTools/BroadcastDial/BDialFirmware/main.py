"""
main.py — boots Broadcast Dial firmware on M5 Dial 2 (UIFlow2).

Writes to /flash. Never let a bare traceback hit stdout.
"""

DEBUG = False

# The backup send (send_mode.py) restarts the Dial with this flag set. It goes
# before anything else runs, so a crash or a pulled cable leads back to normal.
import os
import machine
try:
    os.remove("/flash/send.flag")
    SENDING = machine.reset_cause() != machine.PWRON_RESET
except OSError:
    SENDING = False

try:
    if SENDING:
        from send_mode import run
        run()
    else:
        from bdial_server import BdialServer
        BdialServer(debug=DEBUG).run()
except KeyboardInterrupt:
    pass
except Exception as e:
    import io
    import sys
    import json
    b = io.StringIO()
    sys.print_exception(e, b)
    try:
        print(json.dumps({
            "type": "fatal",
            "msg": "%s: %s" % (type(e).__name__, e),
            "tb": b.getvalue()[-400:],
        }))
    except Exception:
        print('{"type":"fatal","msg":"unprintable error"}')
    if SENDING:
        import time
        time.sleep_ms(200)      # let USB send it
        machine.reset()
