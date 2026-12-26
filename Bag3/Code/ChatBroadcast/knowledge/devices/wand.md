# Device: Wand  (`[DEVICE: wand]`)

## What it is and who sees it

A handheld wand each child holds: a 5×5 grid of colored lights on the front, a piezo speaker, a
button, a vibration motor, an accelerometer (senses tilting, shaking and jumping), and an NFC reader
that reads tags tapped against it. Every wand has both the piezo speaker and the vibration motor.
People call either one "the buzzer": in code, `buz` is the piezo speaker (sound) and the vibration
motor is pin 21 (felt in the hand). Board: Seeed XIAO ESP32-C6, MicroPython v1.28. Several wands can
play at once; each runs its own copy of the game.

It has **no screen**. The piezo speaker plays tones, beeps and simple one-note-at-a-time tunes; it
cannot play recorded music or speech.

A wand game can work together with the **icon display** by sending it messages (see the game
patterns section). The display's own game file is described in its device section. A wand never drives
a **Splat**: each Splat plays from its own companion's file (see "Splats" below).

## The `play()` contract

The wand calls a game with exactly seven arguments, in this order:

```python
def play(nfc, leds, buz, accel, i2c, enow, batt=None):
```

Write all seven, even if the game uses only some. With fewer than six the game does not
start (three red X). An eighth would always be `None`. Never declare `SPLATS_LOCAL`, `SPLAT_HOST`,
`SPLATS_MIN` or `PLAYERS_MIN`: the wand refuses the game. (The icon display has a different signature; never use it.)

| Argument | What it is | Notes |
|---|---|---|
| `nfc` | PN532 tag reader, already started | Wrap it: `reader = NfcReader(nfc, COMMANDS)` |
| `leds` | the 5×5 light grid (`Leds`) | Already built |
| `buz` | the piezo speaker (`Buzzer`): tones and beeps | Already built. Not the vibration motor |
| `accel` | accelerometer (`LIS2DW12`, ±4 g, 100 Hz) | Never `None`, but a read can fail with `OSError`: use `try`, as in the template |
| `i2c` | the shared I2C bus | Rarely needed; never change its speed |
| `enow` | ESP-NOW manager, already started | Never `None`; poll every loop |
| `batt` | battery gauge (`MAX17048`) | A read can fail with `OSError`: use `try` |

Never create another `ESPNowManager`, `Leds`, `Buzzer`, `PN532` or I2C bus inside a game. Never use
`Pin.irq`, `machine.Timer` or `enow.set_status_provider`, and never keep an argument of `play()` in a
module-level variable: they outlive the game and break the next one.

## Canonical template

Start every new wand game from this shape. Replace `"your_game"` with the game's slug: the
`[GAME_NAME:]` in snake_case (see platform rules). Choose the game's start signature (platform rules):
set `GAME_ICON` to an unused shape and color, and replace the entry sound with one that differs
from the built-in games.

```python
"""
<Game title> — <one line on what the children do>
"""
import time
import math
from machine import Pin

from nfc_reader import NfcReader
from game_tags import exit_tags_excluding
from leds import OFF, RED, GREEN, BLUE, YELLOW, SHAPE_HEART, SHAPE_STAR, MINT

GAME_ICON = (SHAPE_STAR, MINT)   # start signature: unique shape + color for this game

_EXIT_TAGS = exit_tags_excluding("your_game")
# With tags of its own, the game adds them here: _EXIT_TAGS | {"red", "blue"}
COMMANDS = _EXIT_TAGS
NFC_EVERY = 10                   # read tags every N loops (~0.5 s)
LOOP_MS = 50


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    """Called by the wand when this game is chosen."""
    reader = NfcReader(nfc, COMMANDS)
    btn = Pin(0, Pin.IN, Pin.PULL_UP)
    btn_was_down = (btn.value() == 0)
    frame = 0

    leds.show_shape(GAME_ICON[0], GAME_ICON[1])          # start signature, ~1 s
    for freq, ms in ((523, 80), (659, 80), (784, 120)):   # entry sound
        buz.beep(freq, ms)
    time.sleep_ms(700)
    leds.off()
    try:
        while True:
            # 1. Stop when the teacher switches games
            msg_type, data, _mac = enow.poll()
            if msg_type in ("stop", "start_game"):
                return

            # 2. Tags, every NFC_EVERY loops
            if frame % NFC_EVERY == 0:
                try:
                    cmd, uid = reader.read_command(timeout=100)
                except OSError:           # reader hiccup: try again next time
                    cmd = uid = None
                if cmd in _EXIT_TAGS:
                    return
                # elif cmd == "red": ...

            # 3. Button press (edge only)
            down = (btn.value() == 0)
            if down and not btn_was_down:
                pass                      # button was just pressed
            btn_was_down = down

            # 4. Motion
            try:
                x, y, z = accel.read()
                strength = math.sqrt(x * x + y * y + z * z)
            except OSError:               # sensor not answering: no motion
                strength = 1.0
            # strength > 1.4 -> shaken; strength < 0.3 -> jumping

            # 5. Game logic and lights here

            time.sleep_ms(LOOP_MS)
            frame += 1
    finally:
        leds.off()
```

