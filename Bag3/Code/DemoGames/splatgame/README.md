# Splat Colors (`splatgame`)

Wand plus Splats (one companion per Splat). A child taps a color card on the wand; every Splat
turns that color. Pressing a Splat flashes it white and plays a short note (stopped after 0.4 s),
and adds one row of light on the wand. Five presses fill the wand: it celebrates, every Splat
plays a short high note, and the count starts again.

- **Files:** `splatgame.py` (wand), `splatgame_splat.py` (each Splat companion).
- **Cards:** `red`, `green`, `blue`.
- **Markers:** `[GAME_ICON: SHAPE_BULLSEYE, MAGENTA]` · `[NFC_CARDS: "red", "green", "blue"]` · `[GAME_SETTINGS: {"splats": 2, "wands": 1}]`
- **Splat actions used:** `turnred turngreen turnblue turnwhite note_c note_e note_g note_c_high`.
  Only the Splat's lights; no companion `leds`. Every note is ended with `pad.off()` (note-off
  first) 400 ms after it starts, then the color is put back.
- The wand repeats the color once a second, so a late companion catches up.

## Teacher steps
1. Start Splat Colors.
2. Tap a color card.
3. Press the Splats!
4. Wand full? Celebrate!
