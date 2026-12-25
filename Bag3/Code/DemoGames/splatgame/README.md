# Splat Colors (`splatgame`)

Wand plus Splats (one companion per Splat). A child taps a color card on the wand; every Splat
turns that color. Pressing a Splat flashes it white for 0.2 s and plays the short "cat" sound, and adds
one row of light on the wand. Five presses fill the wand: it celebrates, every Splat flashes
white and meows, and the count starts again.

- **Files:** `splatgame.py` (wand), `splatgame_splat.py` (each Splat companion).
- **Cards:** `red`, `green`, `blue`.
- **Markers:** `[GAME_ICON: SHAPE_BULLSEYE, MAGENTA]` · `[NFC_CARDS: "red", "green", "blue"]` · `[GAME_SETTINGS: {"splats": 2, "wands": 1}]`
- **Splat actions used:** `turnred turngreen turnblue turnwhite cat`. Only the Splat's lights; no
  companion `leds`. No notes: on hardware a held note droned and `pad.off()` did not reliably stop
  it, so the game uses only the short "cat" sound, as the companion firmware does.
- **Who decides:** one wand. It repeats the color, the press count and the number of wins every
  500 ms; the other wands and the Splats copy them, so a late companion catches up. If it goes quiet
  for 4 s, another wand takes over. A card tapped on another wand is repeated until the color shows.
- **Lost messages:** a Splat sends its total presses, not "one press", and repeats it for 2 s.

## Teacher steps
1. Start Splat Colors.
2. Tap a color card.
3. Press the Splats!
4. Wand full? Celebrate!
