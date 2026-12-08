# Cloud status (12_3_fixes)

Updated: 2026-12-04 13:50 UTC

| Task | State | Notes |
|---|---|---|
| C1 game tags check | done | merged; `tools/check_game_tags.py` reports drift in NFC Station and Live_Page copies (not fixed) |
| C2 add an ingredient (corn) | done | merged; corn icon (291 icons), Cooking + Corn example, room test OK; icon not seen on hardware. Example removed 2026-12-05 at the user's request; the icon stays. |
| C3 Find Me keeps running game | **ready for H5** (local STATUS: H5 skipped, no spare connected; C3 untested on hardware) | merged. Copy ONLY `Bag3/Code/Wand Module/flash_bundle/wand_main.mpy` (from origin/12_3_fixes) to the spare wand as `/wand_main.mpy`; keep its one-line `/main.py` stub. Don't copy `main.py` source (compiling on the wand fragments the radio's memory). sha256 starts `abe4618e642f9cd3`. Pass = log shows `findme: kept <game>`, no `finddevice` start, no game exit. Companion `main.py` also changed; not part of H5. |
| C4 check_tags fix | done | merged; check_tags.mjs passes |
| C5 remote pages | done | merged daa5feda; remote off-device tests 0 failures |
| C6 pairing doc | done | first come, first served recorded as the design |
| C7 (stretch) card-mode scans | done | merged; `card.exit` on Box and Dial, app retries scan once; not on hardware |
| C8 Splat cap 4 → 8 (user ask) | held until after the demo (user choice, 14:05 UTC) | Branch `pd-c8-splatcap` (not merged; `12_3_fixes` stays at 4). The cap change and tests pass, but `tools/splat_cap_eight.mjs` timed out: 8 simulated companions (one Pyodide each) did not all reach ready in 600 s headless. How many booted is unknown. After the demo: log boot progress, find the highest count that boots, set the cap to that |
| C9 display/companion errors to chat (user ask) | done, merged 73fc9e9a | `js/app.js`: an icon display or Splat companion sim error (JSON error line or `[FAIL] game load`) opens the Can't-simulate pop-up; "Send problem to chat" names the device and sends its log. USB wand `game_load` error adds a "Fix it in chat" chip. Test: `tools/peer_error_chat_test.mjs` pass; all other browser/node tests and Simulator pytest (99) pass. Not tested: USB wand chip (no test), look in a real browser, pop-up sits on the wand panel |
| Corn preview test | done | `ChatBroadcast/tools/corn_example_preview.mjs` (8270f389) |

H5 reads the C3 row. When it says **ready for H5**, it lists the exact device files to copy.

## Off-device testing on 12_3_fixes (cc04565e, 10:35 UTC)

- **Pass:** companion, remote `test_offdevice`, Box (serve, tags, blank menu, menu check), Dial `test_fleet`,
  `sync_icons --check` (291), `sync_splat_actions --check`, `build_wand_bundle --check`, `test_check_game_tags`,
  `DemoGames/tests/run.sh`, Simulator pytest (99), every ChatBroadcast node test (incl. `check_tags`, `ingredient_example_test`).
- **Pass, browser (headless Chromium):** `preview_no_wand`, `distribute_screens`, `tag_maker_screens`.
- **Pass, ad-hoc browser smoke (not committed):** the app loads with no page or console errors; the Cooking + Corn
  detail preview prints "Recipe matched!" on hold for corn and for corn+butter+cheese, and "No matching recipe"
  for corn+egg.
- **Fail, known:** `chat_ui_smoke.mjs` (marked STALE 2026-11-12; expects the old "Help me choose" chip);
  room test on built-ins `goalrace` (one decider, bench-only) and `echobeat` (fix held on `fix-companion`).

## Read from hw_bench/NOTES.md (local agent's raw notes; not yet in its REPORT)

- The log shows the Dial's main DRAM region nearly exhausted after boot (2236 B free, min 216 B; largest IDF block 7680 B).
  Possible link to the open `2026-11-14-dial-keyboard-send-stall.md` (D2: screen work vs memory). Folded into that note
  once REPORT.md lands; not being worked (known issue).
