# Joint plan hardware run: results

Staging commit under test: `joint-claim-splat` @ `2c02b513`. Results branch: `joint-hw-run`.
Controllers: A = Dial on /dev/cu.usbmodem3101 (old host_id 5094 from boot log), B = Box on /dev/cu.usbmodem101 (user mapping, 2026-12-02).

## Phase 0 (no devices), 2026-12-02
| # | Result | Notes |
|---|---|---|
| 0.1 | PASS | Commit recorded; branch and folder made. |
| 0.2 | PASS | All exit 0, 0 failures. Raw output: `logs/phase0-baseline.log`. |
| 0.3 | WAITING | `python3 -m http.server 8000` was refused by this session's permission check; the user needs to start it. |
| 0.4 | PASS | `games/`: splatping(+_splat), splatsoak(+_splat), `playersmin.py` (PLAYERS_MIN = 2), 6 × 20-character slugs `longslugsizetestgam1..6`. All py_compile clean. |
| 0.5 | PASS | `drive.py` (two-controller driver from multi.py, commands on stdin), `check.py` (status_report table). Not yet run against hardware. `check.py` size is the forwarded serial line, which is a bit larger than the device's own reply (an upper bound on the 240-byte rule). |

### 0.2 baseline
| Suite | Exit | Passed | Failed |
|---|---|---|---|
| tools/devtests/test_joint_wand.py | 0 | 67 | 0 |
| tools/devtests/test_joint_display.py | 0 | 17 | 0 |
| tools/devtests/test_status_timing.py | 0 | 9 | 0 |
| SplatCompanions/tests/test_companion.py | 0 | 78 (expected 78) | 0 |
| pytest Simulator/tests | 0 | 90 (expected 90) | 0 |
| ChatBroadcast distribute_test.mjs | 0 | 25 | 0 |
| ChatBroadcast splat_game_check_test.mjs | 0 | 20 | 0 |
| ChatBroadcast hardware_pills_test.mjs | 0 | 5 | 0 |
| ChatBroadcast chat_request_test.mjs | 0 | 21 | 0 |

## Phase 1
| # | Result | Notes |
|---|---|---|
| 1.1 | DONE | User: Dial = A on 3101, Box = B on 101. |
| 1.2 | PASS | **UIFlow2 v1.27.0 on both controllers: the v1.28.0 rule does not apply** (oversight, via the user: that rule is for the XIAO boards only). A: 3 staging files + 11 test games copied to `/flash/games/`, reset. B: `bbox_server.py`, `code_sender.py`, `fleet.py` copied (on-device sizes match the repo: 49822/14134/8587), reset. The first B copy was interrupted by the user and then re-run in full. After boot, both answer `identify`: **A host_id `5094`**, **B host_id `cd64`**, both version 0.1.0. `games.list` on A lists 12 games, all 11 test games among them. `stats.get` baselines are in `logs/1.2-identify-games-stats.jsonl` (A since=86790, B since=84083). No out-of-memory text in any captured output, but the boot itself was not captured; radio bring-up is first exercised at 3.1. Note: A's identity has no `fleet` key and B's has `fleet: 1`; ChatBroadcast only uses that key to flag old Boxes (`app.js:3046`), so no effect. |

