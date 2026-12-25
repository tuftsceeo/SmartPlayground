# Rule Board

**NOT TESTED ON HARDWARE.** Two sliders make a rule for a wand. Design: [DESIGN.md](DESIGN.md).

## Open the page

Download `rule-board.html` and double-click it. It needs no internet. It runs the same MicroPython files as the wand and the board.

1. **Click** "Touch the wand here".
2. **Click** "Lay it flat", then the red button.
3. **Click** "Hold it upright", then the red button.
4. **Drag** "Point up": the lights go from blue to red.
5. **Move** the sliders and touch again to add a second rule.

"Set the ends by" at the top switches between showing it and the knob.

## Try it with a few children (10 minutes)

One tablet or laptop, one adult, 2 or 3 children, one at a time. Use "showing it". Set light to brightness before starting. Hide the lower part of the page.

| Minutes | Do | Watch for |
|---|---|---|
| 0–1 | Say "This makes the wand do things." Nothing else | What they touch first |
| 1–3 | Point at each slider picture: "What is this?" | Which pictures are misread |
| 3–6 | "Can you make the wand change color when you tip it?" | Do they set both sliders? Do they get the two ends? |
| 6–8 | "Can you make it play a sound too?" | Do they expect the first rule to stay? |
| 8–10 | Switch to "the knob", same color task | Which way needs fewer hints |

Write down each hint you give. A step that needs a hint from most children needs a redesign. A screen cannot show whether children can hold a real wand still while pressing; that needs hardware.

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
node tests/page.mjs
python3 tests/memory.py
python3 web/build.py --check
```

After changing anything in `wand/`, `board/`, `fakes/` or `web/`, run `python3 web/build.py`. `memory.py` needs the `micropython` command.