- The log shows the wand boot countdown is "Ctrl-C within 2s", not the 30 s the shared plan assumed.

## hw_bench REPORT folded in (12:50 UTC)

Local agent done (H1-H4 and end check pass; H5 skipped, no spare, so C3 is untested on hardware).
- `DEVICE_VERSIONS.md`: bench results added to wands B4:3A:45:8A:97:58, B4:3A:45:8A:8F:D8 and Dial 3C:DC:75:EE:50:94.
- New note `known_issues/2026-12-04-wand-nfc-bad-ack-at-boot.md` (1 in 50 quick resets per wand; recovers by design).
- `known_issues/2026-11-14-dial-keyboard-send-stall.md`: Dial DRAM after boot section added.

## Repeat runs (13:40-13:55 UTC, 5 rounds on 12_3_fixes)

40/40 pass, no flaky result: preview_no_wand, corn_example_preview, distribute_screens, tag_maker_screens,
Simulator pytest, DemoGames run.sh, companion tests, Dial test_fleet.

## Repeat runs after the error pop-up merge (14:21-14:27 UTC, 2 rounds, head bb0bf44e)
20/20 pass, now including the error pop-up test and the remote's off-device tests.
Readiness check: `docs_and_design/2026-12-demo/2026-12-04-demo-readiness.md`.

## Issue replies (14:30-15:30 UTC)
Cloud owns fixes for hardware issues in this hour; see the shared plan, "Issue handoff".

**ISSUES.md #1 — "Star Shake" refused at send (wand + display):**
- **Cause:** the chat was right. The Icon Display's station mode (`Stations/IconDisplay/lib/display_station.py`, also on `demo-12-2`) shows `"show"` and `"dance"` messages with no display file. The app's send check (`ChatBroadcast/js/upload.js`, `gameFilesProblems`) didn't know that and refused the game.
- **Fix:** app-side only. **Merged into 12_3_fixes as `6a65f3e1`** (`pd-hw-1`, `ae473b0`). Send check, preview, corn example and distribute browser tests pass.
- **Files to copy to devices:** none. Reload ChatBroadcast in Chrome after the merge.
- **Re-test:** the same prompt ("When a kid shakes their wand, show a star on the big display"). Send passes, and a real Icon Display with no game shows the star on a shake.
- **Not fixed (after the demo):** the simulator's display has no station mode, so it stays on its green square in preview. On hardware, judge by the real display.
- **The leftover toast** in the page is cosmetic: after the demo.

**User requests (14:38 UTC), not from ISSUES.md:**
- **Icon Display breathing idle + wand-style tap feedback:** **merged into 12_3_fixes as `fbdec665`** (`pd-hw-2`, `a28a843` + `3ab227f`). Display tests 7/7, Simulator 99/99, DemoGames pass.
  - **What changed:**
    - The idle green square fades to off and back, about 4 s per cycle.
    - On a tap: a growing ring while reading, then a short flash (read OK) or a red X for 0.3 s (read failed).
    - A card left on the reader reacts once only.
    - The claim check, amber "?", not-installed signal and station mode are unchanged.
    - v1 and v2 share the reader code. It already supported feedback; the idle loop just didn't ask for it. No reader change.
  - **Copy to the v2 display:** `Bag3/Code/Stations/IconDisplay/main.py` and `lib/idle_fx.py` (new).
  - **Re-test:**
    1. Idle fade is smooth and doesn't stall during reads.
    2. Tap a known tag → ring then flash.
    3. Tap a blank or unknown tag → red X (an unknown command also shows the amber "?").
    4. Leave a card on the reader → no repeat.
    5. Tap a claim tag → the green check.
    6. A wand "show" still displays.
