# Icon display button: per-unit pin and game API (design note)

- **Date:** 2026-12-17
- **Status:** design, not built. Nothing here has been run on hardware.
- **Decision (user, 2026-12-17):** the icon display firmware (`Stations/IconDisplay/`) gets button support. Each unit's button pin is kept in a per-device configuration, because the first v2 prototypes have small wiring differences.
- **Related:** finding DS-05 in [the knowledge alignment review v2](2026-12-17-chatbroadcast-knowledge-alignment-v2.md); DS-04 (display `play()` signature); theme 2 of that report.
- **Code read at:** `ed8c249`.

## Problem

- **Most displays will be v2,** which has one push button to GND with the internal pull-up, so it reads 1 at rest and 0 when pressed (`Stations/IconDisplayV2/lib/pins_v2.py`, `test_button.py`, 30 ms debounce).
- **Nothing reads it.** `lib/hubtype.py:98-118` keeps `has_button: False` ("nothing reads it yet"). No game API exposes a button, and `icon_display.md:9` says the display has "no button".
- **The pin is not the same on every unit:**

  | Build | Reader | Reader SDA / SCL | Button | Source |
  |---|---|---|---|---|
  | v1 (one unit) | WS1850S, 0x28 | GPIO22 / GPIO23 (D4/D5) | none | `hubtype.py:99`, `IconDisplay/README.md:142` |
  | v2 as assembled | PN532, 0x24 | GPIO16 / GPIO23 (D6/D5) | GPIO22 (D4) | `pins_v2.py`; `wiring_prototype2.md` banner (user, 2026-12-03) |
  | v2 first draft | PN532 | GPIO22 / GPIO23 | GPIO1 (D1) | `wiring_prototype2.md` tables (superseded) |
  | One flashed unit | PN532 | GPIO22 / GPIO23 | unknown | `DEVICE_VERSIONS.md`, icon display flashed 2026-12-16: "pn532 … sda=22 scl=23" |

  On every row but the second, GPIO22 is the reader's data line. A fixed default of 22 would break card reading on those units. A game that opens `Pin(22)` itself, as wand games open `Pin(0)` (WD:193-196), would do the same.
- **The LED data pin has the same problem.** `hubtype.py:94-96` says the driver board's data output "differs per unit" (GPIO0 or GPIO23).

## Design

### 1. Per-unit hardware file: `/hw.json`

```json
{"button_pin": 22}
```

- **Written once per unit when the display is flashed,** next to `hubtype.txt`. It is not changed over the radio.
- **Kept separate from `/device.json`.** That file (`lib/device_cfg.py`) holds classroom and ID settings (`cls`, `nk`, `sh`, `co`), which a claim card and `set_config` rewrite. A corrupt `/device.json` reads as `{}`. A hardware fact should not share a file with settings the app changes, or be lost with them.
- **Missing file or key means no button.** That is the safe default for v1, for the PN532-on-22 unit, and for any unit nobody has recorded.
- **Room to grow:** `led_pin` and `i2c_pins` could move here later, overriding `HUB_CONFIG` the same way (open question 2).

### 2. Boot: read and check the pin after the reader is found

- **When:** in `main.py` after stage 4 (NFC detect, `main.py:634-676`). The radio prewarm (`main.py:19-35`) has run long before this, so reading a small JSON file here does not break the AGENTS.md memory rule. Don't read it from `boot.py` or before the prewarm.
- **Why after the reader:** detection opens each I2C pin pair in turn (`main.py:645-667`). If the first pair finds no reader, GPIO22 is opened as I2C SDA. The button `Pin` has to be created after that, so that it ends up an input with the pull-up.
- **Check:** if `button_pin` equals the SDA or SCL of the pair that answered, or the LED pin, refuse it. Print `[WARN] button_pin N is in use by the card reader; button off` and leave the button off.
- **Result:** set `HUB_CONFIG["has_button"]` from the outcome, and add it to `status_report`, so the app's Choose devices list can show which displays have a working button.

