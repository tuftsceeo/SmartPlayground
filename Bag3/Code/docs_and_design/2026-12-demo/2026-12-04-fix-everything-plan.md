# Plan: fix every open issue before the demo play session (2026-12-04)

## Context
- **What prompted this.** The Splat Piano test (report `Experiments/JointPlanHardwareRun/2026-12-04-splat-piano-report.md`, commit 84d10770) never got all 8 Splats playing.
- **Where the issues live.** Open issues are split across three places:
  - the fix-plan register (`docs_and_design/2026-12-demo/2026-12-04-fix-plan.md`), still a draft awaiting approval;
  - the Splat Piano report's 15 problems;
  - deployment gaps, including the M5Paper remotes. Only one remote has had the new files copied to it.
- **Goal.** One list, every item with an owner, every fix proved off-device. Then one deployment pass and one play session in which all 8 Splats play.
- **Roles.**
  - **Oversight (this session)** plans, assigns, reviews, merges into `demo-12-2` and keeps the register up to date. It does not edit code.
  - **Sub-sessions** make the edits.
  - **The local hardware agent** deploys and runs devices. It does not edit code.

## How the work runs
- **Each owner works on its own branch**, cut from `origin/demo-12-2` (now 84d10770):
  - `fix-companion`, `fix-app`, `fix-ctrl`, `fix-remote`, `fix-roomtest`, `fix-preview`.
- **Owners push only to their own branch.** Oversight reviews, re-runs the tests and merges into `demo-12-2`.
- **Model and effort (user, 12-04):** Opus at **low effort** for most sessions.
  - Effort is fixed when a session is created, so all six are **new sessions**, made with `create_session`, model `opus`.
  - A, B, C, D and F run at `effort: low`.
  - E (room test) runs at `effort: medium`: it is new test infrastructure across the Simulator and DemoGames.
- **Each brief points the new session at the old owner's work**, so nothing is lost:
  - A: S2's companion progress file;
  - B: D1's ChatBroadcast work;
  - C: D2's controller work;
  - D: D4's M5Paper remote work.
  The old sessions stay idle and are not archived.
- **E and F cover work nobody has owned yet.** The register planned the room test and the preview fix, but neither was ever started.
- **Briefs** follow the rules already set: smallest diff, backwards compatible, nothing allocated before the radio, no hardware, f-strings left alone, AGENTS.md naming and tree rules.
- **Tests:** kept tests check requirements only, never current colours, segments or timings.

## The issue list, with owner and fix
Abbreviations:
- **R#** = fix-plan register issue.
- **P#** = Splat Piano report problem.

### A. Splat companion (S2 → `fix-companion`, `Bag3/Code/SplatCompanions/`)
| Issue | Fix |
|---|---|
| **P13** Leftover ID lights in a game | `GameSplats.__init__` (`mini_splat.py`) calls `ctl.group.off()` before the game runs. `after_game()` already restores the ID glow afterwards. This replaces the local agent's uncommitted `waiting()` → `allLEDsOff` edit, which did not cover this path; that edit is discarded on the user's machine. |
| **P11 + P12** Companion "Started" but not running; companion stuck in a game after its Splat drops | Today `_run_games` (`main.py` ~242) refuses a `SPLATS_LOCAL` game when no Splat is connected at Start. Inferred cause: a sleeping Splat at Start. The fix: <br>• start the game anyway; <br>• leave the search on until a Splat connects, then `pause_search()`; <br>• keep retrying a dropped Splat by address (the existing `_gate` in-game path; this settles R2 as "retry"); <br>• on reconnect, the waiting spinner resumes on its own (`_spin` persists in `splat_api.py`). <br>The companion status lights already breathe when linked and hold steady when not, so they show the lost-Splat state. |
| **P8** ID colours read wrong on Splat LEDs (orange for red, pink for purple) | Adjust the RGB values the Splat uses for the ID code colours (`splat_code`), so each code colour reads as its name on the Splat. Confirmed by eye in the play session; no test pins the values. |
| **P7** `HARDWARE_PROTOCOL.md` stale on splat_companion | Correct the text: companion games are sent over ESP-NOW. |
| **P15** Can't tell which Splat goes with which companion mid-game | No new code. Find Me already shows the ID on the Splat and relaunches the game. Teacher step: use Find Me. Checked in the play session. |
| Tests | `tests/test_companion.py` gains: <br>• a game starts with no Splat, a Splat connects later and its presses arrive; <br>• the Splat is cleared at game start. <br>Drop the `splatmap` / "3 segments" pins (fix-plan rule). |

### B. ChatBroadcast app + knowledge (D1 → `fix-app`)
| Issue | Fix |
|---|---|
| **P4** "To play you need: Wand, 4 Splats, 8 NFC tags" for a Splat-only game | Build the requirements line from the files the game actually has. A Splat-only game needs "Splats" only. |
| **P5** "Start on 7" includes the device whose send failed | `startMacs()` (`distribute.js`) leaves out rows whose send failed in this run; test added to `distribute_test.mjs`. |
| **Note handout** in generated Splat games (rerun game used `KEYS[mac[-1] % 7]`; the last MAC byte is always a multiple of 4, so notes collide) | Knowledge (`game_patterns.md`, Splat section): when each Splat gets its own note, the lowest `src` hands out notes from all 8 `NOTE_VALUES` (the one-decider pattern). Never use a MAC byte modulo N. CoderKit rebuilt. |

### C. Controllers (D2 → `fix-ctrl`)
| Issue | Fix |
|---|---|
| **P10** The Dial identifies as `broadcast_box` | Correct the Dial's identity string in `BDialFirmware/` (the Box copy is untouched). |
| **R10** `kit_test.mjs` (NEXT_DEVICE count) and `box_menu_check.py` (looks for DONE) already fail | Update both to check the current requirement, not old text. |

