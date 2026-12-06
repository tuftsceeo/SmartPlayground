# MPY_BROWSER: Dial .mpy install, then repeated trials of issues 1–3

Prompt: `mpy-and-browser-prompt.md` v2 (origin/Chat_to_Tap_Doggle 3b589392). All times UTC, 2026-12-06.

- **Sources:**
  - `../sp-mpy`: origin/fix-dial-mpy **2be800c0**;
  - `../sp-test`: origin/test-sendhang-1205 **e38c1a91**.
- **Devices:**
  - Dial 10:51:DB:56:00:4C on usbmodem3101;
  - wand 96:94 on usbmodem1101;
  - wand 36:F4 on usbmodem101, with its NFC reader skipped by a test-only stub.

## Part 0: test games (`fixtures/`)

| Game | File | Bytes | Silent check |
|---|---|---|---|
| A | `glow_shake.py` (copy of `C0_glow_shake_from_chat.py`) | 1798 | no `buz.` call (grep count 0) |
| B | `tap_color.py` | 1126 | no `buz.` call (grep count 0) |
| C | `tilt_rainbow.py` | 4104 (2.28× A) | no `buz.` call (grep count 0) |

- **Compile:** all three pass `python3 -m py_compile`.
- **Upload:** all three went to `/flash/games/` over the Dial's JSON link: `file.begin`/`chunk`/`end` with the sha checked, then `games.rescan` (`MP_upload.jsonl`). This replaced the `glow_shake.py` that was already on the Dial.

## Part 1: Dial firmware as .mpy

### Install (steps 1–3)

1. **Backup:**
   - before the backup the log shows a heartbeat, so the program was running;
   - the 23 module `.py` files from `/flash` went to a scratch folder outside the repo;
   - all 23 match the device's sha256 (`MP_dial_pre_listing.txt`).
2. **Install:**
   - the sp-mpy README chain: `resume fs cp mpy/*.mpy :/flash/` + `fs cp kb_rings.json kb_letters.bin main.py :/flash/` + `exec` deleting each `.py` that has an `.mpy`;
   - the README's final `mpremote reset` was **not** run;
   - `main.py`, `kb_rings.json` and `kb_letters.bin` reported "Up to date", and `boot.py` was not touched;
   - the program was restarted by a user unplug/replug: first heartbeat `up` 9090.
3. **Verify** (`MP_dial_post_listing.txt`):
   - no `.py` remains for any of the 23 installed `.mpy`;
   - all 23 `.mpy`, plus `main.py` and both kb files, match sp-mpy by sha256;
   - source changed for 3 modules: `code_sender`, `game_upload`, `station` (`MP_dial_changed_modules.txt`);
   - row added to `Bag3/Code/DEVICE_VERSIONS.md`.

### Before v2: first-send sends under prompt v1 (`MP_D_t*.jsonl`)

Same install, JSON-link hard reboot, no wand reset.

| Trial | NO_MEM | dist_done ok | 96:94 pull | 36:F4 pull |
|---|---|---|---|---|
| D_t1 first | 0 | 2 | True 1275 ms | True 1203 ms |
| D_t2 | – | – | – | – |
| D_t3 first | 0 | 2 | True 977 ms | True 1050 ms |
| D_t3 re-run | 0 | 2 | True 2116 ms | True 2551 ms |

- **D_t2:** the reboot was sent at 04:44:31.543. The port dropped at 04:44:32.882 with no `bye` read, and the trial stopped before the scan.
- **D_t3:** it ran straight after D_t2 because the commands were chained, not stopped.

### 20 trials (step 4)

**Per trial** (`p1_run.py`; steps in `MP_trials.txt`, Dial lines in `MP_P1_t<N>.jsonl`, wand lines in `MP_wand_1101.txt` and `MP_wand_101.txt`):
1. **Wands:** plain `mpremote connect <port> reset` of both, then wait for each wand's heartbeat.
2. **Dial:**
   - `{"cmd":"reboot","hard":true,"id":1}` over the JSON link;
   - wait for the port to drop and come back;
   - leave it untouched for 20 s, then wait for the first heartbeat.
3. **Settle and scan:** 10 s, then `fleet.scan`, then 7 s.
4. **Send:** `fleet.distribute` of the rotation game to 96:94 and 36:F4, then `dist_done` or 60 s.
5. **Every 5th trial:** a second send of the next game.
6. **Pause:** 20 s.

