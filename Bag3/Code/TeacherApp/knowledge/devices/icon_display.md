# Device: Icon display  (`[DEVICE: icon]`)

## What it is and who sees it

A 16×16 grid of colored lights (256 pixels) that shows one big picture the **whole class** can see
from across the room. Board: XIAO ESP32-C6. It usually shows what the wands are doing: a team's
score, whose turn it is, a picture that matches a tag.

It has **no buzzer, no motion sensor and no button**. It may have a tag reader: a game
can use it, but must also work when there is none.

## Without a display game: station mode

With no game running, every display obeys these messages from any wand game, so a wand game can
use the display without writing a display file:

| Wand game sends | Display shows |
|---|---|
| `enow.broadcast({"type": "show", "icon": "frog"})` | that icon (a name from the icon list), for up to 60 s |
| `enow.broadcast({"type": "show", "text": "12"})` | up to 4 characters: digits, space, `-`, `:`, `.` |
| `enow.broadcast({"type": "show", "px": [[row, col, [r, g, b]], ...]})` | up to 7 pixels on a dark panel; a longer message is never sent, and each message replaces the last picture. For anything bigger use an icon |
| `enow.broadcast({"type": "dance", "s": ["jump", "spin", "wave", "freeze"]})` | loops the dance, one move every 2 s, up to 6 moves, for up to 10 minutes. Only these four moves exist |

Never use `"show"` or `"dance"` as a game's own message type. Nothing says which wand sent a
message, and every display shows the same thing. A stop, a tag tap or a game on the display ends what
station mode shows.

## The `play()` contract

Use these three arguments, unless children tap the game's own tags on the display (see "A display
that reads the game's tags" below):

```python
def play(nfc, panel, enow):
```

| Argument | What it is | Notes |
|---|---|---|
| `nfc` | an `NfcReader`, **already built** (unlike the wand, which builds its own) | **May be `None`** when no reader is fitted — guard with `if nfc is not None:` |
| `panel` | the 16×16 display (`icon_matrix.Matrix`) | The only one; never build another |
| `enow` | ESP-NOW manager, already started | Poll every loop |

Never create another `ESPNowManager` or `Matrix`. Two light drivers on one pin fight each other.
Never keep `panel`, `nfc` or `enow` in a module-level variable or register a callback on `enow`:
they outlive the game and break the next one.

## Canonical template

```python
"""
<Game title> — <one line on what the class sees>
"""
import time

from display_tags import exit_tags_excluding
import icon_store
import shapes

# Start signature: the wand file's GAME_ICON, color as that leds color's RGB.
GAME_ICON = (shapes.SHAPE_STAR, (30, 190, 50))   # SHAPE_STAR, MINT
_EXIT_TAGS = exit_tags_excluding("your_game")
COMMANDS = _EXIT_TAGS

IDLE_ICON = "ready_green_check"   # the app shows this as the game's picture
IDLE_INTENSITY = 0.12
ACTIVE_INTENSITY = 0.30
NFC_EVERY = 12
LOOP_MS = 40


def _show(panel, intensity):
    panel.set_intensity(intensity)
    panel.draw_bytes(panel.src)


def play(nfc, panel, enow):
    frame = 0
    try:
        panel.set_intensity(ACTIVE_INTENSITY)
        shapes.draw_shape(panel, GAME_ICON[0], GAME_ICON[1])   # start signature, ~1 s
        time.sleep_ms(1000)
        icon_store.read_icon("ready_green_check", into=panel.src)
        _show(panel, IDLE_INTENSITY)
        while True:
            frame += 1

            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if msg_type == "raw" and isinstance(data, dict):
                if data.get("type") == "yourmsg":
                    icon_store.read_icon("whale", into=panel.src)
                    _show(panel, ACTIVE_INTENSITY)

            if nfc is not None and frame % NFC_EVERY == 0:
                cmd, _uid = nfc.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return

            time.sleep_ms(LOOP_MS)
    finally:
        panel.clear()
```

Set `GAME_ICON` to the same shape and color as the wand file's, writing the color as its RGB
from the wand's `leds` palette (for example `ORANGE` is `(120, 40, 0)`); for `WHITE` and `PINK` use the
values in the table below instead, or they look wrong on this panel. The display has fewer
shapes than the wand: it has **no** `SHAPE_CIRCLE`, `SHAPE_TRIANGLE`, `SHAPE_HAND`,
`SHAPE_SNOWFLAKE`, `SHAPE_HALF`, `SHAPE_DOUBLE` or `SHAPE_REST`, and naming one stops the game
from loading. Never give a game one of these as its signature; pick another (for example
`SHAPE_HEART`, `SHAPE_STAR`, `SHAPE_DIAMOND`, `SHAPE_MUSIC`) for the wand and the display alike.
Replace `"your_game"` and `"yourmsg"` with the game's slug, and `"ready_green_check"` / `"whale"`
with icon names from the list sent with the request.

