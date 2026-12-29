# Rule Board: design

**Session:** Rule Board. **NOT TESTED ON HARDWARE.** Children of about 5 to 7 make a rule for their wand with two big sliders. No reading needed. Follows Jenn's design r24 (2026-12-29). The look is not done: **the screens are placeholders in words** until the icons arrive.

## The child's steps

| Step | Child does | Screen 1 (top) | Screen 2 (bottom) | Wand |
|---|---|---|---|---|
| 1 | Slides slider 1 to what they will do | That input and its two ends | – | – |
| 2 | Slides slider 2 to what the wand will do | – | That output and its two ends | – |
| 3 | Presses a button at an end, if they want to change it | That end steps to its next choice | The same | – |
| 4 | Touches the wand to the board | – | Chime | Radio waves, then a green check and two notes |
| 5 | Plays | – | – | The rule runs |
| 6 | Makes another rule | New pick | New pick | Both run. A new rule for the same output replaces the old one |

- **Slider 1:** pitch, yaw, roll, light, side up, button, Splat.
- **Slider 2:** volume, tone, color, brightness, count, number, Splat.
- **One press is one step**, however long. The two ends are never the same: a press skips that choice. The wand button has two choices, so a press swaps them.
- **Button lights:** white; on screen 2 they take the color that end is set to.
- **Splat makes no rule yet.** Touching the wand then shows an amber question mark.
- **Left alone:** tone with no volume rule is loud; volume with no tone rule plays one note; color, count or number with no brightness rule is full brightness.

## What goes wrong

| Problem | Child sees | Way back |
|---|---|---|
| An answer is lost on the radio | Nothing; the wand asks up to 6 times in 1.5 s | None needed |
| Board off or out of range | Red radio waves, falling notes. Old rules keep running | Touch again |
| A slider is on Splat | Amber question mark | Slide, touch again |
| The handle rests between stops | The last pick stays | Slide on |
| One screen loses the other | Small broken line, top right, for the adult | Check its power |
| A slider reader fails | That slider does nothing; buttons still work | None; retried every 5 s |
| The board loses power | Both screens start again at the whole ranges | Slide, press again |
| Too many rules at once | The wand does all of them | Stop card or power off clears them |

## Rule format

One short JSON message (ESP-NOW, under 240 bytes):

`{"type":"rb_rule","h":"rule1","n":17,"r":{"i":"pitch","x":[0,10],"o":"color","y":[0,6]}}`

| Key | Meaning |
|---|---|
| `h`, `n` | Board id; the number from the wand's `rb_ask`, so an old answer is ignored |
| `i`, `x` | Input and its left and right ends: `pitch` `yaw` `roll` `light` 0–10, `side` 1–6, `button` 1 pressed, 0 released |
| `o`, `y` | Output at those ends: `volume` `tone` `bright` 0–10 (0 off), `color` 0–6 (red to violet), `count` 0–25, `number` 0–9 |

- `r` is `null` while there is no rule to give.
- `rb_ask`: the wand asks. `rb_pick`: each screen tells the other its half every second; screen 1 adds `n`, the rules given so far, and screen 2 chimes when it goes up.
- Slider coins say `rbi:pitch` or `rbo:color`.
- **Splat as an output** needs a range in `board/config.py`, a branch in the wand's `draw`, and the Splat Bar's messages.

## How the wand gets the rule

**Today's path, with no wand change.** The tap spot holds one sticker, `getcode:ruleboard@rule1`. The first touch copies the game `ruleboard.py`, as from the Broadcast Dial. The running game then reads the same sticker and asks only for the rule. The game takes one of the wand's three places for custom games.

## Smoothing and memory

- **Smoothing:** middle of three samples, then a running average. A step changes only when the input is clearly past it. The last 7% at each end counts as the end. A new side must win by 0.25 g.
- **Wand:** code, engine and six rules use at most 17.1 KB, loaded after the radio. Compiling needs 85 KB, against 90–145 KB for four games it runs today.
- **One screen:** at most 89 KB, after the radio. Both are upper bounds from a 64-bit computer, not device readings.

## Display limits

- **Panel maker** ([Good Display GDEY0579T93](https://www.good-display.com/product/439.html)): full refresh 3 s, partial 0.3 s at 25 °C; full after every 5 partials; refresh at least daily.
- **Elecrow** ([manual](https://www.elecrow.com/download/product/DIE01129S/User_Manual_for_ESP32_E-Paper_HMI_Display.pdf)): 6 s full refresh, 0 to 50 °C. **Below freezing it is out of range.**
- Both were read through search results. Elecrow's repository names the same chips (two SSD1683) and size, not the panel's maker.
- **So:** wait until nothing has changed for 0.35 s, then one partial refresh. A flashing full refresh comes after 5 partials, or 15 s untouched. Presses during a refresh count, and show at the next one.
