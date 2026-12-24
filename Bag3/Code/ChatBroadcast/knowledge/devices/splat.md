# Device: Splat Companion  (`[DEVICE: splat]`)

## What it is and who sees it

A small board that sits beside one **Splat** (a pad children press, which lights up and plays
sounds) and plays the game for it. Every Splat has its own companion, so a game that uses Splats
sends one file to the companions, under `[DEVICE: splat]`, beside the wand file. It is a XIAO
ESP32-C6 with **3 small status lights** and its one Splat, reached over Bluetooth by the
companion itself. The 3 lights always show the companion's 3-colour ID code, and its Splat shows
the same code when it is not playing, so people can see which companion goes with which Splat.
A game never uses the companion's lights: **the Splat's lights are the only lights a game uses**.

It has **no card reader, no speaker, no motion sensor, no button and no light grid**. Children
play by pressing the Splat. Never write NFC cards, sounds or shapes for the companion; use the
Splat's own colors and sounds.

## The `play()` contract

Declare `SPLATS_LOCAL = 1` at the top level. The companion then calls, with all eight arguments:

```python
def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
```
<!-- Source: Bag3/Code/SplatCompanions/main.py _start_play() and _splat_decls(). -->

Write all eight in this order: the Splat arrives in the eighth place.

| Argument | What it is | Notes |
|---|---|---|
| `nfc`, `buz`, `accel`, `leds` | stand-ins that do nothing | The companion has no reader, speaker or sensor, and its lights show only its ID code: never use them |
| `i2c` | the shared I2C bus | Not needed by games |
| `enow` | ESP-NOW manager, already started | Never `None`; poll every loop |
| `batt` | battery gauge | **May be `None`** |
| `splats` | this companion's one Splat | Never `None` (see below) |

`splats` is never `None` and `splats.count` is 1, but the Splat may not be connected yet, and it can
drop out and come back. `pad.connected` says whether it is there; show its lights again when that
becomes `True`. Never create Bluetooth (`ubluetooth`), another `ESPNowManager` or `Leds`.
Never declare `SPLATS_LOCAL = 2`, `SPLAT_HOST`, `SPLATS_MIN` or `PLAYERS_MIN`: the companion
refuses those games.

## The `splats` object

It holds this companion's one Splat:

| Member | Meaning |
|---|---|
| `splats.unit(0)` | the Splat: `color(name)`, `color(name, part)`, `note(name)`, `note(name, hold=True)`, `note_off()`, `sound(name)`, `play([name, ...])`, `waiting(color)`; `connected` (not a call) |
| `splats.poll()` | call every loop: `("press", 0)`, `("release", 0)` or `None` |

Splat commands go out one at a time, 50 ms apart, from `splats.poll()`. So never sleep longer than
the loop's `LOOP_MS`: a longer sleep holds up every light and sound. A command that returns `True`
is waiting its turn. When the game ends, commands still waiting are dropped.

Never leave the Splat dark while a game runs. When it is waiting for a press, call
`pad.waiting(color)` (a color name such as `"turnblue"`): one light spins around the inner ring
until the next `color`, `sound`, `note` or `play`. Call it again when a press's effect
ends (for example after the color flash). It changes only the inner ring.

Sounds: `note(name)` plays a short note (about 0.4 s) and stops by itself. To play a note for as
long as the Splat is pressed, call `note(name, hold=True)` on the `"press"` and `note_off()` on the
`"release"`. There is no time limit, and no timer is needed: the companion also stops the note
when the button is up. `hold=True` works only while that Splat is pressed; at any other time, such
as on a wand's message, it plays a short note. Call `note` once per press, not every loop, and put
no sleep before or after it. `note_off()` stops only the
note: the lights stay, and so does `waiting()`. `color("turnoff")` turns the lights off.
`sound(name)` plays an animal sound. In a `play([...])` use one note or one sound, not both. To be
quiet, play nothing: there is no silence command. Never use `pad.link`.

Use only names from the SPLAT ACTION NAMES list. A Splat's lights split as **inner/outer** or
**left/right** for `color(name, part)`; use one split at a time. The companion turns the Splat off
after the game; do not.

Use the same color on the wand and the Splat it stands for:

| Color | Wand (`leds`) | Splat `color()` |
|---|---|---|
| red | `RED` | `"turnred"` |
| green | `GREEN` | `"turngreen"` |
| blue | `BLUE` | `"turnblue"` |
| yellow | `YELLOW` | `"turnyellow"` |
| purple | `PURPLE` | `"turnpurple"` |
| white | `WHITE` | `"turnwhite"` |

## Canonical template

```python
"""
<Game title> — Splat Companion file
"""
import time

SPLATS_LOCAL = 1
LOOP_MS = 20
FLASH_MS = 500


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    was_connected = False
    flash_end = None
    while True:
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        # Messages from this game's wand file:
        # if msg_type == "raw" and isinstance(data, dict) and data.get("type") == "your_game": ...

        ev = splats.poll()
        if pad.connected and not was_connected:   # at the start, and if the Splat comes back
            pad.waiting("turngreen")   # never dark: spin while waiting for a press
        was_connected = pad.connected
        if ev and ev[0] == "press":
            pad.color("turnblue")
            pad.sound("dog")
            flash_end = time.ticks_add(time.ticks_ms(), FLASH_MS)
            enow.broadcast({"type": "your_game", "from": "splat", "e": "press"})
        if flash_end is not None and time.ticks_diff(time.ticks_ms(), flash_end) >= 0:
            flash_end = None
            pad.waiting("turngreen")   # the press's effect is over: spin again

        time.sleep_ms(LOOP_MS)
```

## Working with the wand file

The wand and the companion run separate files of the same game and talk over ESP-NOW (platform
section; game patterns, "wands with other device types"). Use the game's slug as the message
type in both files. Every companion in range hears a broadcast, so a message meant for one
Splat names it, for example by a color the wand chose. Keep each file short: under about 10 KB.

## Checklist

- `SPLATS_LOCAL = 1` and the eight-argument `play()` above.
- `enow.poll()` every loop; return on `"stop"` / `"start_game"`.
- `splats.poll()` every loop; only SPLAT ACTION NAMES.
- The Splat is never dark during the game: `pad.waiting(color)` while it waits for a press.
- A note held with `hold=True` has a `note_off()` on the release.
- No NFC, sound, motion, shapes or Bluetooth code, and no `leds` calls: show everything on the Splat.