### 3. Game API: a library module, not a new `play()` argument

A new module, `lib/button.py`, gives games one object:

```python
from button import button        # always importable; never None

down = button.value() == 0       # same reading as the wand's Pin(0): 1 at rest, 0 pressed
if button.pressed():             # True once per press (debounced edge), then False
    ...
button.present                   # False when this unit has no usable button
```

- **On a unit with no button,** `value()` returns 1 and `pressed()` returns False, so a game written for v2 still runs on v1 and simply never sees a press.
- **`value()` reads like a `Pin`,** so the wand's edge pattern (WD:96-100) carries over unchanged.
- **`pressed()` debounces at 30 ms,** as `test_button.py` does. The firmware resets its edge state before each game starts, so a press held at the start doesn't count.
- **Why a module and not an argument:**
  - Both `play()` shapes can use it. The 3-argument shape is the only one the app accepts today (DS-04).
  - The 8-argument order, shared with the wand, has no spare slot. Reusing `buz`, `accel` or `batt` would mislead.
  - It needs no change to `_start_play` (`main.py:276-297`) or to the Simulator's call.
- **Cost:** `button` becomes a module name, so it must be added to the slug reserved list (`js/gameName.js:16-23`). Otherwise a game named "Button" would shadow it (see AP-03).

### 4. Station mode and idle

- **No idle behaviour at first.** Pressing the button while idle or in station mode does nothing. A later option is to make it act like the wand's idle button (for example, wake the panel or run Find Me). That is a separate decision.

## Changes this implies

| Area | Change | Files |
|---|---|---|
| Display firmware | Read `/hw.json`, check the pin, build the button after stage 4; reset edge state per game; report `has_button` | `Stations/IconDisplay/main.py`, new `lib/button.py`, `lib/hubtype.py` comment |
| Deploy | Write `/hw.json` per unit; leave the file alone when it is already there | `Bag3/Code/tools/deploy.py` (`--type icon`); flashing guide `tests_and_notes/2026-12-16-flashing-procedure.md` |
| Records | Add a "button pin" column to the icon display section | `DEVICE_VERSIONS.md` |
| Knowledge | Replace "no button" with the `button` module, the never-`Pin(22)` rule and the no-button behaviour; add `button` to the display's allowed imports | `ChatBroadcast/knowledge/devices/icon_display.md`, `platform.md:59-62` |
| App | Reserve the slug `button`; let the send checks accept `from button import button` in display files | `js/gameName.js`, `js/upload.js` |
| Simulator | Add a button to the display panel; a vendored `button.py` whose `pressed()` follows the panel's button | `Simulator/js/panels/display.js`, `Simulator/py/` display host, `vendor/display/lib/` |
| Bench test | Point `IconDisplayV2/test_button.py` at the pin in `/hw.json` | `Stations/IconDisplayV2/test_button.py` |

Each line of library code here is a new per-tree copy. The Simulator's vendored `button.py` must match the display's (AGENTS.md "Shared libraries are duplicated by hand").

## Testing (when built)

Hardware testing follows `Bag3/Code/HARDWARE_PROTOCOL.md`. Displays are chosen by physical port and identified by their panel, never by MAC.

1. **Check** each v2 prototype's button pin with `test_button.py` and record it in `DEVICE_VERSIONS.md`.
2. **Confirm** that a unit with no `/hw.json` boots with the button off and still reads cards.
3. **Confirm** that a `/hw.json` naming the reader's SDA pin is refused with the warning, and that cards still read.
4. **Run** a display game that counts presses on a v2 unit, then the same file on a unit without a button.

## Open questions

1. **Pins:** which button pin does each v2 prototype use? The only values seen so far are GPIO22 (assembled v2) and GPIO1 (draft). The PN532-on-22 unit's button, if it has one, is unknown.
2. **Scope of `/hw.json`:** only the button, or the LED pin and reader pins as well?
3. **Setting it:** at flash time only, or also through `set_config` from the app? This note assumes flash time only.
4. **Idle use:** should the button do anything when no game is running?
