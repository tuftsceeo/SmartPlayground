# Splat Bar bench: the board's side of knob_log.py. Sent over USB, never saved.
# Reads the knob every 10 ms, just as lib/bar_knob.py does, and sends every read:
#   K t dt.status.count dt.status.count ...     t = ms of the read before the first one
# "x" instead of status.count: the knob did not answer. No radio, no lights.
SDA, SCL, EVERY_MS = 22, 23, 10
import machine
import select
import sys
import time

ADDR = 0x3F


def main():
    i2c = machine.SoftI2C(sda=machine.Pin(SDA), scl=machine.Pin(SCL), freq=100_000)
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    heard = last = begun = time.ticks_ms()
    row = []
    while time.ticks_diff(last, heard) < 20000:      # else the laptop is gone
        now = time.ticks_ms()
        if time.ticks_diff(now, last) >= EVERY_MS:
            try:
                i2c.writeto(ADDR, b"\x01")
                d = i2c.readfrom(ADDR, 6)
                if d[0] & 4:                         # clicked stays set until cleared
                    i2c.writeto(ADDR, b"\x01\x00")
                read = f"{d[0]}.{d[4] | d[5] << 8}"
            except OSError:
                read = "x"
            row.append(f"{time.ticks_diff(now, last)}.{read}")
            last = now
            if len(row) == 20:
                print("K", begun, " ".join(row))
                row, begun = [], now
        if poll.poll(0):
            sys.stdin.read(1)
            heard = now
        time.sleep_ms(1)


if __name__ == "__main__":
    main()
