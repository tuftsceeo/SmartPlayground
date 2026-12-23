# Splat Colors (`splatgame`)

Wand plus Splats (one companion per Splat). A child taps a color card on the wand; every Splat
turns that color. Pressing a Splat flashes it white for 0.2 s and plays the short "cat" sound, and adds
one row of light on the wand. Five presses fill the wand: it celebrates, every Splat flashes
white and meows, and the count starts again.

- **Files:** `splatgame.py` (wand), `splatgame_splat.py` (each Splat companion).
- **Cards:** `red`, `green`, `blue`.
- **Markers:** `[GAME_ICON: SHAPE_BULLSEYE, MAGENTA]` · `[NFC_CARDS: "red", "green", "blue"]` · `[GAME_SETTINGS: {"splats": 2, "wands": 1}]`
- **Splat actions used:** `turnred turngreen turnblue turnwhite cat`. Only the Splat's lights; no
  companion `leds`. No notes: the game was written on 2026-12-02, when one note sent with the old
  note bytes did not stop on noteOff. With the current bytes noteOff has worked (test H1, one Splat,
  2026-12-03), so notes are an option now.
- The wand repeats the color once a second, so a late companion catches up.

## Teacher steps
1. Start Splat Colors.
2. Tap a color card.
3. Press the Splats!
4. Wand full? Celebrate!