**What the log shows on every trial:**
- the reboot got a `bye` (`"reboot": "hard"`);
- both wands sent a heartbeat after their reset.

**Columns:**
- **Pull:** the wand's own `pull` line, with `total_ms`.
- **Gap:** the largest gap between Dial heartbeats, from the first heartbeat after the reboot to `dist_done`.

| Trial | Send | Game | Start (UTC) | NO_MEM | dist_done ok | 96:94 pull | 36:F4 pull | To dist_done (s) | Largest heartbeat gap (s) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | first | glow_shake | 06:05:02 | 0 | 2 | True 1025 | True 715 | 5.8 | 5.1 |
| 2 | first | tap_color | 06:06:37 | 0 | 2 | True 883 | True 909 | 5.8 | 5.0 |
| 3 | first | tilt_rainbow | 06:08:07 | 0 | 2 | True 1007 | True 1038 | 6.6 | 5.1 |
| 4 | first | glow_shake | 06:09:38 | 0 | 2 | True 1220 | True 1081 | 6.2 | 5.0 |
| 5 | first | tap_color | 06:11:09 | 0 | 2 | True 1113 | True 1056 | 6.3 | 5.0 |
| 5 | second | tilt_rainbow | 06:11:25 | 0 | 2 | True 1216 | True 1224 | 5.5 | 5.0 |
| 6 | first | tilt_rainbow | 06:12:59 | 0 | 2 | True 2519 | True 1301 | 7.8 | 5.0 |
| 7 | first | glow_shake | 06:14:34 | 0 | 2 | True 2273 | True 1292 | 7.6 | 5.0 |
| 8 | first | tap_color | 06:16:10 | 0 | 2 | True 940 | True 810 | 6.2 | 5.1 |
| 9 | first | tilt_rainbow | 06:17:41 | 0 | 2 | True 1313 | True 966 | 6.3 | 5.3 |
| 10 | first | glow_shake | 06:19:12 | 0 | 2 | True 1243 | True 1087 | 6.4 | 5.0 |
| 10 | second | tap_color | 06:19:29 | 0 | 2 | True 771 | True 754 | 4.4 | 5.1 |
| 11 | first | tap_color | 06:20:58 | 0 | 2 | True 1307 | True 1242 | 6.5 | 5.1 |
| 12 | first | tilt_rainbow | 06:22:28 | 0 | 2 | True 1377 | True 1552 | 6.7 | 5.1 |
| 13 | first | glow_shake | 06:24:04 | 0 | 2 | True 1538 | True 1395 | 6.8 | 5.0 |
| 14 | first | tap_color | 06:25:40 | 0 | 2 | True 2796 | True 1214 | 8.5 | 5.5 |
| 15 | first | tilt_rainbow | 06:27:16 | 0 | 2 | True 1024 | True 1069 | 6.1 | 5.0 |
| 15 | second | glow_shake | 06:27:32 | 0 | 2 | True 934 | True 744 | 4.9 | 5.0 |
| 16 | first | glow_shake | 06:29:02 | 0 | 2 | True 1130 | True 998 | 6.1 | 5.3 |
| 17 | first | tap_color | 06:30:33 | 0 | 2 | True 1172 | True 1103 | 6.3 | 5.0 |
| 18 | first | tilt_rainbow | 06:32:04 | 0 | 2 | True 1357 | True 1397 | 7.3 | 5.0 |
| 19 | first | glow_shake | 06:33:39 | 0 | 2 | True 1510 | True 1389 | 6.4 | 5.0 |
| 20 | first | tap_color | 06:35:10 | 0 | 2 | True 1328 | True 1364 | 6.3 | 5.0 |
| 20 | second | tilt_rainbow | 06:35:26 | 0 | 2 | True 692 | True 1434 | 4.5 | 5.0 |

**Tally, Part 1:**

| Sends | dist_done ok=2 | NO_MEM | Pulls True |
|---|---|---|---|
| 20 first sends | 20 | 0 in every send | 40 of 40 |
| 4 second sends | 4 | 0 in every send | 8 of 8 |

No failures.

## Part 1b: Broadcast Box as .mpy

