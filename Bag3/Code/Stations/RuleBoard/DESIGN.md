# Rule Board: design

**Session:** Rule Board. **NOT TESTED ON HARDWARE.** Children of about 5 to 7 make a rule for their wand with two big sliders. No reading needed.

## The child's steps

| Step | Child does | Top display ("in") | Bottom display ("out") | Wand |
|---|---|---|---|---|
| 1 | Slides the top slider | The input, first end to second end: moon to sun, flat to upright | The output in five steps, lined up with the picture above | – |
| 2 | Slides the bottom slider | No change | Few lights to many, drop (blue) to apple (red), low note to high | – |
| 3 | Touches the wand to the board | No change | No change | Blue-green radio waves, then a green check and two notes |
| 4 | **Showing it:** holds the wand one way and presses, then the other way and presses | No change | No change | Shows the first end's look, then the second's |
| 5 | Plays | – | – | The rule runs |
| 6 | Makes another rule | New pick | New pick | Both rules run. A new rule for the same output replaces the old one |

- **Knob instead of step 4:** before touching, the child turns the knob to change the framed end and pushes it to move the frame. The knob glows in the picked color.
- **Button rules** are if-else: up is one end, held down is the other. The display shows two pictures with a bar between, and step 4 is skipped.
- **Nothing is timed or counted.** One press is one press, however long.
- **Test showing it first.** It needs no extra part, and the child's own movement is the setting.

## What goes wrong

| Problem | Child sees | Way back |
|---|---|---|
| An answer is lost on the radio | Nothing; the wand asks up to 6 times in 1.5 s | None needed |
| Board off or out of range | Red radio waves, falling notes. Old rules keep running | Touch again |
| A slider is on its open place | Dashed empty frame; amber question mark on the wand | Slide, touch again |
| Both ends shown the same way | Amber question mark | Hold it differently, press again |
| Walks away between the two ends | The wand still shows an end and blinks | Press, or touch the board again |
| One display loses the other | Small broken line at the top, for the adult | Check its power |
| Too many rules at once | The wand does all of them | Stop card or power off clears them all |

## Rule format

The rule is one short JSON message (ESP-NOW, under 240 bytes):

`{"type":"rb_rule","h":"rule1","n":17,"r":{"i":"tilt","o":"color","k":"go","a":4,"b":0,"t":1}}`

| Key | Meaning |
|---|---|
| `h`, `n` | Board id; the number from the wand's `rb_ask`, so an old answer is ignored |
| `i` | `light` `tilt` `pitch` `roll` `button` `shake` |
| `o` | `number` 0–25, `shape` 0–4, `color` 0–5, `bright` 0–10, `note` 0–8 (0 is silent), `volume` 0–10 |
| `k` | `go` (proportional) or `if` (if-else) |
| `a`, `b` | Output at the first and second end. `a` above `b` runs backwards; equal is constant |
| `t` | 1: the child shows the ends on the wand |

`r` is `null` while a slider is on its open place. Other messages: `rb_ask` (wand, broadcast) and `rb_pick` (each panel tells the other its half every second). Slider stickers say `rbi:tilt` or `rbo:color`.

**A later output such as "a Splat"** takes the open place: a new `o` name, a row in `STOPS` and `START`, one picture, and one branch in the wand's `draw`. A wand with the older game shows red waves. It waits for the Splat Bar's messages.

## How the wand gets the rule

**Today's path is reused, with no wand change.** The spot holds one sticker, `getcode:ruleboard@rule1`. The first touch copies the game `ruleboard.py`, as from the Broadcast Dial. The running game then reads the same sticker and asks only for the rule. The cost: the game takes one of the wand's three places for custom games.

## Smoothing and memory

- **Smoothing:** middle of three samples, then a running average. A step changes only when the input is clearly past it. The last 7% at each end counts as the end, so children reach it.
- **Memory:** the game loads after the radio, like every pulled game. Code, engine and six rules use at most 16.3 KB. Compiling needs 89 KB, against 90–145 KB for `melody` and `gestures`. These are upper bounds from a 64-bit computer, not wand readings.

## Display limits

- **Panel maker** ([Good Display GDEY0579T93](https://www.good-display.com/product/439.html)): full refresh 3 s, partial 0.3 s at 25 °C; full after every 5 partials; refresh at least daily.
- **Elecrow** ([manual](https://www.elecrow.com/download/product/DIE01129S/User_Manual_for_ESP32_E-Paper_HMI_Display.pdf)): 6 s full refresh, 0 to 50 °C. **Below freezing it is out of range.**
- Both were read through search results (sites blocked here). That Elecrow uses this panel is an inference.
- **So:** wait until the slider rests 0.35 s, then one partial refresh. Do the flashing full refresh after 5 partials, or after 15 s untouched.
- **Black and white only:** each color is a thing that has it (apple, carrot, banana, leaf, drop, grapes). Real color comes from the wand and the knob.
