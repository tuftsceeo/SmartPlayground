> **Status (2026-12-02): superseded** by [2026-12-01-joint-plan.md](2026-12-01-joint-plan.md). Kept for history; do not implement from this file.

# Plan: Bag3 SplatCompanions — a one-to-one, relay-only Splat bridge

## Context
Users find the one-to-many model confusing: one Splat host wand holds four Splats and runs type 9 lobby games (`Wand Module/lib/splat_host.py`, `lobby_game.py`). We are going back to one bridge per Splat. Your decisions so far:
- **Bridge model:** relay only. Games run on other devices; the bridge forwards commands and presses and never runs a game.
- **Hardware first:** the companion. The board is MiniSplatCompanion's: one XIAO C6, 3 NeoPixels, MAX17048, **no NFC reader**.
- **Who drives it:** any game on air.
- **Splat binding:** a pinned MAC in `/splat_mac.txt`, falling back to the first Splat found.
- **Location:** a new tree, `Bag3/Code/SplatCompanions/`. `Experiments/MiniSplatCompanion/` stays as it is.
- **Message format:** hybrid.
  - Commands and presses are broadcast, addressed to a color identity or to all companions.
  - Assignment is an acked unicast to the companion's MAC; a wand reads the Splat's NFC tag and sends it.
  - Optionally, a stored press reflex.
- **Identity:** three colors on the Splat, using the LED split you gave:
  - left = even LEDs below 7: (0, 2, 4, 6)
  - right = even LEDs above 7: (8, 10, 12)
  - middle = all odd LEDs (1, 3, … 13)

Outcome: firmware that one person can flash, pin to a Splat, and drive from any wand game, plus an off-device test.

## Files (all new, under `Bag3/Code/SplatCompanions/`)
| File | Content |
|---|---|
| `main.py` | Boot and loop. Built from `Experiments/MiniSplatCompanion/main.py`: keep the radio prewarm (ESP-NOW with onboard antenna GPIO3=0/GPIO14=0, then BLE, before any other import), `_boot_grace`, `stdin_drain`, battery and status pixels, `_emit` JSON lines. **Remove** game loading, `game_store`, `game_slots`, `espnow_code` pulls, `_StartGameCapture`, `stubs.py`. |
| `relay.py` | The message handler (protocol below). Imported after the radio is up. |
| `identity.py` | Three palette names from the companion's own MAC, with an optional `/identity.txt` override (`turnred,turnblue,turngreen`). Builds the id string (`red-blue-green`) and the three LED groups. Lights the Splat with `ble_splat.setLEDs(leds, r, g, b)` per group at glow scale. |
| `splat_link.py` | MiniSplatCompanion's `mini_splat.py` minus `GameSplats`: one `SplatHub`, pinned MAC, reconnect, scan gate. |
| `hubtype.txt`, `lib/hubtype.py` | `splat_companion_relay`: 3 LEDs on GPIO20, I2C 22/23. Its own file. |
| `lib/` | Byte copies from `Wand Module/lib/` of what is still imported: `espnow_manager` (with `EXTERNAL_ANTENNA = False`, as MiniSplat), `splat_hub`, `splat_link`, `splat_api`, `ble_splat`, `pwire`, `leds`, `brightness`, `battery`, `max17048`, `stdin_drain`. No `nfc_reader`, `pn532` or `game_store`. |
| `README.md` | Hardware, deploy, the protocol, identity groups, open items, and a list of which lib files are copies. |
| `tests/test_relay.py` | CPython test with a fake ESP-NOW and a fake Splat. Built on the stubs in `Experiments/SplatAuthoringRows/tests/wandsim.py` and `tools/devtests/boot_splat.py`. |
| `bench/sc_drive.py` | A small wand-contract game (`play(nfc, leds, buz, accel, i2c, enow, batt)`) that drives companions over the protocol, for the hardware check. |

Wand Module's `splat_api.py` is the source of truth for action names, and its `LED_PARTS` is not edited. The identity groups live in `identity.py`, so `ChatBroadcast/tools/sync_splat_actions.py` is unaffected.

## Protocol (JSON through `espnow_manager`, types prefixed `sc_`)
**To companions:**
- **`{"type":"sc_do","to":"all"|<id>,"a":[names]}`** (broadcast): play `splat_api` names on the Splat.
- **`{"type":"sc_reflex","to":…,"a":[names]}`** (broadcast): store names to play locally on each press. `"a":[]` clears them.
- **`{"type":"sc_who","s":<Splat MAC>}`** (broadcast): the companion holding that Splat answers with `sc_here`. A wand sends this after reading a `splat-<mac>` tag.
- **`{"type":"sc_assign","v":<short value>}`** (acked unicast via `pwire.send_acked`): store a game value, such as a team or an owner. Flash to confirm.
- **`stop` / `start_game`:** clear the reflex and the assignment, turn the Splat off, and show the identity again.

**From companions:**
- **`{"type":"sc_here","s":<Splat MAC>,"c":<id>}`** (acked unicast to the asker).
- **`{"type":"sc_press","c":<id>,"e":"down"|"up","v":<assignment or null>}`** (broadcast), at most one per 250 ms. Same idea as station mode's `splat_press`.
- **`{"type":"sc_hello","c":<id>,"s":<Splat MAC>,"ok":<linked>}`** (broadcast) every 5 s, so games know which companions are nearby.

Duplicate commands are made harmless with `pwire.Dedupe` on an optional `"q"`.

## Reused code
- `Experiments/MiniSplatCompanion/main.py`: boot, prewarm, status pixels, battery, emit.
- `mini_splat.py`: the Splat link.
- `Wand Module/lib/pwire.py`: `send_acked`, `ensure_peer`, `Dedupe`.
- `splatpair.py`: `pick_pair` and `PALETTE`, as the model for deriving identity from a MAC.
- `splat_api.SplatAPI.play/off`: command playback.

## Not in this plan (follow-ups once the companion works)
- A wand-side `splat_relay` helper and the `splat-` tag → `sc_who` → `sc_assign` flow in `Wand Module`.
- ChatBroadcast knowledge and the `splatGameCheck` contract for relay games.
- Simulator support.
- Retiring the Splat host role.

## Verification
1. `python -m py_compile` on every new `.py`.
2. `python3 tests/test_relay.py`:
   - targeting: `all`, own id, another id;
   - the reflex plays on a press;
   - press rate limit;
   - `sc_who` gets an answer only for the held Splat;
   - assign/stop clearing;
   - boot import order: no radio-claiming import before the prewarm.
3. `diff` the `lib/` copies against `Wand Module/lib/`. Only `espnow_manager.py` line 39 may differ.
4. Hardware, with your OK and following `HARDWARE_PROTOCOL.md`:
   - flash MicroPython v1.28.0 (known issue `2026-11-12-splat-host-v129-firmware.md`);
   - deploy with `mpremote … resume`;
   - pin a Splat;
   - run `bench/sc_drive.py` on a wand with two companions.
   Results get reported as "the log shows"; you confirm what the Splats look like, including whether the three identity groups read as left/middle/right.