- **Claim signal:**
  - wand: already shows a green check and beeps (no change);
  - Icon Display: already shows a green check;
  - companions: **merged into 12_3_fixes as `f9b851fa`** (`pd-hw-3`, `569a828`). All status lights go solid green for ~600 ms when `splat_join` sets a new class, then status resumes. There's no check shape, because companions have 1-3 LEDs. Companion tests 161/161 ok; DemoGames pass.
    - **Copy to a bench companion:** `Bag3/Code/SplatCompanions/main.py` only.
    - **Re-test:** join the companion from a wand of a new class → a green blink, then the ID code. The same wand again → no blink.
- **Demo devices:** not flashed with these unless the user says so. Hardware agent: when merged, test on the v2 display and one bench companion only.

**ISSUES.md #2 — "Frog Splat" name refused at send:** in progress on `pd-hw-4`. The Send dialog will pre-fill a name that passes (e.g. "Frog Splat Game"), and the chat is told not to end titles in "Splat". The reserved-suffix rule stays. App only; no device files.

**ISSUES.md #3 — "Start on 1" restarts a game the pull already started:** after the demo. Workaround: after "Send to devices", don't press Start if the devices already show the game.

**ISSUES.md #4 — Color Match idle screens differ (sim vs hardware):** **not a bug; closed.** Thanks for the files. The wand file picks one of four shapes at random at start, so a yellow star on hardware and a blue circle in the sim are both correct. The Splat file starts on `pad.waiting("turnwhite")`, so white waiting on hardware is correct. Whether the sim draws that first white wait (rather than a cyan dot) is a sim-only question for after the demo. Color Match isn't a demo piece. No re-test needed.

**ISSUES.md #5 — reload loses the unlock and the Dial link:** **merged into 12_3_fixes as `fcbf54ce`** (`pd-hw-5`, `8b19ee1`). App only; no device files. Browser tests pass: reload test 4/4, send checks, preview, corn, distribute, tag maker.
- **What changed:**
  - The unlock code is kept for the tab (sessionStorage); a new tab still asks.
  - After a reload, the app tries the last Box/Dial port once, with no prompt, then runs the usual identify.
- **Re-test (needs a real Dial in Chrome):**
  1. Unlock, then connect the Dial.
  2. Press reload. The page skips the magic code and, within a few seconds, shows the Dial connected.
  3. Close the tab and open a new one: the magic code is asked again.
- **Caveat:** the reopen matches by USB ids. If a wand on the same USB ids was also granted and plugged in, the identify step may land on the wrong device. In that case press Connect.

**ISSUES.md #6 — display-only game invisible on the Dial (`unknown_slug`):** **confirmed by the code; fix after the demo.**
- **Cause:** `BDialFirmware/bdial_server.py` `_boot_scan_games` skips every `*_icon.py` / `*_splat.py` file by design (they are staged for other devices), so a game with no wand file never enters `index.json`, and `do_fleet_distribute` refuses it.
- **Not a demo piece:** tomorrow's six pieces don't send a display-only game through the Dial.
- **Fix options (after the demo, needs the user's pick):** the Dial lists a slug whose only file is `_icon.py`; or the app/chat always writes a tiny wand file. Either touches the Dial firmware or the send path; no change today.
- **Workaround:** give the game a wand part (even "show the icon on the display when shaken"), or copy the display file by USB.

**ISSUES.md #7 — first distribute failed with `ESP_ERR_ESPNOW_NO_MEM`:** **new; fix after the demo unless the user asks for it today.**
- **Cause (from the code):** `BDialFirmware/code_link.py` `_send` makes one `enow.send` and returns False on any OSError. `NO_MEM` means the ESP-NOW send queue was full (the Dial was also sending heartbeats to 11 devices); one short wait and a second try would likely have gone through.
- **Likely fix:** in `_send`, on `ESP_ERR_ESPNOW_NO_MEM` only, sleep ~20 ms and retry once. It's a Dial firmware change, and the Dial isn't in tomorrow's demo, so it waits.
- **Workaround:** if the dialog says Failed, send again (that worked here).
- Added to the cloud follow-up list; the known-issue note will be written with the fix.
