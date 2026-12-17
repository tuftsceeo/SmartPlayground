# Bag3 device version log

Which commit each physical Bag3 device was last flashed with. One section per device type; one row
per device, keyed by MAC address.

## How to keep it

- After flashing a device, update its row, or add one. Don't add a second row for the same MAC.
- `Commit` is the commit the files were copied from. Note any local change on top of it in `Config`.
- `Boot log` and `Rainbow` record what the serial output showed, not what anyone saw on the device.
- A new device type gets its own `##` section.

## Wands

Source: `Wand Module/` on `origin/demo-12-2`, copied from `flash_bundle/flash_manifest.json`.

`lib/hubtype.py` `"wand"` block, by config:

| Config | `has_power_led` | `diffuser` | Hardware | Local change on the commit |
|---|---|---|---|---|
| old | `False` | `white` | no power LED (includes the "middle" model) | yes |
| new | `True` | `white` | has power LED | yes |
| repo | `True` | `black` | newest clear PETG wands (black diffuser, power LED); as committed | no |

Picking the config from how a wand is described:

- "petg", "clear", "transparent" or "black": **repo** config (black diffuser).
- White, no power LED ("old" or "middle"): **old** config.
- White, with power LED: **new** config.

| MAC | Commit | Config | Flashed | Boot log | Rainbow | Notes |
|---|---|---|---|---|---|---|
| `B4:3A:45:80:A1:C4` | `de3404fe` | old | 2026-12-03 | all OK | shown | Backed up before flashing: `wand_backups/2026-12-03_old_wand_B43A4580A1C4/` |
| `B4:3A:45:8A:96:94` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old |
| `B4:3A:45:80:A7:CC` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old |
| `B4:3A:45:8A:95:AC` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old ; 2026-12-04: `cooking.py` (was = `de3404fe`) and new `lib/narrator_link.py` from `a67a5c17` (narrator 14:C1:9F:D4:CD:64), SHA-256 match; boot log ESP-NOW active, boot complete; 2026-12-16: converted to a Splat companion, see that section |
| `B4:3A:45:8A:B2:24` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:8A:BB:84` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:80:AF:20` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:80:AB:20` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:8A:97:58` | `de3404fe` | old | 2026-12-03 | all OK | shown | hw_bench 2026-12-04 (`tools/devtests/hw_bench/REPORT.md`, read-only): files = `de3404fe` except `lib/hubtype.py`; 50/50 reset boots, one NFC Bad ACK self-reset; 2026-12-04 Find Me test: `/wand_main.mpy` replaced with `12_3_fixes` (`abe4618e…`), backup in `hw_bench/logs/backup_wand101/`, **not restored yet** |
| `B4:3A:45:80:C3:E8` | `12_3_fixes` wand bundle | ? | 2026-12-04 | Boot complete + identity, current games list, no traceback | — | Was never updated: old "PlaygroundV5" firmware that ignores Ctrl-C, shown in the app as "Needs update". You stopped it with Thonny; all 44 manifest files copied and hash-checked; 15 old non-manifest files left (`lib/wand.py`, `lib/program_runtime.py`, …). Logs `hw_bench/logs/c3e8_*` |
| `A0:85:E3:DF:C3:4C` | `de3404fe` | old | 2026-12-03 | all OK | shown | Old/new type not confirmed by the team |
| `B4:3A:45:8A:36:F4` | `de3404fe` | old | 2026-12-03 | not captured after config change | not confirmed | "Middle" model (new shape, no power LED). Earlier boot: NFC `ENODEV`. **Check NFC** |
| `B4:3A:45:8A:36:F4` | `de3404fe` + TEMPORARY TEST-ONLY no-NFC stub (2026-12-05 send-hang bench), not field firmware | old | 2026-12-05 | NFC `[FAIL]` ENODEV, then `NFC: TEMPORARY TEST STUB` line and identity; fleet.scan lists it (`hw_bench/logs/2026-12-05-send-hang/p1_boot_101.txt`, `p1_scan.jsonl`) | not confirmed | Flashed: `wand_main.mpy` (stub build, sha256 7fede798…) + `lib/nfc_stub_TEMP.py` (46aa8654…). PN532 not responding (ENODEV). Backup of the de3404fe `wand_main.mpy` (2593fece…) in `hw_bench/logs/2026-12-05-send-hang/backup_B43A458A36F4/`. To restore: copy it back and delete `/lib/nfc_stub_TEMP.py`; without the stub this wand stops at NFC on boot |
| `B4:3A:45:8A:36:F4` | `4b05c006` (`September_2026`) | old (kept on the wand) | 2026-12-08 | NFC `ENODEV`, traceback | not checked | "Middle" model (new shape, no power LED). 4 files copied; all manifest files except `lib/hubtype.py` match. NFC also failed on 2026-12-03. **Check NFC** |
| `A0:85:E3:DF:ED:84` | `de3404fe` | old | 2026-12-03 | light sensor `ENODEV` (brightness x1.00); NFC ready | shown | **Check light sensor** |
| `B4:3A:45:8A:9F:84` | `de3404fe` | old | 2026-12-03 | light sensor and NFC both `ENODEV` | not started (NFC init failed) | **Check I2C wiring/power** |
| `A0:F2:62:86:DF:E4` | `de3404fe` | new | 2026-12-03 | all OK | shown | Later described as an old wand on that port; **confirm whether it has a power LED** |
| `A0:F2:62:86:2E:A8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:81:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:D6:14` | `de3404fe` | new | 2026-12-03 | not confirmed (log has ROM lines only) | shown |  |
| `B4:3A:45:8A:8F:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown | hw_bench 2026-12-04 (`tools/devtests/hw_bench/REPORT.md`, read-only): files = `de3404fe` except `lib/hubtype.py`; 23 old extra files (Splat host/lobby libs, `games/`); 49/50 reset boots (1 failed `mpremote reset`), one NFC Bad ACK self-reset |
| `B4:3A:45:80:A6:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:D1:14` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:70:A0` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:86:E5:80` | `de3404fe` | repo | 2026-12-03 | all OK | shown | Has the repo config (black diffuser): correct if it is a clear PETG wand, otherwise needs the new config. **Confirm** |
| `B4:3A:45:8A:B5:34` | `4b05c006` | repo (as deployed; hardware type not confirmed) | 2026-12-08 | not captured | not confirmed | `deploy.py` after `main.py` deleted by hand |
| `A0:F2:62:86:23:E4` | `4b05c006` (`September_2026`) | repo (as found on the wand) | 2026-12-08 | all OK | not checked | 18 files copied; all 44 manifest files match. Raw REPL only answered after an unplug/replug |
| `A0:F2:62:86:BE:74` | `4b05c006` (`September_2026`) | repo (as found on the wand) | 2026-12-08 | all OK | not checked | 18 files copied; all 44 manifest files match. Raw REPL only answered after an unplug/replug |
| `A0:F2:62:87:AF:74` | `4b05c006` (`September_2026`) | repo (as found on the wand) | 2026-12-08 | all OK | shown | 18 files copied; all 44 manifest files match. First rainbow start hit NFC `Bad ACK`; second start worked; 2026-12-16: wiped (no backup, user decision) and converted to a Splat companion, see that section |
| `A0:F2:62:87:B4:30` | `4b05c006` (`September_2026`) | repo (as found on the wand) | 2026-12-08 | all OK | shown | 9 files copied; all 44 manifest files match. Thonny was used on it before flashing |
| `A0:F2:62:87:92:CC` | `4b05c006` (`September_2026`) | repo (as found on the wand) | 2026-12-08 | all OK | shown | 9 files copied; all 44 manifest files match.  |

## E-ink remotes

M5Paper, `hubtype.txt` = `paper_remote`. Source: `TeacherTools/M5Paper Remote/` on
`origin/demo-12-2`, copied to `/flash` (`.py` files, `hubtype.txt`, `assets/*.png`). No local changes.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `5C:01:3B:0D:B9:9C` | `1e310156` (`origin/splat-piano-builtin`) | 2026-12-03 | 2: `config.py` `game_tags.py` (sizes match after copy) | ESP-NOW active, no traceback; Stop tap logged, no error. User saw Splat Piano in list | Kept `settings.json`; no `remote_games.json` on device |
| `5C:01:3B:0D:BE:94` | `1e310156` (`origin/splat-piano-builtin`) | 2026-12-03 | 2: `config.py` `game_tags.py` (sizes match after copy) | ESP-NOW active, no traceback; Stop tap logged, no error. User saw Splat Piano in list | Kept `settings.json`; no `remote_games.json` on device |

## Broadcast Boxes

StickS3. Source: `TeacherTools/BroadcastBox/BBoxFirmware/` on `origin/demo-12-2`, the `BOX_FILES`
list in its `manifest.js`, copied to `/flash`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `14:C1:9F:D5:51:C0` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bbox_server.py` | Identity, heartbeats after reset | All 12 custom games removed 2026-12-03 |
| `14:C1:9F:D4:CD:64` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bbox_server.py` | Heartbeats for 25 s | All custom games removed 2026-12-03 (10 files) ; **no longer a Box: re-flashed as a StickS3 Narrator 2026-12-04, see below** |
| `14:C1:9F:D4:CD:64` | `origin/fix-dial-mpy` (2be800c0) | 2026-12-06 | 14 modules as `.mpy` (`mpy/*.mpy`) + `main.py`, each matching `/flash/<name>.py` deleted; source changed for 1: `bbox_server` (was b9cc4222) | Listing: no `.py` left for any installed `.mpy`; all `.mpy` + `main.py` match sp-mpy by sha256 (`hw_bench/logs/2026-12-05-send-hang/MP_box_post_listing.txt`); after a user replug, heartbeat `up` 10184 | **Bench test of fix-dial-mpy, not field firmware.** Was carrying narrator code (`narrator_ui.py`, `phrases.py` left on `/flash`); not backed up (on another branch, per user). Installed with the README chain minus its final `reset`; JSON-link hard reboots only. Test games `glow_shake`, `tap_color`, `tilt_rainbow` copied to `/flash/games/` in the same call. 2026-12-06 MPY_BROWSER Part 1b |

## StickS3 Narrators

StickS3 (UIFlow2, MicroPython 1.27.0). Source: `TeacherTools/StickS3Narrator/` on `origin/pd-narrator`.
`main.py`, `boot.py`, `phrases.py`, `narrator_ui.py`, `espnow_manager.py`, `game_tags.py` to `/flash/`,
`assets/speech/*.wav` to `/flash/assets/speech/`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `14:C1:9F:D4:CD:64` | `f675c6d1` | 2026-12-04 | 26 (6 `.py` + 20 `.wav`), all SHA-256 match after copy | **Crash ~1.4 s after the countdown:** `phrases.py` line 139 `tag_for_raw_bytes`: `TypeError: can't convert str to int`, then REPL. No ESP-NOW-up line before it. User saw the same TypeError on the screen | Was Broadcast Box `de3404fe`; old Box files (`bbox_server.py` etc.) left on `/flash`. Not usable until fixed |
| `14:C1:9F:D4:CD:64` | `a67a5c17` | 2026-12-04 | 16: `main.py` `phrases.py` + 14 `ing_*`/`recipe_*` `.wav`, all SHA-256 match | Countdown, `[WARN] no spoken label for tags: goalrace, splatecho`, no traceback in 330 s; USB dropped at 340 s | Paired by `narrator_link.py` on wand `B4:3A:45:8A:95:AC`. Cooking tests T1–T5 not yet reported |

## Broadcast Dials

M5 Dial. Source: `TeacherTools/BroadcastDial/BDialFirmware/` on `origin/demo-12-2`, the
`DIAL_FILES` list in its `manifest.js`, copied to `/flash`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `3C:DC:75:EE:50:94` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bdial_server.py` | Identity (PN532), 0 games, heartbeats for 25 s | All custom games removed first (storage was full, copy had failed). `/flash/tools/` still on device. hw_bench 2026-12-04 (`tools/devtests/hw_bench/REPORT.md`, read-only): every DIAL_FILES entry = `dbb274ea`; 20/20 reset boots; main DRAM 2236 B free after boot (min 216); 2026-12-04: `bdial_server.py` replaced with `12_3_fixes` (card.exit, sha `05379f21…`), backup in `hw_bench/logs/backup_dial/`; after: 2228 B free (largest 1536, min 212); tag-writing screen exit **passed** with the app |
| `10:51:DB:56:00:4C` | `origin/September_2026` (915e92de) | 2026-12-05 | 4: `fleet.py` (c343ce77) `bdial_server.py` (05379f21) `builtin_games.py` (ac631536) `tag_cmds.py` (52d0af05) | Identity (nfc_kind click), 11 games, heartbeats every 5 s (`hw_bench/logs/2026-12-05-send-hang/d1_boot.txt`) | Bench Dial, emulated-tag (NT3H2111 Click), not the demo Dial. Before: `fleet.py` = 72e5752d, `bdial_server.py` = 117aa431; backup in `hw_bench/logs/2026-12-05-send-hang/backup_dial_1051DB56004C/`. Other files left as found (`game_upload.py` = ed11e361, `station.py` = 01db1beb, UIFlow files, test games). After boot: main DRAM 1992 B free (largest 1536, min 216), vs 2228 on the demo Dial. 2026-12-05 send-hang bench |
| `10:51:DB:56:00:4C` | `origin/fix-sendhang-dial` (2216c9f6) | 2026-12-05 | 1: `code_sender.py` (7d456803, was 0ee253f9) | Re-hash on the Dial 7d456803; plain reset, first heartbeat 14:34:07 UTC (up 10 s) | **Bench retest of fix-sendhang-dial 2216c9f6, not field firmware.** Everything else as in the row above (`game_upload.py`, `station.py` older than September_2026). Backup of the replaced files in `hw_bench/logs/2026-12-05-send-hang/backup_dial_1051DB56004C_sept/`. 2026-12-05 send-hang retest R4 |
| `10:51:DB:56:00:4C` | `origin/fix-dial-mpy` (2be800c0) | 2026-12-06 | 23 modules as `.mpy` (`mpy/*.mpy`), each matching `/flash/<name>.py` deleted; source changed for 3: `code_sender`, `game_upload`, `station` | Listing: no `.py` left for any installed `.mpy`; all 23 `.mpy` + `main.py`, `kb_rings.json`, `kb_letters.bin` match sp-mpy by sha256 (`hw_bench/logs/2026-12-05-send-hang/MP_dial_post_listing.txt`); first heartbeat after a replug `up` 9090 | **Bench test of fix-dial-mpy, not field firmware.** Installed with the README chain minus its final `reset`; restarted by a user replug, then JSON-link hard reboots only. `boot.py`, `main.py` unchanged. Backup of the 23 replaced `.py` kept outside the repo. Test games `glow_shake`, `tap_color`, `tilt_rainbow` uploaded over the JSON link (`hw_bench/logs/2026-12-05-send-hang/fixtures/`). 2026-12-06 MPY_BROWSER run |

2026-12-16, Dial on port 3101 (MAC not read): `bdial_server.py` replaced with uncommitted changes on
`midDecember-additions` (base `b29bcf2f`) that list icon/splat-only games in the menu. `games.list`
afterwards includes `colorpals`, `color_pals`, `tilt_and_vote`, `tilt_and_vote2` (0 bytes: no wand file).

## Splat companions

XIAO ESP32-C6, hub type `splat_mini`. Source: `SplatCompanions/` on `origin/splat-piano-builtin`.
`main.py`, `jumpin.py`, `stubs.py`, `mini_splat.py`, `splat_piano.py` copied to `/`, `lib/*.py` to `/lib`.
`hubtype.txt` and `games/` left as found.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `98:A3:16:8F:E6:28` | `a1dfd703` | 2026-12-04 | main.py (full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano, Splat AB:42:00:00:20:60 linked at 11.4 s (71:7E at 1e310156) | Old extras on device (lego_ble.py, program_cards.py, behaviors/ …); 30959d32: splat_piano.py only (main.py = 6a60dbf1), hashes checked, boot capture interrupted; /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); Experiment (write with response, 100 ms pacing, PIANO logging) rolled back 2026-12-04: stock a1dfd703 lib/ble_splat.py, lib/splat_link.py, splat_piano.py restored, hashes checked ; then uncommitted splat_piano.py with fixed 1 s note per press (sha256 f5064799c48eccab); then 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:86:1C:8C` | `a1dfd703` | 2026-12-04 | main.py (full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano, Splat AB:42:00:00:88:ED linked at 12.1 s | Same extras as above, plus splat_volume.txt; 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); Experiment (write with response, 100 ms pacing, PIANO logging) rolled back 2026-12-04: stock a1dfd703 lib/ble_splat.py, lib/splat_link.py, splat_piano.py restored, hashes checked ; then uncommitted splat_piano.py with fixed 1 s note per press (sha256 f5064799c48eccab); then 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `98:A3:16:8F:E6:D4` | `a1dfd703` | 2026-12-04 | main.py (full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano, Splat AB:42:00:00:6D:27 linked at 10.3 s (7C:34 at 1e310156) | Bag2 leftovers on device (boot_bag2.py, games_bag2/, hubname, utilities/); 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); 2026-12-04: splat_piano.py with fixed 1 s note per press (uncommitted, sha256 f5064799c48eccab); then 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:80:CC:1C` | `a1dfd703` | 2026-12-04 | main.py (full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano/splatmap, Splat AB:42:00:00:64:2A linked at 12.8 s | Batch 2; 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); 2026-12-04: splat_piano.py with 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:80:C0:20` | `a1dfd703` | 2026-12-04 | main.py (24 full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano, Splat AB:42:00:00:20:60 linked at 11.2 s; at 6a60dbf1: Splat AB:42:00:00:7C:34 linked at 11.3 s | Batch 2; 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); 2026-12-04: splat_piano.py with fixed 1 s note per press (uncommitted, sha256 f5064799c48eccab); then 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:80:33:A4` | `a1dfd703` | 2026-12-04 | main.py (full set at 1e310156 earlier) | 0.2.0 identity, games jumpin/splat_piano, Splat AB:42:00:00:71:7E linked at 11.6 s (at 1e310156: clash on 20:60, then 6D:27) | Batch 2; first clash is the known pairing issue (known_issues/2026-12-04-splat-pairing-and-sleep.md); 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; a1dfd703: splat_piano.py only (main.py = 6a60dbf1); Experiment (write with response, 100 ms pacing, PIANO logging) rolled back 2026-12-04: stock a1dfd703 lib/ble_splat.py, lib/splat_link.py, splat_piano.py restored, hashes checked ; then uncommitted splat_piano.py with fixed 1 s note per press (sha256 f5064799c48eccab); then 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:80:AA:10` | `a1dfd703` | 2026-12-04 | 24 (full set) | 0.2.0 identity; games jumpin, splat_piano, splat_piano | Batch 3; no Splat found by 30 s ("Waiting: Splat link", no SplatHub line); after one reset with free Splats awake: Splat AB:42:00:00:89:29 linked at 10.1 s; 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; 86926c8e: splat_piano.py only (main.py = 6a60dbf1); a1dfd703: splat_piano.py only (main.py = 6a60dbf1); 2026-12-04: splat_piano.py with 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `E4:B3:23:AD:96:5C` | `a1dfd703` | 2026-12-04 | 24 (full set) | 0.2.0 identity; games jumpin, splat_piano, splat_piano | Batch 3; no Splat found by 30 s ("Waiting: Splat link", no SplatHub line); after one reset with free Splats awake: Splat AB:42:00:00:81:CD linked at 9.2 s; 30959d32: splat_piano.py only (main.py = 6a60dbf1), /games/splat_piano.py backed up to wand_backups/2026-12-04_companion_games/ and removed; 86926c8e: splat_piano.py only (main.py = 6a60dbf1); a1dfd703: splat_piano.py only (main.py = 6a60dbf1); 2026-12-04: splat_piano.py with 250 ms note per press (uncommitted, sha256 789076f86e537c5e) |
| `B4:3A:45:8A:96:94` | `b29bcf2f` (`midDecember-additions`) | 2026-12-16 | 25 (full set incl. splat_piano.py); MicroPython v1.28.0 already on board | 0.2.0 identity, games jumpin/splat_piano, ESP-NOW active, battery 4.05 V; no Splat linked within 25 s capture | Converted Bag2 wand hardware (bench only), port 101. Stock MicroPython `boot.py` left in place |
| `B4:3A:45:8A:9F:84` | `b29bcf2f` (`midDecember-additions`) | 2026-12-16 | 25 (full set incl. splat_piano.py); MicroPython v1.28.0 already on board | 0.2.0 identity, games jumpin/splat_piano, ESP-NOW active, battery 4.03 V (gauge reports 209.7%); no Splat linked within 25 s capture | Converted Bag2 wand hardware (bench only), port 101. Stock MicroPython `boot.py` left in place |
| `B4:3A:45:8A:95:AC` | `b29bcf2f` (`midDecember-additions`) | 2026-12-16 | 25 (full set incl. splat_piano.py); MicroPython v1.28.0 already on board | 0.2.0 identity, games jumpin/splat_piano, ESP-NOW active, battery 3.06 V / 0.0% (low); no Splat linked within 25 s capture | Converted from Bag3 wand (row in Wands; was paired with narrator 14:C1:9F:D4:CD:64), Bag2 wand hardware, bench only, port 101. Stock MicroPython `boot.py` left in place |
| `A0:F2:62:87:AF:74` | `b29bcf2f` (`midDecember-additions`) | 2026-12-16 | 25 (full set incl. splat_piano.py); MicroPython v1.28.0 already on board | 0.2.0 identity, games jumpin/splat_piano, ESP-NOW active, battery 3.98 V; no Splat linked within 25 s capture | Converted from Bag3 wand (row in Wands); all wand files, `/games`, `device.json` and wand `boot.py` deleted first; bench only, port 101. No `boot.py` |

## Icon displays

XIAO ESP32-C6, hub type `icon_display`. Source: `Stations/IconDisplay/` on `origin/12_3_fixes`.
Files sit at `/` and `/lib`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `A0:F2:62:FF:FE:86` | `5cff0e31` | 2026-12-04 | main.py, lib/idle_fx.py (new) | No Traceback in ~13 s; pn532 ready, "Boot complete -- all systems OK (4639 ms)", idle, 2 built-in / 8 pulled | boot.py, icon_store.py, lib nfc_detect/nfc_reader/pn532/shapes/chart16/draw16 and lib/hubtype.py already matched. ESP-NOW MAC in log: A0:F2:62:86:87:48. Old main.py in tools/devtests/hw_bench/logs/backup_icondisplay_a0f262fffe86/ |
| `8C:BF:EA:CB:BA:98` | `4b05c006` | 2026-12-16 | full deploy (`deploy.py --type icon`) | After an RTS reset: one Guru Meditation (Load access fault), then reboot to "NFC reader ready: pn532 ... sda=22 scl=23", "Boot complete -- all systems OK (2901 ms)" | ESP-NOW MAC = USB MAC. Crash seen once on the reset I sent; not investigated |
