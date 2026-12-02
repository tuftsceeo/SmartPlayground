# Hardware run plan: who does what (joint plan, final phase)

Status: draft for the user's review (2026-12-02). It doesn't replace the checks in
[hardware-run.md](hardware-run.md) (tagged **R1–R13** below) or
[hardware-run-companion.md](hardware-run-companion.md) (tagged **C1–C9**). It sets their order,
who does each part, and how the 3 USB ports are used. The local agent's failure playbook in
[hardware-agent-runbook.md](hardware-agent-runbook.md) uses the same R and C numbers.

## Why reorder
- The old order made you drive ChatBroadcast for every check, about 90 minutes of your time.
- The controllers accept the same `fleet.*` commands over USB that ChatBroadcast sends. So the agent
  can drive scans, Find Me, edits, starts and downloads itself and read the answers
  (HARDWARE_PROTOCOL.md: "Drive from the host whatever can be driven").
- **Your time goes only to what needs hands or eyes:** plugging in, NFC taps, the Flasher's port
  picker, buttons, and what screens, lights and sounds do.
- ChatBroadcast is tested once, in its own phase, for the app's side of the same features.

## Who does it
| Mark | Meaning |
|---|---|
| **You** | Needs your hands: plug or unplug, tap a tag, press a button, click in Chrome. |
| **You watch** | The agent sends the command; you say what the device did. |
| **Agent** | No person needed. The devices only have to be plugged in, or switched on and in range. |

## USB ports (3 at a time)
| Port | Holds | When |
|---|---|---|
| 1 | Controller A | the whole run |
| 2 | Controller B | the whole run |
| 3 | Bench port: one wand, the display or the companion | changes per phase (below) |

- **One program per port.** The agent holds ports 1–3 in phases 1–4 and 6. ChatBroadcast holds
  ports 1 and 2 in phase 5. The agent hands them over in step 5.0 and takes them back in 6.0.
- Devices not on port 3 run on their own batteries (see the first question below).

## Devices
| Name | Device | Claimed to |
|---|---|---|
| W1, W2 | Bag3 wands, flashed from staging | A |
| W3 | Bag3 wand, flashed from staging | B |
| W0 | Bag3 wand left on its current firmware, never plugged in | none |
| D1 | Icon Display, flashed (optional) | A |
| S1 | Splat companion, flashed, with one Splat | A, from a wand tap (C4) |

## Confirm before the run (your answers)
1. **Battery power:** do the wands, the Icon Display and the companion run on their own batteries
   when unplugged? This plan assumes yes, because only 3 ports are free.
2. **MicroPython v1.28.0 on the companion:** the agent checks it in step 2.2. If it differs, it
   stops and asks you; flashing MicroPython is your call.