Deploy note (Dial): `mpremote reset` returns before the board drops off USB (gone at 1.4 s, back at 4.1 s). A copy sent straight after fails with `Device not configured`; one sent 5 s later finds the program running and fails with `could not enter raw repl`. Waiting for the port to vanish and reappear, then copying at once, worked.
| 1.3 | PASS | You reported both tags read back as expected: A `claim@5094`, B `claim@cd64`. |
| 1.4 | PASS | No process holds 3101 or 101 (`lsof` empty, no agent scripts running). |
| 1.5 | FAIL (plan expectation) | Both tabs connected first try (Claude in Chrome; ports picked by the user). Console: tab 1 = A `5094` (Dial), tab 2 = B `cd64` (Box). A's library lists all 12 games, but `splatping` shows **no Splat pill**, even with the row expanded. The controller library has no pill code; pills are drawn only on My games / Example cards and the send screen (`hardware.js` `deviceNeeds`/`requirementPills`). Likely a plan expectation, not a firmware fault. |
| 1.6 (scan) | PASS after a user action | A: scan, "No devices found", no error. B: "Scan failed." twice. The user reported the Box was still on its **Read card** screen from 1.3; after they returned it to home, the scan worked ("No devices found"). The firmware refuses fleet commands while NFC holds the radio (`_fleet_ready` → `not_serving`), and the app can't leave card mode. New known issue: `known_issues/2026-12-02-controller-card-mode-blocks-app.md`. |
| 1.6 (replug) | PASS | The user unplugged and replugged both controllers. Both tabs reconnected by themselves. Console: A `link state waiting → live` at 18:59:41; B `tryAutoReconnect` attempt 1 found no port yet, attempt 2 reopened it, live at 18:59:42. The user had switched on two wands on **old firmware**. Rescan on each controller heard both: W-8570A0 (88 %) and W-8A8FD8 (86 %), "Not assigned (2)", **Needs update**, no error. Notes for 5.1: old unclaimed wands show **Find Me** and come **pre-ticked** for Send. |
| 1.7 | IN PROGRESS | Both tabs left connected (Claude in Chrome; the agent drives them, the user picks ports). |

