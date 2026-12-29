# Traffic light station: status

2026-12-29. Branch `claude/traffic-light`, started from `december-staging` at `415e776e`.
Code: `Bag3/Code/Experiments/TrafficLight/`.

**Nothing here has run on real hardware.** Every result below is from simulated lights, buttons, card reader and radio.

## Built, one commit each

| # | What | Simulated test |
|---|---|---|
| 1 | Light driver and config table | `tests/test_lights.py` |
| 2 | Buttons | `tests/test_buttons.py` |
| 3 | Traffic light mode, feedback, pictures | `tests/test_traffic.py` |
| 4 | Cards, radio, loading and running games | `tests/test_station.py` |
| 5 | `light`, `light_btn`, two sample games | `tests/test_messages.py`, `tests/test_games.py` |
| 6 | Bench tests 1 to 14 | `tests/test_bench.py` |

A later change matched the color meanings to the icon display.

All pass. The eight cases asked for are covered: full white, a press during a card read, several buttons at once, a held button, a lost message, no reader, no radio, a stop during a game.

**Existing repo tests:** no new failures. The same 11 files failed before this work began, and one timed out at 60 s both times:

- `tools/tests/test_game_slots.py`
- `tools/devtests/`: `test_deploy_changed.py`, `test_dial_code_link.py`, `test_joint_display.py`, `test_joint_wand.py`, `test_room.py`, `test_wand_copies.py`, `test_wand_espnow_code.py`
- `Stations/SplatCompanion/Companion/test_splat_companion.py`
- `TeacherTools/NFC Station/tools/test_station.py`
- `Experiments/EspnowModem/tests/test_espnow_serve.py`
- Timed out: `tools/devtests/test_status_timing.py`

`tools/check_game_tags.py` also reported drift before and after.

## Only the bench can settle

- Color order: RGB or GRB.
- The order of side B's lights.
- USB and battery connected together.
- Heat in the closed case. Nobody has measured it.
- Card range through 4 to 5 mm of plastic.
- Colors in sunlight. White will probably look pinkish with the starting values, and pale purple may look close to it.
- Current: the limit rests on 0.2 A per color at 255, which is not measured.
- WS2811 speed: if nothing lights, try the slower 400 kHz (`LED_TIMING`).
- Whether a real board starts the radio and holds the games in memory.
- Whether two switches on one bar ever count as two presses.

## Shortest first test on real parts

1. Turn the battery switch off, then plug in USB.
2. Copy the files (see the folder's README) and restart. Expect a dim fill from the bottom, then red.
3. Press each bar. Its own light should come on.
4. Press Ctrl-C, then `import bench`, `bench.run(1)` and `bench.run(2)`. They settle the color and light order.

Then run tests 3 to 10 in order. Close the case only after test 10.

## Limits to know about

- **Controllers refuse it today.** The Broadcast Box and Dial do not know the type `traffic_light`, so loading works only in simulation until the changes below are made.
- **Brightness** starts at 24 of 255. The station cannot tell USB from battery, so raise `POWER` only after tests 8 and 9, and never with USB in.
- **More than 3 light changes a second wait.** That is the flash limit, and quick button mashing can reach it.
- **After loading a game the station restarts.** The lights go dark briefly.
- **A stop during a load is not heard** until the load ends. That is how the shared loading code works.
- **Feedback signals finish first.** A message can wait up to about 2 s behind one.
- **In a game, presses are never lost, but may be answered up to half a second late** during a card read.

## Changes other sessions would need to make

Letter `T`, type `traffic_light`, game files ending `_traffic`. All paths start at `Bag3/Code/`.

| File | Change |
|---|---|
| `TeacherTools/BroadcastBox/BBoxFirmware/code_sender.py`, `TeacherTools/BroadcastDial/BDialFirmware/code_sender.py` | `ROLE_FILES`: add `"traffic_light": ("_traffic", False)`. Also the copy in `Experiments/EspnowModem/host/` |
| `TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py`, `TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py` | `STAGING_SUFFIXES`, and the loops over `('', '_icon', '_splat')` |
| `TeacherTools/BroadcastDial/BDialFirmware/game_upload.py` | `STAGED` |
| `ChatBroadcast/js/roles.js` | A traffic light role |
| `ChatBroadcast/js/distribute.js` | `KINDS`: letter `T` |
| `ChatBroadcast/js/upload.js` | `RESERVED_TYPES`: `light`, `light_btn` |
| `ChatBroadcast/js/gameName.js`, `TeacherApp/js/gameName.js` | Reserve `redgreen`, `freezelights` |
| `TeacherApp/js/device/boxFirmwareInstaller.js` | File endings a controller keeps |
| `ChatBroadcast/knowledge/` | New `devices/traffic_light.md`; `platform.md`, `troubleshooting.md`; steps in `ADDING_A_DEVICE.md` |
| `ChatBroadcast/knowledge/PENDING.md` | "Traffic light station: new device, first draft, not on hardware. Messages `light`, `light_btn`." Normally part of the same commit, but outside this session's files |
| `docs_and_design/2026-12-joint/message-format.md` | Letter `T`, `light`, `light_btn` |
| `Experiments/CrowPanel5_Display/roster.py` | `STATION_KINDS` |
| `tools/deploy.py` | A `traffic` type |
| `Simulator/` | A traffic light host, if games should preview on screen |
| `DEVICE_VERSIONS.md` | A section, once a board is flashed |

The new messages:

```
{"type": "light", "c": ["RED", "OFF", "OFF"], "s": "a", "to": "<address>"}
{"type": "light_btn", "b": "red"}
```

`c` is top, middle, bottom. `s` (`a`, `b` or `both`) and `to` are optional.

## Where the hand-off and the prompt differed

- **Branch:** the hand-off names `September_2026`; this used `december-staging`.
- **Game files:** `_traffic`, not `_light`.
- **"Didn't work":** all red, two pulses, not amber. Amber pulses now mean the controller is busy or has no such game.
- **Card read:** a pale purple pulse, not white. Both follow the icon display's color meanings (Jenn, 2026-12-29).
- **Button response:** the hand-off asks for 50 ms. Simulated presses with no card on the reader stayed within it. A press during a card's signal, or beyond the flash limit, takes longer.
- **Freeze dance** is named `freezelights`, because the wand already has `freezedance`.
