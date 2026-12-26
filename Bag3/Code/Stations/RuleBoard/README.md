# Rule Board

**NOT TESTED ON HARDWARE.** Two sliders make a rule for a wand. Design: [DESIGN.md](DESIGN.md).

**On hold:** the look and the child's steps are being worked out first, in another session. No hardware work until then. The first HTML version is in [archive/html_prototype](archive/html_prototype/README.md).

## Firmware (draft)

`python3 gather.py OUT` makes `OUT/in` and `OUT/out`, one folder per CrowPanel. Add `--ends knob` for the knob. It uploads nothing. `/ruleboard_wand.py` must sit at the top level of the "in" panel.

**Parts**
- 2 CrowPanel ESP32 5.79" displays
- 2 NFC readers (code expects PN532 on I2C) and 14 slider stickers
- 1 wand sticker with the text `getcode:ruleboard@rule1`, away from the slider readers
- SparkFun Qwiic Twist, only for the knob

**Pins:** all in `board/config.py`, all UNCONFIRMED. `Epaper` in `board/epaper.py` is also unchecked against the chip's datasheet.

## Tests (from this folder)

```bash
node tests/mp.mjs tests/test_rules.py
node tests/mp.mjs tests/test_main.py
python3 -m pytest -q -o asyncio_mode=strict tests/test_with_repo_code.py
python3 tests/memory.py
```

`memory.py` needs the `micropython` command. `mp.mjs` uses the MicroPython copy in `archive/html_prototype/web/vendor/`.