## Phase 2
Port note: after the 1.6 replug the ports renamed. The Box is now on `/dev/cu.usbmodem1101` (held by B's Chrome tab) and port 3 (the device port) is `/dev/cu.usbmodem101`. Dial A is still on 3101.

| # | Result | Notes |
|---|---|---|
| 2.2 (W1) | STOPPED (waiting) | The wand on 101 (ESP32-C6) runs **MicroPython v1.27.0** (`v1.27.0 on 2025-12-09`), not v1.28.0, which the plan requires for XIAO boards (`wand_main.mpy` built with mpy-cross 1.28). Nothing copied; wand reset back into its old program. Its filesystem holds many files the joint plan deleted (`lib/splat_host.py`, `lobby_game.py`, `pairing.py`, `splatpair.py`, `ble_splat.py`…), and the Flasher bundle doesn't remove them. Log: `logs/W1-2.2-precheck.log`. |

Flasher note (for later): `Live_Page/Flasher/manifests/wand.yml` lists `Bag2/Code/lib` + `Bag2/Code/Wand Module`, not Bag3. The Bag3 bundle is `Bag3/Code/Wand Module/flash_bundle/flash_manifest.json` (44 files, main.py hash matches).
| 2.2 (W1) | PASS | Oversight (via the user, joint-claim-splat 84cc8203): v1.27 is fine on wands/display (`.mpy` v6, bytecode only); stop only on v1.29+; leave old files. **W1 = W-8A8FD8** (MAC B4:3A:45:8A:8F:D8), MicroPython v1.27.0. Copied all 44 files from `flash_bundle/flash_manifest.json` in one resume call (`wand_copy_args.py`); `/boot_ok` removed by the user (a Claude Code safety check stops agent deletions). Boot log (`logs/W1-2.2-boot.log`): `ESPNow: active`, "Boot complete — all systems OK", identity `version 0.2.0`, no ImportError or ESP-NOW failure. Note: identity `games` still lists games the plan deleted, from leftover files in `/games` (ai_lesson_1/2, gait_detector, simonstomp…), as expected with old files kept. |
| 2.3 (W1) | PASS | You reported a check mark and beep after tapping tag A. The log shows `Claimed by controller 5094` (`logs/W1-2.3-claim.log`). |
| 2.4 (W1) | PASS | `/device.json` = `{"cls": "5094"}` before and after a reset (`logs/W1-2.4-persist.log`). |
| 2.5 (W1) | PASS | A's tab rescan: W-8A8FD8 under **Mine (1)**, with edit pencil and Find Me; the old W-8570A0 is under Not assigned / Needs update. UI note: W1's battery shows **104 %** (pill over 100). |
| 2.2 (W2) | WAITING | The wand plugged in as "second wand" was **W-8570A0** (MAC a0:f2:62:85:70:a0), the one kept on old firmware (W0). It runs MicroPython **v1.29.0**. Nothing copied; reset back into its program. Log: `logs/W2-2.2-precheck.log`. |

- 2.2 (W2, attempt 2): wand W-862EA8 (MAC a0f262862ea8) on 101 reports MicroPython v1.29.0. Stopped before any copy per the v1.29+ rule; wand untouched. Log: logs/W2b-2.2-precheck.log. Awaiting decision.
- 2.2 (W2) PASS: W-862EA8 (MAC a0f262862ea8) on **MicroPython v1.29.0** (allowed after backup per runbook 4a14d009). Backup of all 60 device files in backups/W-862EA8/. 44 manifest files copied (exit 0), /boot_ok removed by user, reset. Boot log: no "incompatible .mpy", no ImportError, ESPNow active, identity version 0.2.0. Logs: W2-2.2-deploy.log, W2-2.2-boot.log.
- 2.3 (W2) PASS: user tapped W-862EA8 on tag A (user did not describe check/beep this time); log shows `Claimed by controller 5094` at 241 s. Log: W2-2.3-claim.log.
- 2.4 (W2) PASS: /device.json `{"cls": "5094"}` before and after reset. Logs: W2-2.4-persist.log, W2-2.4-boot.log.
- 2.5 (W2) PASS: Dial A device picker lists W-862EA8 under Mine (96 %), with W-8A8FD8 also under Mine; W-8570A0 under Not assigned, "Needs update" (it is powered on; not plugged in). Picker closed without sending. Note: Escape did not close the picker; the X did.
- 2.2 (W3) PASS: W-8628FC (MAC a0f2628628fc) on MicroPython v1.28.0 (no backup needed). 44 manifest files copied (exit 0), /boot_ok removed by user, reset. Boot log: no ImportError, no incompatible .mpy, ESPNow active, identity version 0.2.0. Logs: W3-2.2-precheck/deploy/boot.log.
- 2.3 (W3) PASS: user tapped W-8628FC on tag B; log shows `Claimed by controller cd64` at 43 s. Log: W3-2.3-claim.log.
- 2.4 (W3) PASS: /device.json `{"cls": "cd64"}` before and after reset. Logs: W3-2.4-persist.log, W3-2.4-boot.log.
- 2.5 (W3) PASS: Box B device picker lists W-8628FC under Mine; W-862EA8 and W-8A8FD8 under Other controller ("Tap tag to claim"); Not assigned: W-8570A0, W-85D114 (an old-firmware wand switched on earlier, not part of the plan), D-861A5C (an Icon Display, Needs update). Picker closed without sending.
  - Observation: W-8628FC battery shows 6 % while on USB. Not investigated.
- 2.2 (D1) PASS: Icon Display D-861A5C (MAC b43a45861a5c) on MicroPython v1.27.0 (no backup needed). Device lib/hubtype.py, hubtype.txt and icon_matrix DATA_PIN (0) matched the repo before copying. Copied all 320 files from Live_Page/Flasher/manifests/icon_display.yml (Stations/IconDisplay minus .md and drafts/), exit 0; files not in the repo (old .bak games, slots.json) left in place. Boot log: no ImportError, ESPNow active, NFC reader ready at 0x28, hello version 1.0.0, "2 built-in, 9 pulled". Logs: D1-2.2-precheck/deploy/boot.log.
  - Observation: boot log reports "Flash free: 60 KB of 2048 KB" after the copy (icons went from 100 to 290 files).
  - Process note (user): next time, don't copy every file. Most icons are unchanged, so copy only the files that differ from the device (compare hashes or `git diff --name-only` against the deployed commit). The full copy here took several minutes.
- 2.3 (D1) PASS: user held tag A on the display's reader; log shows `Claimed by controller 5094` at 25 s. Log: D1-2.3-claim.log.
- 2.4 (D1) PASS: /device.json `{"cls": "5094"}` before and after reset. Logs: D1-2.4-persist.log, D1-2.4-boot.log.
- 2.5 (D1) PASS: Dial A device picker lists D-861A5C (Icon display, no longer "Needs update") under Mine with W-862EA8 and W-8A8FD8; W-8628FC under Other controller; W-8570A0 and W-85D114 under Not assigned. Picker closed without sending.
- 2.2 (S1): Splat companion S-80CC1C (MAC b43a4580cc1c) on MicroPython v1.27.0. Backup of its old files (40) in backups/S-80CC1C/. Copied 24 files per Live_Page/Flasher/manifests/splat_companion.yml (SplatCompanions minus .md and tests/), plus mkdir /lib, exit 0; old files (config.py, behaviors/, ...) left in place. Boot log: "Mini Splat Companion 0.2.0", ESPNow active, battery 95.6 %, first Splat found by name, `SplatLink: ready, Splat AB:42:00:00:5D:D0`, `Splat connected`. No errors logged. Logs: S1-2.2-precheck/deploy/boot.log.
  - **FAIL (companion step 2, Splat glow):** user reported the Splat paired but did not light up. Expected: Splat glows dim blue. The code calls `setLEDsON(GLOW)` with GLOW = (0, 12, 24) on connect (mini_splat.py:19, main.py:573); no "glow" warning in the log. Untested suspects: the glow is too dim to see (24/255 blue); the write lands before the link settles; v1.27 (runbook: suspect version first if Splat BLE misbehaves). Not yet asked: what the companion's own lights showed.
  - Superseded: the Splat-glow design above was replaced by S2.18 (ID code on the companion's lights and in 3 Splat segments, joint-claim-splat a894211c). Re-tested as companion step 2 below.

## Companion re-test on S2.18 (joint-claim-splat a894211c), 2026-12-02
`joint-claim-splat` merged into `joint-hw-run` (01ee0b94). Wands, Icon Display and controllers unchanged (staging 4a14d009).

| # | Result | Notes |
|---|---|---|
| S2.18 update | PASS | Changed device files since 4a14d009 (and since 6d166bf3), filtered by `splat_companion.yml` (no `.md`, no `tests/`): `main.py`, `mini_splat.py`, `jumpin.py`, `stubs.py`; all py_compile clean. The first copy came after the 2 s boot window and failed with `could not enter raw repl`; a copy straight after the reset worked. On-device sizes match the repo (21571/5042/2788/1511). MicroPython v1.27.0. Log: `logs/S1-S218-deploy.log`. |
| S2.18 boot | PASS (log) | `Mini Splat Companion 0.2.0`, ESPNow active, battery 4.19 V / 101 %, `Splat: pinned AB:42:00:00:5D:D0`, `Splat connected` at 9.5 s. No warnings or tracebacks. The Splat was already on, so no "Splat off" state was seen first. Log: `logs/S1-S218-boot.log`. |

Expected ID code for MAC b43a4580cc1c (message-format.md): b[-3]=0x80→8 PURPLE, b[-2]=0xcc→0 RED, (0x1c>>2)=7 BLUE → **purple, red, blue** (light 1 to 3). Not told to the user before they report.
Low-battery red blink: not exercised (battery 101 %).
Test games: `games/` refreshed from `SplatCompanions/tests/games/` (splatmap pair added; splatping_splat, splatsoak_splat updated). Not yet copied to Dial A: Chrome still holds its port.
| A games copy | PASS | Chrome released both controllers (user). A reset; port gone at 1.2 s, back at 2.5 s; copied `splatmap.py`, `splatmap_splat.py`, `splatping_splat.py`, `splatsoak_splat.py` to `/flash/games/` (sizes match: 634/2265/1435/5202); A reset. This ends the phase 1.7 connection soak (agent's choice, user OK) and restarts A: 2.10's `stats.get` on A must be compared from here. Log: `logs/A-splatgames-copy.log`. |
| Companion step 3 (Not assigned) | PASS (controller replies; app view in phase 5) | `fleet.scan` on A and B (driver `drive.py`, log `logs/S218-ctrl.jsonl`): both hear `B4:3A:45:80:CC:1C`, kind `splat_companion`, no `cls` → Not assigned, v 0.2.0, battery 100, 132 B. |

Notes from that scan (not companion failures):
- The companion reports `g: []`, though its identity lists built-in `jumpin`. Wands list their built-ins in `g`. If the app offers Start only for games in `g`, `jumpin` can't be started from the app. Question for oversight.
- Every device's reply arrived twice on each controller.
- Wand replies forwarded over serial are 251–260 B (W-862EA8 260, W-8628FC 254, W-8A8FD8 251); `check.py` flags over 240. This is the forwarded line, an upper bound on the device's own reply; to check in phase 3.1.
- W-8628FC reports battery 10 % (was 6 % on USB at 2.5).
- Correction: Icon Display D-861A5C WAS heard on every scan (cls 5094, v 0.2.0, 232 B, rssi about −69); the agent misread `check.py` output.
| Wand pick | PASS (ack) | User can't tell the wands apart; agent sent `fleet.start rainbow` from A to W-8A8FD8 to mark it: acked. |
| Companion antenna test | DONE: keep onboard | User asked (not sure a u.FL antenna is fitted). README "Antenna range test": same spot (on USB beside the controllers), `fleet.scan` from A and B every ~4 s. `rssi` is the companion's own reading of the polling controller, in its one broadcast reply (so A and B log the same value). **Onboard** (repo): −35/−34 and −51, median −35 (n=10). **External** (temporary copy of `lib/espnow_manager.py` with `EXTERNAL_ANTENNA = True`, scratch only, never committed): −62 on every reply (n=8). **Onboard again** (repo file restored, `EXTERNAL_ANTENNA = False` confirmed on the board): −47/−48. Control, wand W-8A8FD8: −37…−45 then −38…−42, so the room didn't change. External is 11–27 dB worse: most likely no antenna on the u.FL path. Kept onboard (repo default). Script `rssi.py`; logs `logs/S218-ctrl.jsonl`, `logs/S1-antenna-deploy.log`, `logs/S1-antenna-external-boot.log`. |

Positions (user, during the antenna test): controllers about 2 ft from the companion (on USB at the computer); Icon Display and the other wands about 10 ft out, not moved. The user moved rainbow wand W-8A8FD8 about 10 ft closer at some point (its rssi went from about −40 to −30 on the last scans); the companion did not move.
| Companion step 4 (claim by sticker tap) | PASS (claim, controller reply) / FAIL (red flash not seen) | User tapped W-8A8FD8 (running `rainbow`) on the Splat's tag; the user read the tag text as "splat-ab4200" (the start of it). User: the wand blinked for the read, then **no response from the companion**. Companion log 181.1 s: `splat_join: 'rainbow' is not installed` + error JSON. That path calls `_flash(RED)` (main.py:426; 3 × 150 ms on / 100 ms off, under 1 s). Scan from A afterwards: companion `cls` = `5094` (Mine on A). Log: `logs/S1-S218-run.log`, `logs/S218-ctrl.jsonl`. Open: has the user seen the companion's lights show anything at all yet (ID code)? |
| W-8A8FD8 game after tap | UNCLEAR | `r` = `rainbow` before the tap; `r` = none on the next scan after it. Plan 4.3 expects the wand's game to carry on after a sticker tap. Not known whether `rainbow` ends by itself or the user stopped it. |
| Box B dropped off USB | FINDING | B's port (`/dev/cu.usbmodem1101`) went away at 1796262446 (about 60 s after the tap) and has not come back: `read failed: [Errno 6] Device not configured`, port missing from `/dev`. Driver crashed on the next write; restarted on A only (`logs/S218-ctrl-stdout.log`, `logs/S218-ctrl-stdout2.log`). **Explained: the user unplugged the Box to read the Splat tag with it.** Not a fault. |
| Companion lights (idle, paired) | PASS (user) | User (AskUserQuestion): companion's 3 lights show **3 colours, breathing**; the Splat is lit in **3 colour parts**. Colours not yet named (expected purple, red, blue). So the lights work; the red "not installed" flash at the tap was not seen (still FAIL as seen; under 1 s). |
| W-8A8FD8 game after tap | EXPLAINED | The user turned the wand off after the tap: the rainbow hid whether the tap worked. Not a firmware result; plan 4.3 re-tests it. |
| Companion step 5 (Find Me, idle) | sent | `fleet.find` from A acked at 1796262834; companion log 633.2 s `Find Me`. Waiting for what the user saw. |
| Companion ID code colours | PASS (user) | User: lights 1–3 are **purple, red, blue**, as computed from the MAC. |
| Companion step 5 (Find Me, idle) | PASS (partial, user) | User: companion lights blinked (pattern not noted); the Splat played the duck sound. Not checked: ~5 s bright ID code, Splat showing the code. In-game Find Me still to do. |
| User request (for oversight) | NOTE | **No animal sounds in testing.** The user asks for a pleasant, non-animal sound for Find Me (duck now, `main.py` `_find_me`) and for test games (`jumpin` built-in, `splatping` cow, `splatsoak` animal sound every 20 s). The agent edits no firmware: companion step 7 (`jumpin`) skipped at the user's request; controller start is tested with a downloaded game instead. The agent will add note-only bench copies of splatping/splatsoak on joint-hw-run. |
| Notes instead of animal sounds | DONE (code), not yet heard | User allowed firmware edits ("You can edit the firmware"). Commit eff2acb5 on joint-hw-run: Find Me plays a C-E-G-high C chime then note off (`main.py` `FIND_NOTES`); `jumpin` plays a random note while held, note off on release; `splatping_splat` high C on press; `splatsoak_splat` a note every 20 s. Uses the private `SplatAPI._note_off()` (no public note-off; `splat_api.py` left identical to the wand copy). `test_companion.py`: 104 ok, 0 failed (3 checks updated from `playSound` to `noteOn`). README and test sheets updated. Deployed: companion `main.py` 21871 + `jumpin.py` 2878 (`logs/S1-notes-deploy.log`; boot clean, Splat relinked, `logs/S1-notes-run.log`); Dial A `/flash/games/` `splatping_splat.py` 1469 + `splatsoak_splat.py` 5252, A reset (`logs/A-notes-copy.log`). **For oversight:** a firmware change made in the hardware run, owned by S2. |
| Companion step 4 (headings) | PASS (controller replies) | Box back on USB. Scan after the companion restart: A sees `cls 5094` → Mine; B sees `cls 5094` → Other controller. The claim survived the reset. |
| Find Me chime (notes) | FAIL (user) | Find Me sent at companion 63.4 s (`logs/S1-notes-run.log`). User: a **loud, long tone, "like a fog horn"**, that kept going; "so much worse than quacking". The agent started `jumpin` (102.5 s; its start calls `unit.off()` = note off + allTasksOff + allLEDsOff), then reset the companion. The tone stopped after one of those; which one is not known (the user's messages arrived late). So on hardware the Find Me note off (`_note_off` after the 4th note, main.py `_find_me`) did not stop the note. Volume: notes use velocity 127 (max), sounds use volume 255 (max). Bag2's stop also sent `soundOff` (ble_splat.py `SOUND_OFF`), which the Bag3 `off()` does not send. Notes must not go to hardware again until stopping them is proven. |
| Cat sound only | DONE (code) | User's pick: the **cat** sound. Commit e81b6b8f reverts the note chime: Find Me, `jumpin`, `splatping_splat` and `splatsoak_splat` use only `cat`; `splatsoak` no longer plays a note on a press. No `.note(` call is left in the companion's `main.py`, `jumpin.py` or test games. `test_companion.py`: 103 ok. Companion deployed (`main.py` 21632, `jumpin.py` 2758; `logs/S1-cat-deploy.log`). |
| **User rule (for oversight)** | RULE | **Every Splat note command must be followed by a note off within 1 second. No Splat sound may last longer than 1 s** ("a sound longer than a second is just painful"). Saved to the repo memory (`.claude/memory/feedback_splat_note_off_1s.md`, git-ignored, local only). |
| Dial A copy of cat games | FAIL (Dial silent) | Two tries: `mpremote` gave `could not enter raw repl` on the copy; on the second try `reset` also failed (port never dropped). No process holds the port. A direct `identify` write gets no reply and no heartbeat; Ctrl-B/Ctrl-C get no output. The Dial's `splatping_splat.py`/`splatsoak_splat.py` are the note versions (1469/5252) until this copy succeeds: don't run them. Log: `logs/A-cat-copy.log`. |
| Dial A recovery + cat games | PASS | User: the Dial showed a **plain white screen** (left stuck by the failed `mpremote` tries) and replugged it. Copy straight after the fresh boot worked: `splatping_splat.py` 1437, `splatsoak_splat.py` 5053 (cat versions). Reset; `identify` answers (host_id 5094), heartbeats resume. Log: `logs/A-cat-copy.log`. |