## API

### Lights — `leds`

Import color and shape names from `leds`; they are tuned for the hardware. The wand sets
its brightness once, at power-on: dimmer in a dark room, brighter in a bright one. Everything is
scaled by it, so indoors a channel below about 20 disappears: never compute faint colors. Do not
write raw `(r, g, b)` tuples for the named colors. A color that arrives in a
message from another device may be used as it arrives: `leds.fill(tuple(data["rgb"]))`.

- **Colors:** `OFF RED ROSE ORANGE AMBER YELLOW LIME GREEN TEAL CYAN BLUE INDIGO PURPLE MAGENTA
  WHITE PINK PEACH MINT SKY`, and dim versions `RED_DIM GREEN_DIM BLUE_DIM YELLOW_DIM WHITE_DIM
  ORANGE_DIM AMBER_DIM PINK_DIM PURPLE_DIM`.
- **Shapes** (tuples of light positions for `show_shape`):
  - Numbers and letters: `SHAPE_0`–`SHAPE_9`, `SHAPE_A`–`SHAPE_Z`
  - Symbols: `SHAPE_HEART SHAPE_STAR SHAPE_DIAMOND SHAPE_CHECK SHAPE_X SHAPE_LIGHTNING SHAPE_MUSIC
    SHAPE_QUESTION SHAPE_EXCLAIM SHAPE_PLUS SHAPE_HOUSE SHAPE_TREE SHAPE_FLAME SHAPE_MOON
    SHAPE_RAINDROP SHAPE_FISH SHAPE_BIRD SHAPE_PACMAN SHAPE_INVADER SHAPE_GHOST SHAPE_CHECKERS
    SHAPE_SPIRAL SHAPE_HOURGLASS SHAPE_BULLSEYE SHAPE_PLAY SHAPE_PAUSE SHAPE_POINTER SHAPE_POWER
    SHAPE_RECTANGLE SHAPE_FASTFORWARD SHAPE_REWIND SHAPE_HAND SHAPE_SNOWFLAKE`
  - Color-table shapes (differ in outline, not only color): `SHAPE_CIRCLE` (filled), `SHAPE_TRIANGLE`,
    `SHAPE_BORDER` (a hollow square), `SHAPE_STAR`
  - Faces: `SHAPE_HAPPY_FACE SHAPE_SAD_FACE SHAPE_ANGRY_FACE SHAPE_NEUTRAL_FACE SHAPE_SL_FACE
    SHAPE_SLEEPY_FACE`
  - Arrows: `SHAPE_ARROW_UP SHAPE_ARROW_DN SHAPE_ARROW_L SHAPE_ARROW_R SHAPE_DIAG_L SHAPE_DIAG_R`
  - Grid parts: `SHAPE_TOP_ROW SHAPE_ROW2 SHAPE_ROW3 SHAPE_ROW4 SHAPE_BOT_ROW SHAPE_LEFT_COL
    SHAPE_COL2 SHAPE_COL3 SHAPE_COL4 SHAPE_RIGHT_COL SHAPE_INNER_3x3 SHAPE_CORNERS
    SHAPE_CENTER SHAPE_SLASH_L SHAPE_SLASH_R`
- **Grid layout:** light index = `row * 5 + col`, 0 at top-left, 24 at bottom-right.

