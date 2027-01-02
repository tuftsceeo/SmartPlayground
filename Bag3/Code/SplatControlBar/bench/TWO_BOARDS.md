# The bar's whole program on two bare boards

**NOT VERIFIED ON HARDWARE.** The script has run only against made-up boards (`tests/test_two_boards.py`).

**Question:** do both boards run together, with 12 Splats, a game and ESP-NOW messages, and does each come back by itself after it hangs? No rings, knob or card reader needed.

## You need

- **Main board:** XIAO C6, stock MicroPython v1.28.0 (`SEEED_XIAO_ESP32C6`).
- **Bluetooth board:** XIAO C6 with our firmware ([BUILD_FIRMWARE.md](../BUILD_FIRMWARE.md)). With stock firmware, add `--stock`: 4 Splats at most.
- **No `main.py` of its own** on either: the script refuses such a board and changes nothing.
- **Splats,** up to 12. With fewer, say how many: `--splats 3`.
- **Two USB data cables,** and `python3 -m pip install mpremote`. Quit Thonny.

**Wires**, with both boards unplugged:

| Main board | Bluetooth board |
|---|---|
| D6 | D7 |
| D7 | D6 |
| GND | GND |
| D1 | **EN** pad on the back. Not on the r12 sheet. Without it, add `--no-wire`. Don't touch the GND pad beside it |

## Run

1. **Plug in the main board only,** and find its port: `python3 -m mpremote connect list`.
2. **Plug in the Bluetooth board.** The new port is its own.
3. **Start,** from `SplatControlBar/bench/`:

   ```bash
   python3 two_boards.py --main PORT1 --bt PORT2
   ```

4. **Switch the Splats on** when it asks, and tap any that sleep.
5. **During the game** (10 minutes, `--minutes 60` for an hour) press Splats now and then. They are blue, and green while pressed. Don't switch one off or carry it away: that counts as a drop.
6. **During the restarts** touch nothing. The script hangs each board on purpose, then tests the reset wire.

Ctrl-C ends it early and still saves the results.

**The reset wire stays quiet while the script works.** It stops the main board first and takes its `main.py` away, then copies to the Bluetooth board, then to the main board. So a second run is safe too.

## What a pass looks like

The limits are at the top of `two_boards.py`. They are my choice, not measured needs.

| Part | Pass |
|---|---|
| Start, Joining | Both boards hear each other; every Splat is there within 5 minutes |
| No drops, No restarts | None during the game. Each one is listed with its time |
| Presses | The main board got as many as the Bluetooth board counted |
| Loop | No pass over 150 ms, on either board |
| Memory | At least 20 KB of ESP-IDF memory free at all times |
| ESP-NOW | The radio took every message, 4 a second (`--rate`) |
| Watchdog, both boards | Restarted within 30 s, all Splats back within 60 s |
| Reset wire | Same |

**If "Watchdog, Bluetooth board" fails because Splats stay away:** a Splat may keep the old connection for a while (`SPEC.md` section 4). Tell me how long it took.

## Afterwards

- **Before you flash or copy to the Bluetooth board by hand,** keep the main board quiet: unplug it, take the D1 wire off, or use `--remove`. Otherwise it resets the other board every 30 s.
- **The program stays on both boards.** Take it off with the same line plus `--remove`.
- **Send me** the new folder in `bench/runs/`: `summary.md`, `results.json`, `raw.txt`.
- **Whoever runs it for you** records both boards and the commit in `DEVICE_VERSIONS.md`.
