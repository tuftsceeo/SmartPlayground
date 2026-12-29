# Traffic light station (hardware r22)

First draft firmware. **Simulated tests only: it has never run on a real board.**
Status, open questions and the changes other devices need: [status.md](../../docs_and_design/2026-12-traffic-light/status.md).

![Light states](pictures/light_states.png)

## With no game running

- **Buttons:** each button turns on its own light, the last press wins, and both sides match. It starts on red.
- **Cards:** a game card, `getcode:<game>`, `claim@<controller ID>` and `stop`.
- **Left alone for 10 minutes:** it dims. Any button or card wakes it.
- **Controller:** starts, stops, loads, finds and names the station.
- **Other devices:** `light` sets the lights for a minute; each button press goes out as `light_btn` (`lib/light_msg.py`).

## What the colors mean

The same as on the icon display.

| Color | Meaning |
|---|---|
| Pale purple, one pulse | A card was read |
| Blue, filling upward | Getting a game |
| Green, all six | It worked |
| Red, all six, two pulses | It didn't work |
| Amber, all six, two pulses | The controller is busy, or has no such game |
| Amber, one place, at power on | Bottom: no radio. Middle: no card reader |

## Files

| File | What it holds |
|---|---|
| `lib/tl_config.py` | Every number and default. Lines marked BENCH are guesses |
| `lib/lights.py` | The only file that writes to the lights. Holds the current and flash limits |
| `lib/buttons.py` | Buttons, by pin interrupts |
| `lib/traffic.py` | Traffic light mode and the feedback signals |
| `lib/cards.py` | Card check for games |
| `main.py` | Start up, cards, radio, loading and running games |
| `games/` | `redgreen.py` and `freezelights.py`. How to write one is at the top of `main.py` |
| `bench/bench.py` | The bring-up tests |
| `tests/` | Simulated tests: `python3 tests/test_station.py`, and so on |
| `tools/render_states.py` | Redraws `pictures/` |

## Put it on a board

Read `HARDWARE_PROTOCOL.md` first, and turn the **battery switch off before plugging in USB**.
`tools/deploy.py` does not know this station yet, so copy by hand from this folder:

```bash
python3 -m mpremote connect <port> resume fs cp -r lib :/ + fs mkdir :/games + fs cp games/redgreen.py games/freezelights.py :/games/ + fs cp hubtype.txt bench/bench.py boot.py main.py :/
python3 -m mpremote connect <port> reset
```

Leave out `fs mkdir` when `/games` already exists.

## Bench tests

Press Ctrl-C at the serial prompt, then:

```python
import bench
bench.run(1)      # 1 to 14, in order
bench.report()
```