| Call | What it does |
|---|---|
| `leds.off()` | All lights off |
| `leds.fill(RED)` | All lights one color |
| `leds.show_shape(SHAPE_HEART, RED, bg=OFF)` | A shape in a color |
| `leds.show_pattern({RED: (0, 4), GREEN: (12,)})` | Several groups of lights in different colors |
| `leds.flash_color(RED, times=2, on_ms=120, off_ms=80)` | Flash all lights (pauses the game while flashing) |
| `leds.breathe(130, 0, 0, frame)` | Slow glow; call every loop with the frame count |
| `leds.breathe_shape(SHAPE_HEART, RED, frame)` | Glowing shape; call every loop |
| `leds.pulse_color(130, 0, 0, duration_ms=600)` | One pulse then off (pauses the game) |
| `leds.fade_shape(SHAPE_STAR, YELLOW, 800)` | Fade a shape out (pauses the game) |
| `leds.np[i] = GREEN` then `leds.np.write()` | Set single lights |

Animations — call every loop with the frame count; bigger `frames_per_step` is slower:
`leds.animate_spin(frame, BLUE)`, `animate_dancer`, `animate_rows`, `animate_columns`,
`animate_grow`, `animate_shrink`, `animate_arrow_spin`, `animate_firework`.

### Sound — `buz`

Every `buz` call pauses the game while it plays: about 0.3–0.5 s, `celebrate()` 0.6 s, `melody()` 0.9 s.

| Call | Sound |
|---|---|
| `buz.beep(freq, ms)` | One tone. C4=262, E4=330, G4=392, A4=440, C5=523, E5=659, G5=784, C6=1047 |
| `buz.melody()` | Short rising tune |
| `buz.confirm()` / `buz.success()` / `buz.celebrate()` | Right answer / success / big win |
| `buz.start()` / `buz.stop()` | Entering / leaving a mode |
| `buz.reject()` / `buz.warn()` / `buz.error()` | Wrong / warning / error |
| `buz.tick()` / `buz.info()` / `buz.question()` | Small feedback sounds |

### Shared signals — `import signals`

The built-in games give the same light and sound for the same event, so children learn them once.
Use these for those events instead of inventing new ones. Each pauses the game for
about 0.6 s; `win` for about 1.4 s.

| Call | Light + sound | Use for |
|---|---|---|
| `signals.turn(leds, buz)` | white pulse + `buz.info()` | your turn / watch |
| `signals.right(leds, buz)` | green tick + `buz.confirm()` | a right answer |
| `signals.wrong(leds, buz)` | dim amber, one soft low beep | a mistake (gentle) |
| `signals.level_up(leds, buz)` | brief sparkle + `buz.success()` | next level |
| `signals.win(leds, buz)` | rainbow + `buz.celebrate()` | the end or a win |

### Tags — `NfcReader`

- `reader = NfcReader(nfc, COMMANDS)`; `COMMANDS` is every tag value the game reacts to, always
  including `_EXIT_TAGS`.
- `cmd, uid = reader.read_command(timeout=100)` returns the tag's value (or `None`) and the tag's
  unique id. Read only every `NFC_EVERY` loops.
- To react once per tap, remember the last `uid` and ignore repeats until `uid` is `None` again.

### Button

`Pin(0, Pin.IN, Pin.PULL_UP)`; pressed reads `0`. Read the starting state before the loop (as in
the template) so a button held at start does not count as a press.

### Motion — `accel`

`x, y, z = accel.read()` in g. At rest the total is about 1.0 (gravity). Measured on the wand:

| Wand position | Reading |
|---|---|
| Upright (tip up, handle down) — normal holding | `x ≈ -1` |
| Upside down (handle up) | `x ≈ +1` |
| Left side raised | `y ≈ +1` |
| Right side raised | `y ≈ -1` |
| Lights facing up (lying flat, face up) | `z ≈ -1` |
| Lights facing down | `z ≈ +1` |

- Shake: `strength > 1.4` (the built-in games use 1.15 for a gentle shake, 2.0 for a hard one). Jump / free fall: `strength < 0.3`. A lean: that axis passes ±0.5.
- "Tilt left" is ambiguous. Pick one meaning (for example "left side down", `y < -0.5`) and say it
  in How to play.

### Vibration motor

Every Bag3 wand has a vibration motor on GPIO 21, driven as a plain pin (on/off; there is no
driver class and no play() argument for it). It is felt, not heard, and it is **not** `buz`, the
piezo speaker on GPIO 19 — even when a teacher calls the motor "the buzzer".

