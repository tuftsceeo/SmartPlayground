# Class Vote (`vote`)

Wands plus one icon display. Each child taps the `apple` or `banana` card once; the wand shows a
heart in that color, and a second tap is refused with a gentle sound. The display shows two bars
(red apple left, yellow banana right) with the count above each: one row per vote, up to 10
rows; the numbers keep counting past 10. The `newvote` card clears every wand and the display.

- **Files:** `vote.py` (wand), `vote_icon.py` (display).
- **Cards:** `apple`, `banana`, `newvote` (teacher).
- **Markers:** `[GAME_ICON: SHAPE_PLUS, LIME]` · `[NFC_CARDS: "apple", "banana", "newvote"]` · `[GAME_SETTINGS: {"wands": 4}]`
- **One vote each:** the display counts the first vote it hears from each wand's radio address in
  the current round; wands repeat their vote once a second, so a missed message is filled in. One
  display repeats the round number every 500 ms, so a wand that missed `newvote` resets too; if it
  goes quiet for 4 s, the other display takes over. The wand that tapped `newvote` repeats it until
  a display shows the new round.

## Teacher steps
1. Start Class Vote.
2. Tap apple or banana.
3. Watch the bars.
4. Tap newvote to restart.
