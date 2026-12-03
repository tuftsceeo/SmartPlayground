# Hardware test plan: every joint-plan change on hardware

Status: draft for the user's review (2026-12-02, revision 2).

**Rule for this run:** every change the sessions made is assumed to have unknown problems until a
test on hardware shows it works. That includes app and Simulator code that relies on the firmware
behaving a certain way. The [coverage table](#coverage-every-change-and-its-tests) maps every
changed file to the tests that exercise it; after a fix, re-run only the tests listed for the files
the fix touched.

**Priorities, in order:**
1. ChatBroadcast ↔ controller connection is stable.
2. The new firmware works on wands, the Icon Display and the Splat companion.
3. Companion games run end to end: app → controller → companion, and match the Simulator.
4. **Later:** the Flasher entries, and a code-generation test of Splat games (only after the
   companion passes here).

The step-by-step failure playbook is [hardware-agent-runbook.md](hardware-agent-runbook.md); the
**R** and **C** tags below are its step numbers ([hardware-run.md](hardware-run.md) and
[hardware-run-companion.md](hardware-run-companion.md)).

## Who does it
| Mark | Meaning |
|---|---|
| **You** | Needs your hands: plug, tap a tag, press a button, use ChatBroadcast. |
| **You watch** | The agent sends the command; you say what the device did. |
| **Agent** | No person needed. |

The controllers accept the same `fleet.*` commands over USB that ChatBroadcast sends, so the agent
drives the firmware tests and reads the replies. ChatBroadcast is tested separately, for the app's
side.

## USB ports (3 at a time) and devices
| Port | Holds |
|---|---|
| 1 | Controller A |
| 2 | Controller B |
| 3 | One wand, display or companion at a time (logs and firmware copy) |

**One program per port.** ChatBroadcast holds ports 1–2 in phases 1–2 and 5; the agent holds them
in phases 3–4, 6 and 7. Port 3 is always the agent's.

| Name | Device | Claimed to |
|---|---|---|
| A | Broadcast **Dial** (preferred) | — |
| B | Broadcast **Box** (preferred) | — |
| W1, W2 | Bag3 wands, staging firmware | A |
| W3 | Bag3 wand, staging firmware | B |
| W0 | Bag3 wand on its current firmware, never changed | none |
| D1 | Icon Display, staging firmware (**required**: its firmware changed) | A |
| S1 | Splat companion + one Splat | A, by a wand tapping the sticker |

A Dial and a Box together test both controller firmware trees. With two of the same kind, the other
tree is untested on hardware; say so in the results.

Wands, the display and the companion run on their own batteries (confirmed).

## Before the run
- MicroPython on the wands and display: v1.27, v1.28 or v1.29 (v1.29 after a backup of the board's
  files). On the companion: v1.27 or v1.28; the agent stops on v1.29. Flashing MicroPython is your
  call.
- Files the plan deleted stay on updated wands (as with the Flasher); the new code never loads them.
- Wand files come from the **Bag3 Wand** list, `Wand Module/flash_bundle/flash_manifest.json`
  (`manifests/wand.yml` is the Bag2 wand).
- Every other Splat off while S1 first boots (2.6).
- Firmware goes on by the agent with `mpremote`, copying the same files the Flasher manifests list
  (`Live_Page/Flasher/manifests/*.yml`). The Flasher itself is tested later.

## Phase 0: agent prep, no devices (agent ~20 min)
| # | Who | Task |
|---|---|---|
| 0.1 | Agent | Check out `joint-claim-splat`, record the commit, create `joint-hw-run` and `Experiments/JointPlanHardwareRun/`. |
| 0.2 | Agent | Baseline: the three joint devtests, `SplatCompanions/tests/test_companion.py`, Simulator pytest, ChatBroadcast node tests. Record pass counts. |
| 0.3 | Agent | Serve the repo on `localhost:8000`. ChatBroadcast is `Bag3/Code/ChatBroadcast/index.html` (not `Live_Page/`). |
| 0.4 | Agent | Prepare test games on `joint-hw-run`: `splatping` + `splatping_splat` (exist); `splatsoak` + `splatsoak_splat` (from S2 on staging, for phase 6); a wand game declaring `PLAYERS_MIN` (must be refused); 6 tiny wand games with 20-character slugs (fill the game list for the size test). |
| 0.5 | Agent | Prepare host scripts: a two-controller driver (from `2026-11-18-multi-controller-bench/multi.py`) and a checker listing each `status_report` with label, heading (`cls` vs `host_id`), `v`, `r`, `g` and size in bytes. |

## Phase 1: controllers and the ChatBroadcast connection (you ~15 min)
| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 1.1 | You | Plug A into port 1 and B into port 2; tell the agent which is which. | — | — |
| 1.2 | Agent | Check the MicroPython version; deploy staging firmware (routine update); reset; record `host_id` (`identify`); copy the 0.4 test games to A's `/flash/games/`; reset A; `games.list`; `stats.get` as a baseline. | Boots, no WiFi out-of-memory; games listed | R1 |
| 1.3 | You | On A: Utility Tags → **claim** → write a blank tag, label it "A". Read it back with the controller's Read. Same on B. Tell the agent the text. | Text is `claim@<A's host_id>` | R3 |
| 1.4 | Agent | Release ports 1 and 2 (`lsof` shows them free). | — | — |
| 1.5 | You | Open ChatBroadcast (localhost). Connect one tab to A, a second to B. Open the game library on A. | Connects; `splatping` is listed (the controller library has no device pills; they show on My games, Example games and the send screen) | — |
| 1.6 | You | Make sure each controller is on its home screen (a card screen turns its radio off). Scan on each (no devices on yet). Then unplug A's USB, plug it back, reconnect, scan. Same on B. | No error; reconnects first try | — |
| 1.7 | You | **Leave both tabs connected** through phase 2 (the connection soak, about 45 min). Use them as a teacher would between devices: rescan, open the game library, open a device's details. | — | — |

## Phase 2: devices, one at a time on port 3 (you ~3 min per device)
ChatBroadcast stays connected to A and B. Order: **W1, W2, W3, D1, then S1**.

| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 2.1 | You | Plug the device into port 3. | — | — |
| 2.2 | Agent | Record the MicroPython version (v1.29: back up first; companion: stop on v1.29); copy the staging files from the device's Flasher manifest; reset; read the boot log. | No `ImportError`, no `ESP-NOW init failed`; `device_cfg` imported after the radio | R2, C1 |
| 2.3 | You | W1, W2, D1: tap on tag A. W3: tap on tag B. Watch for the check and beep. | Check + beep | R4 |
| 2.4 | Agent | Log shows `Claimed by controller …`; reset; `/device.json` still has `cls`. | Claim survives restart | R4 |
| 2.5 | You | In the ChatBroadcast tab of that controller, press Rescan. | The device appears under **Mine** (W3 on B) | R5 |
| 2.6 | You + agent | **S1 only:** switch on one Splat. You: light 2 goes amber → dim blue; all 3 lights work. Agent: `/splat_mac.txt` saved; reset → same Splat again; I2C scan finds the gauge at 0x36. | Linked, pinned, relinks | C2 |
| 2.7 | You + agent | **S1 only:** Rescan on A: S1 under **Not assigned**. Then tap W1, idle, on the Splat's sticker. Agent: companion log shows `splat_join` and `cls` saved. Rescan on A. | S1 moves to **Mine** on A, **Other controller** on B | C3, C4 |
| 2.8 | You | Unplug. After S1, plug **W1** into port 3 for phases 3–4. | — | — |
| 2.9 | You | Close both ChatBroadcast tabs; tell the agent. | — | — |
| 2.10 | Agent | Take ports 1–2. `stats.get` on A and B; compare with 1.2's baseline. | No controller restart or link error during the soak | connection |

## Phase 3: firmware tests, agent drives both controllers (you ~10 min watching)
| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 3.1 | Agent | `fleet.scan` on A and B; check every device's reply. | All 6 devices heard; `kind` W/D/S letters right; `v` 0.2.0 (none on W0); headings right on both controllers; each reply ≤240 bytes | R5 |
| 3.2 | Agent | Size worst case: distribute the 6 long-slug games to W2; `fleet.set` W2 with an 8-letter nickname and shape `BATTERY_EMPTY`. Scan. | W2 still heard; ≤240 bytes; `g` and `cls` complete (optional fields dropped first) | R5 |
| 3.3 | Agent + you watch | `fleet.start colorsays` from A to W1, W2; from B to W3; `fleet.start picturemoves` from A to D1; `fleet.start jumpin` from A to S1. | Acked; `r` set on each; you confirm all started | R13, C7 |
| 3.4 | Agent | **Rescan storm:** A and B scan every second for 15 s, games running. | Median = all devices, minimum one short at most; `r` unchanged (no game stopped); S1 keeps its Splat | R6 |
| 3.5 | Agent + you watch | Find Me from A on W1 (in game), then on W2 after stopping its game (idle). | W1: ID once, then `colorsays` restarts from its beginning; repeat copies ignored. W2: ID, back to idle | R7 |
| 3.6 | Agent + you watch | Find Me from **B** on W1 and on S1. | Dropped (log); both keep playing | R7, C5 |
| 3.7 | Agent + you watch | `fleet.set` from A: W1 idle (nickname, shape, colour); W3 from A (must be refused); W1 with an unknown shape plus a nickname; W2 in game. Find Me on W1. | Acked and reported; B's device refused; unknown shape skipped, nickname applied; W2's game keeps running; Find Me shows nickname in colour, then shape | R8 |
| 3.8 | Agent | `fleet.set` with a malformed address. | Error reply; the controller keeps answering | — |
| 3.9 | Agent + you watch | D1: Find Me (in game), `fleet.set` with a display shape, Find Me again. | ID shown, game restarts; new ID shown | R7, R8 |
| 3.10 | Agent + you watch | S1: Find Me from A; `fleet.set` colour; Find Me again. | ID colour ~5 s, duck sound, `jumpin` restarts; then the new colour | C5, C6 |
| 3.11 | Agent | `fleet.distribute splatping` from A to S1 and W1. | Both report `splatping` in `g`; S1 starts it (C8 lights) | C8 |
| 3.12 | Agent + you watch | `fleet.distribute` the `PLAYERS_MIN` game to W2, then `fleet.start` it. | Load-failure display, back to idle, no crash | R11 |
| 3.13 | Agent | `fleet.distribute` a game from A to **W0** (old firmware; `code_push` now carries `cls`). | W0 reports it in `g` | R10 |

## Phase 4: tag taps (you ~10 min)
W1 on port 3 for its log.

| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 4.1 | You | Tap W1, idle, on a start card for a game it doesn't have. | Red X, then idle | R11 |
| 4.2 | You | If you still have any old `splathost`, `player`, `unpair` or `simonstomp` card, tap W1 on it. | No crash; idle after | — |
| 4.3 | You | Start `splatping` on W1; tap W1 on the Splat's sticker mid-game; tap again within 2 s. | S1 starts `splatping`; W1 keeps playing; 2nd tap does nothing. Agent: 3 `splat_join` sends | C9 |
| 4.4 | You | Start `colorsays` on W1 (not on S1); tap the sticker. | S1's lights flash red 3 times | C9 |
| 4.5 | You | Tap W3 on tag **A**. Agent scans. | W3 now **Mine** on A, keeps its nickname; **Other** on B | R4 |
| 4.6 | You | Tap W0 (old wand) on a getcode card from A; play. | Downloads and plays as before | R10 |

## Phase 5: ChatBroadcast, the app's side (you ~35 min)
| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 5.0 | Agent | Release ports 1–2. | — | — |
| 5.1 | You | Connect both tabs. Device list on A and on B. Screenshot each. | Three headings; W/D/S labels and nicknames; W0 **Needs update** but selectable; "Tap tag to claim", no Find/Edit on other rows; row details show games, running game, version, controller | R5 |
| 5.2 | You | Press Rescan 3 times quickly. | The list keeps every device; partial count shown while scanning | R6 |
| 5.3 | You | Edit W2 from the app: nickname, a shape from the scrolling grid, a colour. Then Find Me. | List shows the nickname; device shows it | R7, R8 |
| 5.4 | You | Pick a game; **Start on N** for A's wands. | Those wands start; B's don't | R13 |
| 5.5 | You | **Splat path, end to end.** Ask ChatBroadcast for a small wand + Splat game (e.g. "press the Splat to light the wand"). Check the **Splat code** tab and the Splat pill. Run it in the Simulator (companion panel). Send to A; distribute to W1 and S1; play. | Code tab and pill shown; plays in the Simulator; on hardware it behaves the same as in the Simulator. Note any difference | C8 |
| 5.6 | You | Class-only game (R12): on A choose **Yes, keep us apart**, on B **No, just us**. Try both in the Simulator first. Send to each class's wands; play side by side. | A's wands ignore B's presses; B's react to all; Simulator matched | R12 |
| 5.7 | You | Put screenshots in `Experiments/JointPlanHardwareRun/screens/`; close both tabs. | — | visual |

This phase is a path test of the app, not a test of code-generation quality (that comes later).

## Phase 6: whole-room stability under load (you: a few presses; runs as long as you like)
Nothing here is an idle wait: every device runs a game and talks on the radio the whole time.

**What runs:**
- **S1 (on port 3, battery in) runs `splatsoak`:** the Splat changes colour every second, plays a
  sound every 20 s, and answers each press at once with a white flash and a note. Once a minute the
  companion logs presses, colour commands sent and failed, sounds, Splat relinks, longest loop gap,
  free memory, and wand messages received and missed.
- **W1 runs `splatsoak`'s wand file:** it sends a message every 2 s for S1 to count.
- **W2, W3 and D1 keep a game running** (`colorsays`, `colorsays`, `picturemoves`).
- **Controller A scans every 30 s; B every 45 s.**

| # | Who | Task | Pass | Covers |
|---|---|---|---|---|
| 6.1 | Agent | Copy `splatsoak` files to A (if not done); distribute to S1 and W1; start everything above; start logging S1 and both controllers' scans. Tell you when it's running. | All running | C8 |
| 6.2 | You | Press the Splat a bit near the start, any time in the middle if you like, and a bit before you end. Mix slow presses and fast mashing. Tell the agent if any press got no response or felt slow. **To end, just tell the agent "stop".** Any length works; longer is better. | — | — |
| 6.3 | Agent | Stop; read the logs; report the length of the run. | No device restarted; Splat never relinked; every logged press answered within 0.2 s and none felt slow to you; zero failed colour commands; 2 % or fewer wand messages missed; free memory flat; every device answered every scan and its game never stopped (`r` unchanged) | C2, C9, R6 |

## Phase 7: agent wrap-up (agent ~15 min)
| # | Who | Task | Covers |
|---|---|---|---|
| 7.1 | Agent | Take ports 1–2. `stats.get` on A and B against 2.10: no controller restart or link error during phases 5–6 (the connection under real use). Read the games staged on A and B: A's class-only game has `CLASS_ONLY = True`, B's doesn't; 5.5's game is staged as `<slug>.py` + `<slug>_splat.py`. Reset both. | R12, C8 |
| 7.2 | Agent | Compare the screenshots with the rest of the app: fonts, colours, spacing, buttons, instructions of 5 words or fewer. | visual |
| 7.3 | Agent | Write `results.md`; commit logs; push `joint-hw-run`; summary for oversight listing failures by file (coverage table). | — |

**Your time:** about 95 minutes, plus a few presses in phase 6. **Elapsed:** about 4 hours, plus however long phase 6 runs (estimates).

## Coverage: every change and its tests
| Area | Changed files (`Bag3/Code/`) | Tests |
|---|---|---|
| Controller claim tag | `bdial_server.py`, `bbox_server.py` (Utility Tags) | 1.3, 2.3 |
| Controller status forwarding, `cls` on find/push | `fleet.py` (both) | 3.1, 3.5, 3.6, 3.13 |
| `fleet.set`, `fleet.start`, bad-address guard, shape cap 16 | `bdial_server.py`, `bbox_server.py`, `fleet.py` | 3.2, 3.3, 3.7, 3.8 |
| Controller serves companion files | `code_sender.py` (both) | 3.11, 5.5 |
| Controller connection and stability | all controller changes above | 1.5–1.7, 2.10, 7.1 |
| Wand status timing and size rule | `Wand Module/lib/espnow_manager.py`, `main.py` | 3.1, 3.2, 3.4 |
| Wand settings file, claim, `set_config` | `lib/device_cfg.py`, `main.py`, `lib/nfc_reader.py` | 2.3, 2.4, 3.7, 4.5 |
| Wand `cls` rule, `CLASS_ONLY` | `lib/espnow_manager.py`, `main.py` | 3.6, 3.7, 5.6 |
| Wand Find Me | `finddevice.py`, `main.py` | 3.5, 3.7 |
| Wand uninstalled-card error, refusal of lobby games | `main.py`, `lib/game_slots.py` | 3.12, 4.1 |
| Wand `splat_join` (idle and in game) | `main.py`, `lib/nfc_reader.py` | 2.7, 4.3, 4.4 |
| Wand deletions, tags, built-ins | deleted files, `lib/game_tags.py`, `lib/game_slots.py`, `flash_bundle/` | 2.2, 3.3, 4.2 |
| Old wands unaffected | (compatibility) | 3.13, 4.6, 3.1, 3.4 |
| Icon Display: claim, status, Find Me, `set_config`, `cls` | `Stations/IconDisplay/main.py`, `lib/*` | 2.2–2.5, 3.1, 3.3, 3.9 |
| Companion firmware (first time on hardware) | `SplatCompanions/` | 2.2, 2.6, 2.7, 3.1, 3.3, 3.4, 3.6, 3.10, 3.11, 4.3, 4.4, 6.1–6.3 |
| Whole-room stability under load | all device firmware | 6.1–6.3 |
| Device list | `ChatBroadcast/js/distribute.js`, `css/app.css`, `index.html` | 2.5, 5.1–5.4 |
| Splat device file in the app | `js/roles.js`, `js/upload.js`, `js/app.js`, `js/chat.js`, `js/hardware.js`, `js/splat/*` | 1.5, 5.5, 7.1 |
| "Other classes nearby?" | `js/prompt/buildRequest.js`, `knowledge/interview.md`, `platform.md` | 5.6, 7.1 |
| Splat knowledge and game patterns | `knowledge/*` | 5.5, 5.6 (path only; generation test later) |
| Simulator companion and lobby removal | `Simulator/` | 5.5, 5.6 (compared with hardware) |

**Not tested on hardware, on purpose:**
- **Later:** the Flasher's three manifests (`Live_Page/Flasher/`); a code-generation test of Splat
  games, after the companion passes here.
- **No hardware effect:** CoderKit rebuild; `TeacherTools/NFC Station/game_tags.py` (a one-off tag
  tool); tests, devtests and docs.

## When a test fails
- Follow [hardware-agent-runbook.md](hardware-agent-runbook.md) under the R or C tag. Mark FAIL and
  carry on, unless the runbook marks it **Blocks**.
- The agent fixes nothing in the design. Evidence goes to oversight through you; oversight routes the
  fix to the owning session.
- After a fix: redeploy only the changed files, then re-run the tests the coverage table lists for
  them.
