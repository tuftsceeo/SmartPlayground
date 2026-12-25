# Day and Night (`twodisplays`)

Wand plus **two icon displays**. One display tells the day story (sun → chicken → flower →
butterfly), the other the night story (moon → owl → bat → star). Tapping the `day` or `night`
card on a wand moves that story on one picture, bright; the other display dims.

- **Files:** `twodisplays.py` (wand), `twodisplays_icon.py` (both displays run the same file).
- **Cards:** `day`, `night`.
- **Markers:** `[GAME_ICON: SHAPE_MOON, YELLOW]` · `[NFC_CARDS: "day", "night"]` · `[GAME_SETTINGS: {"wands": 2}]`
- **Which display is which:** no card or setup. The displays greet each other once a second and
  echo each other's address back; the display with the lower radio address is Day, the other is
  Night (settles within about 2 s of start). A display alone is Day. Uses only icons in
  `defaultIcons.js`: `sun chicken flower butterfly moon owl bat star`.
- **Lost messages:** a wand sends each pick 7 times in about 2 s, with a number, so the displays
  count it once.

## Teacher steps
1. Start Day and Night.
2. Point: sun, moon.
3. Tap day or night.
4. Watch the story grow.
