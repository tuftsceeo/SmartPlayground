"""First test on one real CrowPanel 5.79": the display and nothing else.

Copy board/epaper.py and board/config.py to the panel, then run this file.
It draws one picture (full refresh), adds a black square (partial), then clears
the square (partial). What to look for is in README.md.
"""

import time
import framebuf
import machine
from machine import Pin
import config as cfg
from epaper import Epaper, W, H

buf = bytearray(W * H // 8)
fb = framebuf.FrameBuffer(buf, W, H, framebuf.MONO_HLSB)
epaper = Epaper(machine.SPI(1, baudrate=4000000, sck=Pin(cfg.EPD_SCK), mosi=Pin(cfg.EPD_MOSI)),
                Pin(cfg.EPD_CS, Pin.OUT, value=1), Pin(cfg.EPD_DC, Pin.OUT),
                Pin(cfg.EPD_RST, Pin.OUT, value=1), Pin(cfg.EPD_BUSY, Pin.IN),
                Pin(cfg.EPD_POWER, Pin.OUT), cfg.UPSIDE_DOWN)


def show(how):
    epaper.start(buf, how)
    time.sleep_ms(20)
    if not epaper.busy():
        print(f"{how}: the display never said it was busy")
    while epaper.busy() and time.ticks_diff(time.ticks_ms(), epaper.started) < cfg.BUSY_LIMIT_MS:
        time.sleep_ms(1)
    print(f"{how}: {time.ticks_diff(time.ticks_ms(), epaper.started)} ms")
    epaper.finish(buf, how)


fb.rect(0, 0, W, H, 1)                       # touches all four edges
fb.text("TOP LEFT", 12, 12, 1)
fb.text("BOTTOM RIGHT", W - 110, H - 20, 1)
fb.text("ACROSS THE JOIN", 336, 60, 1)       # the two halves meet at x = 396
fb.line(296, 100, 496, 200, 1)
show("full")
time.sleep_ms(2000)
fb.fill_rect(100, 100, 80, 80, 1)
show("partial")
time.sleep_ms(2000)
fb.fill_rect(100, 100, 80, 80, 0)
show("partial")
