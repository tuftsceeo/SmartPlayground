# Hot Potato (`hotpotato`)

Wand only. Children pass one **potato card** around. The wand that last tapped it holds the
potato: a flame that turns yellow → orange → red as it gets hotter. After 8 passes the potato is
cooked: every wand celebrates, then a new round starts.

- **Files:** `hotpotato.py` (wand).
- **Cards:** `potato` (one card for the whole group).
- **Markers:** `[GAME_ICON: SHAPE_FLAME, ORANGE]` · `[NFC_CARDS: "potato"]` · `[GAME_SETTINGS: {"wands": 3}]`
- **Lights and sounds:** waiting = blue hand; catching = rising beep and a buzz; losing the potato
  = falling beep; cooked = rainbow win.
- **Rules:** a pass counts only when a wand that is not holding taps the card. Messages carry the
  pass count and round, and the holder repeats its message every 500 ms, so a wand that missed one
  catches up. If two wands reach the same count, the one with the lower `src` keeps the potato. The
  wand that cooked it repeats that for 3 s, so every wand celebrates.

## Teacher steps
1. Start Hot Potato.
2. Hand out the potato card.
3. Tap, then pass it.
4. Cooked? Everyone cheers!