## A display that reads the game's tags

The three-argument game sees only exit tags. When children tap the game's **own** tags on the display,
use the wand's arguments and build the reader in the game. This is a complete game:

```python
"""
Animal Show — tap an animal tag on the display to see its picture
"""
import time

from nfc_reader import NfcReader
from display_tags import exit_tags_excluding
import icon_store
import shapes

GAME_ICON = (shapes.SHAPE_HEART, (30, 190, 50))
_EXIT_TAGS = exit_tags_excluding("animal_show")
COMMANDS = {"whale", "frog"} | _EXIT_TAGS

NFC_EVERY = 6
LOOP_MS = 40


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    # leds is the 16x16 panel; buz, accel and batt are None on the display
    panel = leds
    reader = NfcReader(nfc, COMMANDS) if nfc is not None else None
    frame = 0
    try:
        panel.set_intensity(0.15)
        shapes.draw_shape(panel, GAME_ICON[0], GAME_ICON[1])
        time.sleep_ms(1000)
        while True:
            frame += 1
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return
            if reader and frame % NFC_EVERY == 0:
                cmd, _uid = reader.read_command(timeout=100)
                if cmd in _EXIT_TAGS:
                    return
                if cmd == "whale":
                    icon_store.read_icon("whale", into=panel.src)
                    panel.draw_bytes(panel.src)
                elif cmd == "frog":
                    icon_store.read_icon("frog", into=panel.src)
                    panel.draw_bytes(panel.src)
            time.sleep_ms(LOOP_MS)
    finally:
        panel.clear()
```

- Everything else on this page still applies: `leds` here is the panel, never the wand's 5×5 grid, and
  never touch `buz` or `accel`.
- Never import `leds` or `game_tags`: the display does not have them, and the app refuses the file.
- List the tags in `[NFC_CARDS: ...]`.
- Not every display has a reader. If the game cannot be played without one, say so in the reply.
- The practice window cannot run this kind of display game yet: say so, and that it needs trying on
  the display itself.

## API

### The panel

| Call | What it does |
|---|---|
| `panel.set_intensity(v)` | Brightness, 0.0–0.50, used by the **next** `draw_bytes`, `set_pixels` or `redraw()` |
| `panel.draw_bytes(src)` | Show 768 bytes: 256 (r, g, b) triples, row by row from the top-left |
| `panel.set_pixels(triples)` | Change some pixels: `(index, r, g, b)`, index 0–255 |
| `panel.clear()` | All off |
| `panel.redraw()` | Re-show the last picture at the current brightness |
| `panel.src` | The 768-byte frame buffer; draw into it instead of making a new one |

Pixel index = `row * 16 + col`, both 0–15, from the top-left.

**Brightness:** 0.50 is a hard ceiling (more would overload the power supply). A picture that stays
up all session should sit at 0.10–0.15; use 0.25–0.35 for a short celebration.

### Named icons

Pictures are stored on the display by name. Refer to them by name; never paste pixel data into a
game.

```python
import icon_store
icon_store.read_icon("whale", into=panel.src)
panel.draw_bytes(panel.src)
```

Use **only** names from "ICONS CURRENTLY AVAILABLE" sent with the request. Always write the
name as a quoted string directly inside the `read_icon("…")` call, as above: the app checks only
names written that way, and a name passed in a variable or looked up from a list is not checked.
If the game needs a picture that is not in the list, say so and suggest the closest one.

A display game that hits a mistake **while running**, such as a misspelled icon name, gives no error
message. Check every name against the list before sending. What the teacher sees:

- **Right after a send** (the new game starts by itself): the display can go dark or keep its last
  picture, and stop answering. Turn it off and on, then send the corrected game.
- **Started by Start or a Play tag:** the display goes back to its green ready square, as if no game had
  started.
- A game that cannot load, or that calls something with the wrong number of values, shows a red X.

### Live numbers and shapes — `draw16`

For values known only while playing (a score, a countdown, a bar). For everything else, use a named
icon; a drawn picture looks better than one built from rectangles.

```python
import draw16
draw16.clear(panel.src)
draw16.number(panel.src, score, 5, color=(0, 200, 60))   # row 5, centered
draw16.show(panel)
```

- Shapes: `px(src, row, col, color)`, `rect` / `frame` / `line` `(src, r0, c0, r1, c1, color)` (two
  corners, both included, not a width and height), `circle(src, row, col, radius, color)`,
  `ellipse(src, row, col, r_row, r_col, color)`, `clear(src)`.