### D. M5Paper remote (D4 → `fix-remote`, `TeacherTools/M5Paper Remote/`)
| Issue | Fix |
|---|---|
| **Remote `game_tags.py` has diverged** from `Wand Module/lib/game_tags.py` (28 vs 56 lines) | Flag the divergence in the report. Bring the remote's copy and its `config.py` game catalog up to the current built-in and demo games. Remove nothing the remote still uses. |
| Remote's `espnow_manager.py` copy | Check it against the wand's copy and report any divergence. No `get_unique_id` is needed: the remote runs no games. |
| Off-device | `tests/test_offdevice.py` passes. |
| **Deploy to every M5Paper remote** | Hardware step 5 below. Only one remote (`usbserial-5B1F0126401`) has had the new files copied to it, and its screen and scan are still unconfirmed. |

### E. Room test + send checks (new session → `fix-roomtest`) — from the register, never started
- **Room test** on `Simulator/py`, generalising `DemoGames/tests/hot_potato_multi.py`. It runs any game with any number of wands, displays and Splats, and checks these rules:
  - one decider;
  - notes off within 1 s;
  - no `soundOff` / `allTasksOff`;
  - a Splat is lit within 2 s;
  - every device exits on stop within 1 s.
- **Send checks** in `upload.js`:
  - no deciding file without `src`;
  - message names match across files;
  - no MAC-modulo note handout.
- **Simulator P9:** `js/splats.js:209` accepts the `volume` write.
- **Then R6:** run the room test on every built-in and demo game; fix failures by rule.
  - Wand built-in fixes mean re-flashing wands by USB, in step 5.

### F. Preview of any device mix (new session → `fix-preview`) — R5
- A game without a wand file still previews (`app.js` ~2511; `roles.js` `hasPreview`; `Simulator/sim-room.js`).
- A stand-in wand is added only when the game has no wand file.

### G. Oversight
- **Fold this list into** `2026-12-04-fix-plan.md` and mark it approved.
- **Known-issue note** for P14 and R15: `known_issues/2026-12-04-splat-pairing-and-sleep.md` (done).
- **Slides branch** `demo-slides` (f4e9010a and later) is already in `demo-12-2`.
- **Review and merge** each branch.

## Defaults taken unless you say otherwise
- **R2:** a dropped Splat is retried by address until the game ends.
- **P14 pairing first come, first served:** recorded as a known issue. The play-session workaround is to wake all Splats before resetting the companions.
- **R16 held notes:** not offered to generated games for the demo.
- **R8 Capsule:** parked.
- **Prompt eval** (needs an API key): skipped. The room test and send checks run on the saved replies instead.
- **Wand built-ins:** fixed and re-flashed in step 5 only if the room test finds a failure.

## Order
1. **Now, in parallel:** A, B, C, D, E, F on their branches; G register update.
2. **Merge into `demo-12-2`** as each passes review.
3. **Room test over every built-in and demo game**; one batch of fixes.
4. **Code freeze.**
5. **One deployment pass** (local hardware agent, USB, hash-diff copy, per `HARDWARE_PROTOCOL.md`):
   - all 8 companions (`lib/`, `main.py`, `mini_splat.py`);
   - every M5Paper remote;
   - wands and Icon Displays (updated `espnow_manager.py`);
   - Dials, Box and CrowPanel;
   - also: remove "Splat Piano Debug" and old test games from the hub; discard the stashed and uncommitted local edits.
   - **User steps:**
     - charge S-8FE628;
     - claim S-80AA10;
     - wake all 8 Splats.
6. **One play session with the user:**
   - regenerate Splat Piano and play it on all 8 Splats;
   - Stop from the app;
   - Find Me mid-game;
   - the demo games;
   - the M5Paper remote screen, scan and Stop;
   - check that the ID colours read as named.
7. **After sign-off:** merge into `Chat_to_Tap_Doggle`, copy to `Live_Page`, then PR #192.

## Verification (off-device, before each merge)
- **`py_compile`** on every changed `.py`.
- **Companion:** `SplatCompanions/tests/test_companion.py`.
- **App:**
  - `distribute_test.mjs`, `distribute_screens.mjs`;
  - `kit_test.mjs`, `room_smoke.mjs`;
  - Simulator pytest.
- **Sync checks:** `sync_sources.py --check`, `sync_icons.py --check`, `sync_splat_actions.py --check`.
- **Controllers:** `test_fleet.py` (Dial and Box), `box_menu_check.py`.
- **M5Paper remote:** `M5Paper Remote/tests/test_offdevice.py`.
- **Room test:** passes on every DemoGames game and on the saved Splat Piano reply. It fails on the old `mac[-1] % 7` version.
- **Hardware results** are reported as "you reported" or "the log shows" and feed the register; they do not gate code.

## Sessions (started 2026-12-04)
| Part | Session | Branch | Effort |
|---|---|---|---|
| A Companion | session_014nmW9idYWrevrn5UMstasp | fix-companion | low |
| B App + knowledge | session_014nmW9iG8u26XiXzcwfkeaZ | fix-app | low |
| C Controllers | session_014nmW9iwoN8NKALjeSYMv3S | fix-ctrl | low |
| D M5Paper remote | session_014nmW9jGU1gWN8tBDSVAqvC | fix-remote | low |
| E Room test + send checks | session_014nmW9nvNPvFG65LsUZwqDF | fix-roomtest | medium |
| F Preview | session_014nmW9nJRvKgFq7Tyc245bg | fix-preview | low |
