# What else must change for the bar

**A list only. None of this is changed yet.** Paths are under `Bag3/Code/`.

## Wands (`Wand Module/`)

- **Add `lib/splat_bar.py`,** loaded only by games that use the bar. It finds a bar, asks, sends commands, repeats, turns `bar_state` into press and release, and frees the Splats at the end. It also does the wand side of bar games: `bar_in`, role, state.
- **Register the bar with ESP-NOW directly,** as `lib/narrator_link.py` does. **Not with `ESPNowManager.add_peer()`:** `main.py` sends "stop" to that list at every game switch, which would stop the bar for everyone.
- **Don't use `send_to()`:** it reports success even when nobody answered.
- **No change** to `main.py` or `espnow_manager.py`. Wands without the library get bar messages as `"raw"` and existing games ignore them.
- **Reflash** every wand that should use the bar.

## Broadcast Dial and Box

- **`code_sender.py` (two copies):** `ROLE_FILES` gets `"splat_bar": ("_bar", False)`.
- **`bdial_server.py`, `bbox_server.py`:** `STAGING_SUFFIXES` gets `_bar.py`.
- **`BDialFirmware/game_upload.py`:** `STAGED` gets `_bar`.
- **Fleet screens:** show kind `splat_bar`. Not checked yet: every place that filters or labels by kind, and the M5Paper Remote's label.
- **Sending a game** to wands and bar is one push: `<slug>.py` and `<slug>_bar.py`. A no-wand game has only the second. Not checked yet: whether both hubs can push and start a game that has no wand file.

## ChatBroadcast

- **`js/roles.js`:** a `bar` role: suffix `_bar`, hub type `splat_bar`, `play(bar)`.
- **`js/upload.js`:** check the new signature, a 20 KB limit, and refuse `time.sleep`, bare `except:`, `soundOff` and `allTasksOff`. Reserve every `bar_` message type.
- **`js/splat/splatGameCheck.js`:** allow the wand's `splat_bar` library. The old companion checks don't apply to the bar.
- **`js/chat.js`:** the Splat setting goes from 4 to 12, and wands need more than 4.
- **`js/distribute.js`, `js/hardware.js`, `index.html`, `app.js`:** the new device, its icon and tab, Splat counts.
- **Knowledge files:** a new `devices/bar.md` from `GAMES.md`, relay use in `devices/wand.md`, bar patterns in `game_patterns.md`, and `platform.md` (reserved types).
- **Splat names** (`tools/sync_splat_actions.py`): no change, the names are the same.
- **Simulator:** a bar with 12 Splats, both modes, and dropouts. This is the largest item.

## Shared documents

- **`docs_and_design/2026-12-joint/message-format.md`** is the only source for message fields: propose the `bar_` messages of `SPEC.md` there before any wand gets them.

## Finished bar modules

| Module | Change |
|---|---|
| `bar_config.py` | New: relay times and group rules. `MENU`: "match" becomes "move" and "free" |
| `bar_knob.py`, `test_knob.py` | "match" by card becomes "move" by turning. `card()` goes away |
| `bar_lights.py` | Small: the "matching" flag now shows a holder's Splats |
| `bar_link.py` | Small: packing of `CMD` is not written yet |
| `bar_nfc.py`, `bar_watchdog.py` | None |
| `SPLAT_BAR_BT` firmware | None |

## Old companion code the bar uses

From `SplatCompanions/`. Nothing is deleted.

- **Reused as it is, main board:** `lib/pn532.py`, `lib/nfc_reader.py`, `lib/espnow_manager.py`, `lib/espnow_code.py`, `game_store.py`, `device_cfg.py`, and the names in `lib/splat_api.py`. `lib/hubtype.py` needs a `splat_bar` entry.
- **Reused as it is, Bluetooth board:** `lib/ble_splat.py`, `lib/splat_link.py`, and the `Splat` class of `lib/splat_api.py`.
- **Needs work:** `lib/splat_hub.py` stops at 4 Splats and searches only while none is connected.
- **Not used:** `main.py`, `mini_splat.py`, `splat_piano.py`, `jumpin.py`, `stubs.py`, the capsule reader files, `leds.py`, and the battery files.
