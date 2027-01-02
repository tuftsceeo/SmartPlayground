# What else must change for the bar

**Session: Splat Bar. A list only; none of this is changed yet.** Paths are under `Bag3/Code/`. **Not ready to build on** (updated 2027-01-02): the bar's own program is complete and simulated, not tried on hardware. Relay messages are coded at both ends, bar game messages only on the bar. Both wait for the two-board run (`bench/TWO_BOARDS.md`).

## Wands (`Wand Module/`)

- **Undecided, for the user:** every wand near a bar, not only those that use it, may need to skip bar messages inside `poll()`. Otherwise the Dial's Start can come late or get lost (`SPEC.md` section 3, `REVIEW.md` D1).
- **Copy `SplatControlBar/wand/splat_bar.py` into `lib/`** after a hardware test. Loaded only by games that use the bar, after the radio is up. It finds a bar, asks, sends commands, repeats, turns `bar_state` into press and release, and frees the Splats at the end. How a game uses it is at the top of the file. Still missing: the wand side of bar games (`bar_in`, `bar_say` repeated until `bar_ok`, role, state, `bar_tell`; `SPEC.md` section 2).
- **A Splat can be exchanged during a game:** after 10 s without it, or with the knob. The game hears `lost`, then `back`, for the same number, and its color is there already.
- **A game must call `close()` when it ends,** also when it is stopped. Without it the Splats stay reserved for 60 s.
- **The library registers the bar with ESP-NOW directly,** as `lib/narrator_link.py` does. **Not with `ESPNowManager.add_peer()`:** `main.py` sends "stop" to that list at every game switch, which would stop the bar for everyone.
- **No change** to `main.py` or `espnow_manager.py`. Wands without the library get bar messages as `"raw"` and existing games ignore them.
- **Reflash** every wand that should use the bar.
- **Splat tags are retired:** the bar assigns Splats itself. The places that still handle `splat-<address>` tags are listed in Knowledge Sync's `knowledge-sync-splat-tags.md`; the bar needs none of them.

## Icon display (`Stations/IconDisplay/`)

- **May ask the bar for Splats, like a wand.** It needs its own copy of `splat_bar.py`, and `main.py` must stay clear of the same "stop" list as the wand's. Its code is not checked for this yet.

## Broadcast Dial, Box and CrowPanel