```python
motor = Pin(21, Pin.OUT, value=0)
motor.value(1); time.sleep_ms(200); motor.value(0)
```
Use it to confirm a tap or success, or as a gentle "not now" for a mistake (like pressing out of
turn). Keep a vibration under about 4 seconds; long and short buzzes are easy to tell apart. The
wand does not switch the motor off when a game ends, so a game that uses it adds `motor.value(0)` to
its `finally:`.

### Battery

`volts, percent = batt.read_all()`, inside `try: … except OSError:`. `percent` can read a little over 100.

## Everyday words → code

| The teacher says | Use |
|---|---|
| "light up red", "turn red" | `leds.fill(RED)` |
| "turn off", "go dark" | `leds.off()` |
| "flash", "blink" | `leds.flash_color(RED, 3)` |
| "show a heart / star / smiley" | `leds.show_shape(SHAPE_HEART, RED)` / `SHAPE_STAR` / `SHAPE_HAPPY_FACE` |
| "show the number 3", "the letter A" | `leds.show_shape(SHAPE_3, GREEN)` / `SHAPE_A` |
| "rainbow", "all the colors" | cycle `[RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]` with `(frame // 6) % 6` |
| "glow", "breathe" | `leds.breathe(...)` or `leds.breathe_shape(...)` each loop |
| "spin", "dance", "firework" | `leds.animate_spin` / `animate_dancer` / `animate_firework` |
| "beep", "happy sound", "sad sound" | `buz.beep(1000, 200)` / `buz.confirm()` / `buz.reject()` |
| "press the button" | button edge, as in the template |
| "shake it" | `strength > 1.4` |
| "jump" | `strength < 0.3` |
| "hold it upright" / "turn it upside down" | `x < -0.5` / `x > 0.5` |
| "lay it flat, lights up" | `z < -0.8` |
| "tap a tag", "tap a card" | `reader.read_command(...)` every `NFC_EVERY` loops |
| "vibrate", "rumble", "buzz in your hand" | motor on pin 21 |
| "buzz", "the buzzer" | ask whether it is heard or felt: a sound is `buz`, a feeling is the motor |
| "show it on the display", "add a point on the big screen" | `enow.broadcast({"type": "<slug>", "from": "wand", "team": "green"})`; the display game draws it |

## Splats

A **Splat** is a pad children press, which lights up and plays sounds. Every Splat has its own
Splat Companion, which plays the game's `[DEVICE: splat]` file (that device's section). A Splat
game is a wand file plus a splat file that talk over ESP-NOW; the wand file never touches a Splat.
Never write Splat code, a `splats` parameter or Bluetooth (`ubluetooth`) code in a wand file.

After the code of a Splat game: `[GAME_SETTINGS: {"splats": 2, "wands": 1}]` (platform section).

## Limits and why

- **Read tags only every 10–15 loops.** A read takes 200–500 ms; reading every loop freezes the
  lights and motion.
- **Poll `enow` every loop.** Otherwise the teacher cannot switch games and the teacher hub stops
  seeing the wand.
- **`flash_color`, `pulse_color`, `fade_shape`, `signals` and every `buz` call pause the loop.** Keep
  them short, or the game feels stuck and misses tags and messages.
- **Time things with `time.ticks_ms()`, not by counting loops.** A tag read or a sound makes some loops
  much longer than `LOOP_MS`.
- **Only use the imports shown here.** Library files on the wand (`main.py`, `leds.py`, …) are not
  editable from the app.
- **Keep the file small** (platform size budget).

## Checklist

- [ ] `[DEVICE: wand]` before the block
- [ ] `def play(nfc, leds, buz, accel, i2c, enow, batt=None):` — all seven
- [ ] `_EXIT_TAGS = exit_tags_excluding("<slug>")`; game tags unioned into `COMMANDS`
- [ ] `enow.poll()` every loop; return on `"stop"` / `"start_game"`
- [ ] Tags read every `NFC_EVERY` loops; return on any `_EXIT_TAGS` tag
- [ ] `accel` and `batt` reads inside `try`; `leds.off()` (and the motor) in `finally`
- [ ] Colors and shapes imported from `leds`
- [ ] Every tag value listed in `[NFC_CARDS: ...]`; three or more also in `tag_groups` (platform section)
