# Rule Board

**NOT TESTED ON HARDWARE.** Two sliders and four buttons make a rule for a wand. Design: [DESIGN.md](DESIGN.md). Firmware only; the first HTML version is in [archive/html_prototype](archive/html_prototype/README.md).

## Only a real wand or board can confirm

**Wand**
1. **Axis directions.** Assumed: pitch is z (face up −1 g, face down +1), yaw is y (right side up −1, left side up +1), roll is x (upright −1, upside down +1). If one is wrong, change `AXIS` and `UP` in `wand/ruleboard.py`.
2. **Side numbers.** Assumed: 1 face up, 6 face down. Change `FACES` in `board/config.py`.
3. **Volume.** Ten loudness steps may not sound different; the wand's own code uses one level.
4. **Light.** Whether every wand has the light sensor, and whether it sees the wand's own LEDs.
5. **Tap spot.** Whether the wand reads the sticker through about 3 mm of wood.
6. **Memory** on the wand, and room for the game beside three others.

**Board**
1. **Display driver.** Checked against Elecrow's example code and the chip's datasheet, on a fake, not on a panel. Still open:
   - which way up it is (assumed: ribbon cable on the left; else set `UPSIDE_DOWN` in `board/config.py`);
   - the quick refresh: we send `0xFF` where Elecrow sends `0xDC`. Ours also reads the temperature and switches the high voltage off after;
   - that the quick refresh compares with the last picture. Elecrow never states it; most of its examples set that memory to white after clearing.
2. **Every pin and address** in `board/config.py`. The display pins match Elecrow's schematics; the rest are our choice, on pins that reach its 20-pin header.
3. **Slider readers:** 34 mm coin spacing, both readers running at once, and what is read between stops.
4. **Buttons:** bounce shorter than 30 ms, and color order and brightness of the lights.
5. **Speaker:** loudness, and pops at the start or end of a sound.
6. **Power:** whether 3.3 V holds with everything on, and with the switch cutting off mid-refresh.
7. **Refresh time and ghosting**, also when cold.
8. **Radio memory** at start-up, with everything else loaded after it.
9. **Loading code** without reaching the boot button.

## Firmware (draft)

```bash
python3 gather.py OUT
```

This makes `OUT/in` (screen 1) and `OUT/out` (screen 2). It uploads nothing. `/ruleboard_wand.py` must sit at the top level of screen 1.

- **Settings:** `board/config.py` holds the pins, each button's choices, the ends at power-on, sounds, light colors, and what shows when a wand has both a count and a number rule.
- **Icons:** put `art/<name>.bin` in this folder, for example `pitch.bin` or `pitch-0.bin`. Each replaces its placeholder word. The format is at the top of `board/pictures.py`.

**Parts:** 2 CrowPanel ESP32 5.79" displays, 2 PN532 readers, 14 slider coins, 4 NeoKey buttons, 1 MAX98357 amplifier and speaker, 1 wand sticker with the text `getcode:ruleboard@rule1`.

## First test on one display

One CrowPanel on USB, nothing else wired. Copy `board/epaper.py` and `board/config.py` to it, then run `tests/one_panel.py`. Takes about a minute. Look for:

1. A thin frame on all four edges, "TOP LEFT" readable at top left. Mirrored, upside down or white-on-black text is a driver mistake.
2. "ACROSS THE JOIN" and the slanted line unbroken in the middle.
3. A black square that appears, then goes, with no full flash.
4. The printed times: about 3000 to 6000 ms for full, 300 ms for partial.

## The display

- **CrowPanel 5.79", 792 x 272, black and white, no touch.** Elecrow's schematics (V1.0, V1.2, V1.3) have no touch chip or touch connector. Its own inputs are two buttons (GPIO 2, 1) and a dial switch (GPIO 6, 4, 5).
- **Source:** [Elecrow's repository](https://github.com/Elecrow-RD/CrowPanel-ESP32-5.79-E-paper-HMI-Display-with-272-792), commit `4a33ac0`. It has no license of its own, so none of its files are copied here.
- **Refresh:** full flashes black and white; partial does not, but leaves faint ghosts. Elecrow also has a fast full refresh (`0xC7`), not used here.
- **Sleep:** not used. Each refresh ends with the high voltage off, and waking from sleep needs a reset.

## Tests (from this folder)

```bash
node tests/mp.mjs tests/test_rules.py
```
```bash
node tests/mp.mjs tests/test_main.py
```
```bash
node tests/mp.mjs tests/test_pictures.py
```
```bash
node tests/mp.mjs tests/test_epaper.py
```
```bash
python3 -m pytest -q -o asyncio_mode=strict tests/test_with_repo_code.py
```
```bash
python3 tests/memory.py
```

`memory.py` needs the `micropython` command. `mp.mjs` uses the MicroPython copy in `archive/html_prototype/web/vendor/`. Add a folder name after `test_pictures.py` to save eight screens as pictures.