- **Until these are changed a bar can't fetch a game:** copy it to `/games/<slug>.py` by USB.
- **`code_sender.py` (two copies):** `ROLE_FILES` gets `"splat_bar": ("_bar", False)`.
- **`bdial_server.py`, `bbox_server.py`:** `STAGING_SUFFIXES` gets `_bar.py`.
- **`BDialFirmware/game_upload.py`:** `STAGED` gets `_bar`.
- **Fleet screens:** show kind `splat_bar`. Not checked yet: every place that filters or labels by kind, and the M5Paper Remote's label.
- **Sending a game** to wands and bar is one push: `<slug>.py` and `<slug>_bar.py`. A no-wand game has only the second.
- **No-wand bar games need two things on the hub.** Without both, sending one returns `unknown_slug` (`REVIEW.md` D6, reproduced on code without `ed8c249c`). First, `ed8c249c` (Teacher App's note), which lists a game that has no wand file. Second, `_bar` in the lists above **and** in the `('', '_icon', '_splat')` tuples that commit adds: `bdial_server.py:353,541` and `bbox_server.py:470,601`. Read in the code, not run. Each device type must be sent only its own file: not checked.
- **CrowPanel:** a hub too, so the same three lists. Its code is not checked yet.

## ChatBroadcast

Teacher App plans that its device list accepts unknown device types, and nothing else from here. Knowledge Sync owns `js/roles.js`, `js/upload.js`, `js/prompt/` and `knowledge/`.

- **`js/roles.js`:** a `bar` role: suffix `_bar`, hub type `splat_bar`, `play(bar)`.
- **`BAR_SPLATS = n`** in every bar game: the exact number of Splats it gets. Without it the game doesn't start. Check that it is a plain number from 1 to 12 on a line of its own. The game's Splat numbers are 0 to n-1 (`bar.splats()`).
- **`js/upload.js`:** check the new signature, a 20 KB limit, and refuse `time.sleep`, bare `except:`, `soundOff` and `allTasksOff`. Reserve every `bar_` message type.
- **`js/splat/splatGameCheck.js`:** allow the `splat_bar` library in wand and icon display games. The old companion checks don't apply to the bar.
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
| `boards/main/main.py`, `bar_main.py`, `bar_far.py`, `bar_game.py` (new) | Done, simulated: the main board's program |
| `boards/bluetooth/main.py`, `bar_bluetooth.py` (new) | Done, simulated: the Bluetooth board's program |
| `bar_splats.py` | Done: 12 spots, saved addresses, unpair and reset. A new Splat can take the spot of one that is gone |
| `bar_relay.py` | Done, simulated: exact numbers, gaps filled after 10 s, Switch and Release, class label |
| `bar_config.py`, `bar_knob.py`, `bar_lights.py` | Done: the menu is Switch, Release, Reset, Unpair, Cancel |
| `bar_link.py` | Done: packing of `CMD` |
| `bar_nfc.py`, `bar_watchdog.py` | None. Bug Review's findings B1-B8 are fixed |
| `SPLAT_BAR_BT` firmware | None. It held 12 devices for an hour on 2027-01-01 |

## Old companion code the bar uses

From `SplatCompanions/`. Nothing is deleted.

- **Reused as it is, main board:** `lib/pn532.py`, `lib/nfc_reader.py`, `lib/espnow_manager.py`, `lib/espnow_code.py`, `game_store.py`, `device_cfg.py`, and the names in `lib/splat_api.py`.
- **Reused as it is, Bluetooth board:** `lib/ble_splat.py`, `lib/splat_link.py`, and the `Splat` class of `lib/splat_api.py`.
- **Replaced for the bar only:** `lib/splat_hub.py`, by `bar_splats.py`. See below.
- **Not used:** `main.py`, `mini_splat.py`, `splat_piano.py`, `jumpin.py`, `stubs.py`, the capsule reader files, `leds.py`, and the battery files.

## Where the bar differs from the shared Splat driver

The shared files are unchanged. `bar_splats.py` does these things its own way:

| Shared `splat_hub.py` and `splat_link.py` | The bar |
|---|---|
| Searches only while no Splat is connected | Searches during play |
| Tries a lost Splat blindly, up to 20 s at a time, while others wait | Connects only to one it has just heard, 2 s at most |
| Finds a failed connect by the Splat's address. The stack reports an empty address, so the link waits for its own timer (10.5 s) | Remembers whose connect was running |
| A connect that completes just after it was given up is not closed | Closes it |
| An error in the Bluetooth callback stops it for good, for example on a malformed advert (`REVIEW.md` S2) | Catches and counts it |
| A note's stop can go into a dead connection (S3) | Stops the last note again after a reconnect |
| A refused subscribe leaves a Splat that lights up but reports no press (S9) | Drops that connection and connects again |
| Ignores presses after 6 days without one (S10) | Refreshes the old time |

- **Left as in the driver:** a quick press right after a lost release message can be missed (S4: 1.5% of quick taps in Bug Review's simulation), and taps that arrive together after a radio pause can merge (S5).
- **How:** it sets three timing constants of `splat_link` when it starts, on the Bluetooth board only.
- **Also theirs:** when the radio refuses a disconnect, `_teardown` in `splat_link.py` still forgets the connection. That Splat stays connected and cannot be found. The bar tries again in its own file.
- **Also theirs:** a card lifted during a read can give a shortened game name, such as `getcode:jum` (`lib/nfc_reader.py:346,430`, `REVIEW.md` O1).
- **For whoever owns the companions:** rows 3 and 4 come from reading the code and MicroPython's source. Not seen on hardware.
