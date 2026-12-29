"""
Rule Board firmware, one CrowPanel. DRAFT: NOT TESTED ON HARDWARE.

The radio comes up before anything else is imported or built
(docs_and_design/2026-09-23-ap-memory-order.md).
"""

from code_link import NativeManager

mgr = NativeManager()
mgr.init()

import gc
import time
import framebuf
import machine
from machine import Pin
from neopixel import NeoPixel

import config as cfg
from board_setup import install_game
from buttons import Buttons
from code_sender import CodeSender
from epaper import Epaper, Plan, W, H
from nfc_reader import read_ndef_text
from pn532_bus import PN532Bus
from readers import SliderReader
from speaker import Speaker, RATE
from station import Station

GAMES_DIR = "/games"


def main():
    buf = bytearray(W * H // 8)
    fb = framebuf.FrameBuffer(buf, W, H, framebuf.MONO_HLSB)
    spi = machine.SPI(1, baudrate=4000000, sck=Pin(cfg.EPD_SCK), mosi=Pin(cfg.EPD_MOSI))
    epaper = Epaper(spi, Pin(cfg.EPD_CS, Pin.OUT, value=1), Pin(cfg.EPD_DC, Pin.OUT),
                    Pin(cfg.EPD_RST, Pin.OUT, value=1), Pin(cfg.EPD_BUSY, Pin.IN),
                    Pin(cfg.EPD_POWER, Pin.OUT))
    buttons = Buttons([Pin(n, Pin.IN, Pin.PULL_UP) for n in (cfg.BTN_LEFT, cfg.BTN_RIGHT)],
                      NeoPixel(Pin(cfg.BTN_LIGHTS), 2))
    i2c = machine.SoftI2C(sda=Pin(cfg.I2C_SDA), scl=Pin(cfg.I2C_SCL), freq=cfg.I2C_HZ)
    nfc = PN532Bus(i2c, cfg.NFC_ADDR)
    try:
        nfc.start()
    except Exception as e:
        print(f"slider reader: {e}")
    sender = None
    if cfg.PANEL == "in":
        install_game("/ruleboard_wand.py", GAMES_DIR, cfg.WAND)
        sender = CodeSender(mgr, games_dir=GAMES_DIR, host_id=cfg.BOARD_ID)
    speaker = None
    if cfg.PANEL == "out":
        speaker = Speaker(machine.I2S(0, sck=Pin(cfg.AMP_BCLK), ws=Pin(cfg.AMP_LRCLK),
                                      sd=Pin(cfg.AMP_DIN), mode=machine.I2S.TX, bits=16,
                                      format=machine.I2S.MONO, rate=RATE, ibuf=4096))
    station = Station(cfg, cfg.PANEL, mgr, epaper, fb, buf,
                      SliderReader(nfc, read_ndef_text), Plan(cfg), buttons, speaker)
    gc.collect()
    while True:
        while True:
            kind, data, mac = mgr.poll()
            if kind is None:
                break
            if not (sender and sender.handle(kind, data, mac)):
                station.heard(data, mac)
        if sender and sender.sessions:
            sender.handle(None, None, None)      # drops a wand that walked away
        station.step(busy_radio=bool(sender and sender.sessions))
        time.sleep_ms(1)


main()