- **Device:**
  - Box 14:C1:9F:D4:CD:64 on usbmodem3101, after the user unplugged the Dial and plugged the Box into the same port;
  - before the install it was carrying narrator code.
- **`sys.implementation`:**
  - `micropython` 1.27.0 on `M5STACK StickS3 with ESP32-S3-PICO-1`, `_mpy` 11014, so the check passed;
  - `MP_box_pre_listing.txt` has the full listing.
- **Backup:** none, because the user said the Box's files are on another branch.
- **Install:**
  - the BroadcastBox README chain from sp-mpy 2be800c0: `resume fs cp mpy/*.mpy :/flash/` + `fs cp main.py :/flash/` + `exec` deleting each `.py` that has an `.mpy`;
  - the README's final `mpremote reset` was **not** run;
  - the three `fixtures/` games went to `/flash/games/` in the same call, because the Box has no JSON-link file upload (`MP_box_install.txt`).
- **Verify** (`MP_box_post_listing.txt`):
  - no `.py` remains for any of the 14 installed `.mpy`;
  - all 14 `.mpy`, `main.py` and the three games match by sha256;
  - source changed for 1 module, `bbox_server` (was b9cc4222);
  - the other 13 match the sp-mpy sources (`MP_box_changed_modules.txt`);
  - `narrator_ui.py`, `phrases.py` and the other non-module files were left on `/flash`;
  - row added to `DEVICE_VERSIONS.md`.
- **Start:**
  - the user unplugged and replugged the Box;
  - a passive read at once got `Errno 6 Device not configured`;
  - after 20 s untouched, the first heartbeat at 11:59:49 had `up` 10184.
- **Trials:** 10, with the same per-trial steps as Part 1 (`MP_B_t<N>.jsonl`; steps in `MP_trials.txt`).
- **Missing `bye` in B_t5:**
  - the hard reboot was sent after the heartbeat at 12:06:24.678;
  - no `bye` was read before the port dropped (`Errno 6` at 12:06:26.188);
  - the port came back, and the first heartbeat was 12:06:56.109rst heartbeat {"mem": 8174400, "up": 29987, "type": "heartbeat"};
  - the trial went on.
  - Every other trial's reboot got a `bye`.

| Trial | Send | Game | Start (UTC) | NO_MEM | dist_done ok | 96:94 pull | 36:F4 pull | To dist_done (s) | Largest heartbeat gap (s) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | first | glow_shake | 12:00:59 | 0 | 2 | True 1807 | True 895 | 6.5 | 5.1 |
| 2 | first | tap_color | 12:02:34 | 0 | 2 | True 2020 | True 981 | 6.8 | 5.1 |
| 3 | first | tilt_rainbow | 12:04:05 | 0 | 2 | True 1533 | True 1174 | 6.2 | 5.0 |
| 4 | first | glow_shake | 12:05:36 | 0 | 2 | True 1301 | True 1217 | 6.1 | 5.0 |
| 5 | first | tap_color | 12:07:13 | 0 | 2 | True 1443 | True 1247 | 6.3 | 5.0 |
| 5 | second | tilt_rainbow | 12:07:29 | 0 | 2 | True 1231 | True 1150 | 4.9 | 5.0 |
| 6 | first | tilt_rainbow | 12:09:00 | 0 | 2 | True 1715 | True 1685 | 6.6 | 5.0 |
| 7 | first | glow_shake | 12:10:31 | 0 | 2 | True 1006 | True 1843 | 5.8 | 5.0 |
| 8 | first | tap_color | 12:12:01 | 0 | 2 | True 1169 | True 966 | 6.0 | 5.0 |
| 9 | first | tilt_rainbow | 12:13:32 | 0 | 2 | True 1283 | True 1034 | 6.1 | 5.3 |
| 10 | first | glow_shake | 12:15:04 | 0 | 2 | True 1226 | True 989 | 6.0 | 5.3 |
| 10 | second | tap_color | 12:15:20 | 0 | 2 | True 1118 | True 957 | 4.7 | 5.3 |

**Tally, Part 1b:**

| Sends | dist_done ok=2 | NO_MEM | Pulls True |
|---|---|---|---|
| 10 first sends | 10 | 0 in every send | 20 of 20 |
| 2 second sends | 2 | 0 in every send | 4 of 4 |

No failed sends. One missed `bye` (B_t5).

## Part 2

Not run yet.