- Text: `text(src, s, row, col, color)`, `width(s)` (3×5 font: only digits, space, `- : .`). Flush:
  `show(panel)`.
- **All coordinates are `(row, col)`**, from the top-left.
- Drawing calls take `panel.src`, not `panel`, and do not display anything. Draw the whole frame,
  then call `draw16.show(panel)` **once**; showing after each shape flickers.
- `draw16.number(src, value, row, col=None, color=..., spacing=1)` — `col=None` centers it, so a
  score going from 9 to 10 does not jump sideways.
- Redraw only when something changed.
- **Show different meanings with different colors**, not a bright and a dim version of one
  color: at the usual 0.12–0.15 intensity a dim color looks switched off. Anything children need to
  see should have at least one of red, green or blue around 120 or more. Dark greys are only for
  background or empty slots.
- **Equal red, green and blue is NOT white or gray on these lights** — `(200, 200, 200)` shows
  pink, and `(45, 45, 45)` a dim maroon. Use these values (LED duty, measured on the panel):

  | Want | Use |
  |---|---|
  | White | `(185, 255, 150)` |
  | Light gray | `(131, 180, 106)` |
  | Gray (empty slot) | `(80, 110, 65)` |
  | Red | `(255, 0, 0)` |
  | Orange | `(255, 60, 0)` |
  | Yellow | `(255, 150, 0)` |
  | Green | `(20, 160, 0)` |
  | Blue | `(0, 0, 255)` |
  | Sky blue | `(0, 60, 200)` |
  | Purple | `(100, 0, 255)` |
  | Pink | `(255, 94, 50)` |

  Pick colors far apart in hue; pastels and creams all read as an odd off-white.

### Countable pictures — `chart16`

Young children understand a quantity they can **count** better than a numeral. `chart16` draws
counts using the display's `SHAPE_*` pictures (not every wand shape; see above).

```python
import chart16, draw16
draw16.clear(panel.src)
chart16.blocks(panel.src, [green, blue], [(0, 200, 60), (40, 120, 200)], empty=(80, 110, 65))
draw16.show(panel)
```

| Call | Use |
|---|---|
| `chart16.count_glyphs(src, n, shape, color, per_axis=3, gap=0, empty=None)` | One quantity as copies of a picture; 3×3 counts to nine, `per_axis=2` to four |
| `chart16.blocks(src, values, colors, cap=5, empty=None, labels=None)` | Blocks per team, up to five. With `labels=[(shape, color), ...]` pass `cap=4` |
| `chart16.grid(src, cells)` / `chart16.grid_row(src, entries)` | The 3×3 layout addressed cell by cell |
| `chart16.line_graph(src, values, color, vmax=None, baseline=None)` | Change over time. `baseline=` is a color: always name it |

`count_glyphs` and `blocks` return how many they could not fit. `empty=` is the color of the slots
not earned yet ("we need two more"): outlines in `count_glyphs`, solid blocks in `blocks`.

## Everyday words → code

| The teacher says | Use |
|---|---|
| "show a picture of a whale" | named icon `"whale"` (if in the list) |
| "show the score" | `draw16.number(...)` |
| "show how many points each team has" | `chart16.blocks(...)` |
| "show 5 stars" | `chart16.count_glyphs(src, 5, shapes.SHAPE_STAR, color)` |
| "make it brighter when someone wins" | `panel.set_intensity(0.30)` then `panel.redraw()`; later the same with 0.12 |

## Limits and why

- **Poll `enow` every loop**, or the game cannot be switched.
- **Tags every 12 loops** when the reader is only for leaving the game. Rounds are usually driven by
  ESP-NOW messages from the wands.
- **Several displays run the same file.** Teachers often switch on two. A display that decides
  anything (first goal wins, whose turn) follows "One decider among several" in the game patterns.
- **Loop delay about 40 ms.** The panel keeps its picture; redraw only on change.
- **`draw16` and `chart16` live on the display.** A display with older firmware raises
  `ImportError` for them; named icons always work.

## Checklist

- [ ] `[DEVICE: icon]` before the block
- [ ] `def play(nfc, panel, enow):`, or the wand's arguments when the display reads the game's own tags
- [ ] `enow.poll()` every loop; return on `"stop"` / `"start_game"`
- [ ] Every `nfc` use guarded with `if nfc is not None:`
- [ ] Every icon name is in the list sent with the request
- [ ] `set_intensity` never above 0.50
- [ ] `panel.clear()` in `finally`
- [ ] Live values use `draw16`; fixed pictures use named icons; counts for children use `chart16`