3. **Other Splats off:** can every other Splat stay off while the companion first boots (step 2.7)?
4. **Hardware fitted on the companion:** battery gauge, 3 lights on GPIO20, antenna (the
   companion sheet's last section). The agent checks the gauge itself in step 2.7.

## Phase 0: agent prep, no devices (agent ~15 min; you: none)
| # | Who | Task |
|---|---|---|
| 0.1 | Agent | Check out `joint-claim-splat`, record the commit, and create branch `joint-hw-run` with `Experiments/JointPlanHardwareRun/`. |
| 0.2 | Agent | Run the off-device suites as a baseline: the three joint devtests, `SplatCompanions/tests/test_companion.py`, Simulator pytest, ChatBroadcast node tests. Record pass counts. |
| 0.3 | Agent | Serve the repo on `localhost:8000`. |
| 0.4 | Agent | Screenshot pages that need no login: the Simulator's companion panel (with the `splatping` game) and the Flasher's Splat Companion card. |
| 0.5 | Agent | Prepare host scripts: a two-controller driver (from `2026-11-18-multi-controller-bench/multi.py`), and a checker that lists each `status_report` with its label, heading (`cls` against `host_id`), `v`, `r` and size in bytes. |

## Phase 1: controllers on ports 1 and 2 (agent ~15 min; you ~4 min)
| # | Who | Task | Tag |
|---|---|---|---|
| 1.1 | You | Plug in A and B. Tell the agent which port is which. | — |
| 1.2 | Agent | Check the MicroPython version, deploy staging `BDialFirmware/` or `BBoxFirmware/` (routine update), reset, check the boot log (no WiFi out-of-memory), and record each `host_id` from `identify`. | R1 |
| 1.3 | Agent | Copy `splatping.py` and `splatping_splat.py` to A's `/flash/games/`, reset A, and check `games.list`. | C8 setup |
| 1.4 | You | On A: Utility Tags → **claim** → write to a blank tag; label it "A". Same on B. The agent logs both controllers. | R3 |

## Phase 2: flash and claim, one device at a time on port 3 (agent ~25 min; you ~3 min per device)
Order: **W1, W2, W3, D1, then S1**. For each device:

| # | Who | Task | Tag |
|---|---|---|---|
| 2.1 | You | Plug the device into port 3; tell the agent. | — |
| 2.2 | Agent | Check the MicroPython version (before flashing). | — |
| 2.3 | You | In the Flasher (localhost, ref `joint-claim-splat`), pick the device type and flash. Chrome's port picker needs your click. | R2, C1 |
| 2.4 | Agent | Check that `device_cfg.py` is on the board, reset it, and read the boot log: no `ImportError`, no `ESP-NOW init failed`. | R2 |
| 2.5 | You | **W1, W2, D1:** tap on tag A. **W3:** tap on tag B. **S1:** skip. Watch for the check and the beep. | R4 |
| 2.6 | Agent | Log shows `Claimed by controller …`. Reset, then read `/device.json`: `cls` survived the restart. | R4 |
| 2.7 | You + agent | **S1 only:** you switch on one Splat and watch light 2 go from amber to dim blue. The agent reads `/splat_mac.txt`, resets the companion, and checks the log shows the same Splat again. It also scans I2C for the battery gauge at 0x36. You say whether all 3 lights work. | C2 |
| 2.8 | Agent then you | **S1 only:** the agent scans from A (the companion should be **Not assigned**). Then you tap W1, idle, on the Splat's sticker. The companion log should show `splat_join`, and a rescan from A shows it as A's. | C3, C4 |
| 2.9 | You | Unplug the device. **After S1, plug W1 back into port 3** for phases 3 and 4. | — |

## Phase 3: agent drives both controllers (agent ~20 min; you ~6 min watching)
All devices on and in their usual classroom range. W1 on port 3 for its log.

| # | Who | Task | Tag |
|---|---|---|---|
| 3.1 | Agent | `fleet.scan` on A and on B. For each device, check `kind`, `v` (0.2.0; none on W0), `cls`, size ≤240 bytes and its heading. Expected on A: W1, W2, D1, S1 **Mine**; W3 **Other controller**; W0 **Not assigned** with no `v`. B sees the reverse. | R5, C4 |
| 3.2 | Agent + you watch | `fleet.start colorsays` from A to W1 and W2, and from B to W3. Rescans show `r` = `colorsays`. You confirm all three started. | R13 |
| 3.3 | Agent | **Rescan storm:** `fleet.scan` on A and B every second for 15 s, with the games running. Record devices per window. **Pass:** median = all devices, minimum at most one short, and `r` unchanged on every reply (no game stopped). | R6 |
| 3.4 | Agent + you watch | `fleet.find` from A on W1. The log should show one ID screen, then `colorsays` relaunched (repeat copies ignored). You report the 6 digits, one colour, the beep, and the game restarting from its beginning. | R7 |
| 3.5 | Agent + you watch | `fleet.find` from **B** on W1. The log should show it dropped by the `cls` rule. You confirm W1 kept playing. | R7 |
| 3.6 | Agent + you watch | `fleet.set` from A on W1 (nickname, shape, colour): acked, and the next `status_report` carries them. The same from **B**: log shows `set_config refused`. Then Find Me from A: you report the nickname letters in the colour, then the shape. | R8 |
| 3.7 | Agent | `fleet.distribute` a pulled game from A to **W0** (old firmware, `code_push` now carries `cls`). W0's next reply lists it in `g`. **High priority:** old wands must still download. | R10 |
| 3.8 | Agent + you | `fleet.start jumpin` from A on S1; `r` = `jumpin`. You press the Splat: a colour and an animal sound. | C7 |
| 3.9 | Agent + you watch | `fleet.find` from A on S1: you report the ID colour for about 5 s, a duck sound, then `jumpin` restarting. From B: you report nothing happens. | C5 |
| 3.10 | Agent + you watch | `fleet.set` from A on S1; then Find Me: you report the chosen colour. | C6 |
| 3.11 | Agent + you watch | `fleet.distribute splatping` from A to S1 and W1. Replies list `splatping` in `g`. You report S1's download lights, then a cow sound and white flash on a Splat press. | C8 |

## Phase 4: card and sticker taps (agent ~5 min; you ~8 min)
W1 still on port 3.

| # | Who | Task | Tag |
|---|---|---|---|
| 4.1 | You | Tap W1, idle, on a start card for a game it doesn't have. Watch for the red X, then idle. The agent reads the log. | R11 |
| 4.2 | You | Start `splatping` on W1, then tap W1 on the Splat's sticker during the game; tap again within 2 s. Watch: the companion starts `splatping`, W1 keeps playing, the second tap does nothing. The agent checks W1's log (3 `splat_join` sends) and S1's `r`. | C9 |
| 4.3 | You | Tap W0 (old wand) on a getcode card from A, then play. Watch: it downloads and plays as before. The agent checks W0's `g`. | R10 |

## Phase 5: ChatBroadcast, the app's side (you ~25 min; agent reviews screenshots)
| # | Who | Task | Tag |
|---|---|---|---|
| 5.0 | Agent | Stop everything holding ports 1 and 2, confirm they're free (`lsof`), and tell you. | — |
| 5.1 | You | Open ChatBroadcast from localhost. Connect one tab to A and a second tab to B. (If Chrome won't hold both, do A's checks first, then B's.) | — |
| 5.2 | You | Device list on A: the three headings, **Needs update** on W0, "Tap tag to claim" and no Find or Edit on W3. Same on B. Screenshot both. | R5, C3, C4 |
| 5.3 | You | From the app: one Find Me and one Edit on W2. Watch as in 3.4 and 3.6. | R7, R8 |
| 5.4 | You | Pick a game and press **Start on N** for A's wands. | R13 |
| 5.5 | You | Screenshot the code drawer's **Splat code** tab. | visual |
| 5.6 | You | Class-only game: on A choose **Yes, keep us apart**, on B **No, just us**. Screenshot the choice. Send each to its own wands and play side by side. Watch: A's wands ignore B's presses; B's react to everyone's. | R12 |
| 5.7 | You | Close both tabs (frees the ports) and tell the agent. Put the screenshots in `Experiments/JointPlanHardwareRun/screens/`. | — |

## Phase 6: agent wrap-up (agent ~15 min; you: none)
| # | Who | Task | Tag |
|---|---|---|---|
| 6.0 | Agent | Take ports 1 and 2 back. | — |
| 6.1 | Agent | Read the two class-only games staged on A and B. A's should contain `CLASS_ONLY = True`; B's should not. Reset both controllers. | R12 |
| 6.2 | Agent | Compare your screenshots with the rest of the app: fonts, colours, spacing, buttons, and instructions of 5 words or fewer. | visual |
| 6.3 | Agent | Write `results.md`, commit the logs, push `joint-hw-run`, and give you the summary for oversight. | — |

## Totals (estimates)
| | Tasks | Your time |
|---|---|---|
| Agent only | 18 | none |
| You watch (agent drives) | 7 | about 6 min |
| You (hands) | 19 (phase 2 rows repeat per device) | about 52 min |
| **Whole run** | | **about 60 min of yours, 2 h 15 min elapsed** |

The old order needed about 90 minutes of yours, all in ChatBroadcast.

## Choices that would cut your time further (not taken; your call)
- **The agent copies the firmware to W2 and W3** with `mpremote`, instead of you using the Flasher.
  This saves about 4 minutes, but only W1 would test the Flasher's wand manifest.
- **Skip 5.3** (app Find Me and Edit). Phase 3 tests the firmware; 5.3 only tests the app's buttons.

## When a step fails
- Follow [hardware-agent-runbook.md](hardware-agent-runbook.md) under the step's R or C number.
- Mark the step FAIL and carry on, unless the runbook marks it **Blocks**.
- The agent fixes nothing in the design. Evidence goes to oversight through you.
