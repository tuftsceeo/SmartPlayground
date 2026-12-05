# 2026-12-05 send bench: raw data, 12:03 to 14:33 UTC

All times are UTC on 2026-12-05. This report covers everything from 12:03 up to 14:33:46, when a `code_sender.py` that differs from this branch was copied to the Dial. Nothing after 14:33:46 is included.

"The log shows" means a host or device log. "The user reported" quotes what the user typed in chat.

## Setup

### Devices

All three devices were on USB cables to one Mac. The wands also report a battery level in `status_report` (81 to 84).

| Role | MAC | Port | Name in app |
|---|---|---|---|
| Broadcast Dial (M5 Dial, UIFlow2) | 10:51:DB:56:00:4C (host_id `004c`) | /dev/cu.usbmodem3101 | — |
| Wand with NFC reader | B4:3A:45:8A:96:94 | /dev/cu.usbmodem1101 | W-8A9694 |
| Wand without NFC reader ("stub wand") | B4:3A:45:8A:36:F4 | /dev/cu.usbmodem101 | W-8A36F4 |

### Dial firmware compared with this branch

This compares the Dial's files with `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/` on this branch, by sha256. The Dial's files were read with `mpremote ... resume exec` at 12:04 to 12:05 (full sha256 of every file), 12:09 (4 files), and 14:27:05 (every .py/.json/.bin in /flash, first 12 hex digits).

**12:03 to 12:09:20:**
- **Same as this branch:** `boot.py`, `main.py`, `code_sender.py` (0ee253f9a137…), `code_link.py`, `json_link.py`, `card_writer.py`, `dial_board.py`, `dial_input.py`, `nfc_detect.py`, `nt3h2111.py`, `pn532.py`, `pn532_writer.py`, `reset_log.py`, `station_fonts.py`, `station_ui.py`, `stats_log.py`, `tag_emulator.py`, `text_entry.py`, `ws1850s.py`, `kb_letters.bin`, `kb_rings.json`.
- **Differs:**
  - `bdial_server.py` (Dial 7f654c55…). It equals the file at commit 117aa431.
  - `fleet.py` (Dial bf427359…). It equals the file at commit 72e5752d.
  - `game_upload.py` (Dial a9fd10e4…).
  - `station.py` (Dial 2d55f970…).
  - `games/index.json`.
- **Not on the Dial:** `builtin_games.py`, `tag_cmds.py`, `tools/*`, `games/goalrace*`.
- **On the Dial but not in this branch:** UIFlow files (`apps/helloworld.py`, `libs/`, `res/`, README files); `stats.log`, `stats_since.txt`, `active.txt`; and games `longslugsizetestgam1`–`6`, `match_or_die`, `playersmin`, `quiet_test`, `splatping`, `splatping_splat`, `tilt_tones`.

**12:09:27 to 14:33:46:** four files were copied to the Dial at 12:09:20–27 (see D1): `fleet.py` c343ce77…, `bdial_server.py` 05379f21…, `builtin_games.py` ac631536…, `tag_cmds.py` 52d0af05…. After that:
- **Same as this branch:** every `.py` file above, plus `bdial_server.py`, `fleet.py`, `builtin_games.py` and `tag_cmds.py`.
- **Differs:** `game_upload.py`, `station.py`.
- The 14:27:05 hash read gave the same list. `code_sender.py` was 0ee253f9a137, the same as this branch.

Games added to the Dial's `/flash/games/` during the day: `glow_shake.py` (1797 B, written by the app at 13:17:56–58).

### Wand firmware compared with this branch

The wands' files were read at 12:03–12:04 by sha256 (`mpremote ... resume exec`), and compared with `Bag3/Code/Wand Module/` on this branch.

**Both wands:**
- **`/wand_main.mpy`:** 2593fececb583fc1…. It is compiled from a `main.py` that differs from this branch's `main.py`. Compiling this branch's `main.py` with mpy-cross 1.28.0.post2 gives 24968c7f…, and this branch's `flash_bundle/wand_main.mpy` is abe4618e….
- **Same as this branch's `lib/`:** `actions.py`, `battery.py`, `brightness.py`, `buzzer.py`, `device_cfg.py`, `espnow_code.py`, `espnow_manager.py`, `game_slots.py`, `game_store.py`, `leds.py`, `lis2dw12.py`, `max17048.py`, `memprobe.py`, `nfc_reader.py`, `opt3002.py`, `pn532.py`, `power_led.py`, `signals.py`, `stdin_drain.py`.
- **Differs:** `lib/game_tags.py`, `lib/hubtype.py`.
- **Not on the wands:** `lib/splat_api.py`.
- **On the wands but not in this branch:**
  - both wands: `lib/ble_splat.py`;
  - 36:F4 only: `lib/gesture.py`, `lib/gesture_engine.py`;
  - 96:94 only: `lib/bledevice.py`, `lib/cardpair.py`, `lib/hubType.txt`, `lib/newhub.py`, `lib/program_cards.py`, `lib/program_runtime.py`, `lib/runloop.py`, `lib/wand.py`, `lib/wand_ui.py`.

**Stub wand B4:3A:45:8A:36:F4, from 12:11:21:**
- NFC reader skipped by a temporary test-only change.
- `/wand_main.mpy` replaced (sha256 7fede798…, 17008 B), and `/lib/nfc_stub_TEMP.py` added. The other files are unchanged.
- Its boot prints `[FAIL] NFC:` / `OSError: [Errno 19] ENODEV`, then `NFC: TEMPORARY TEST STUB, no reader -- not field firmware`.

**Wand 96:94:** unchanged all day.

### App

- **URL:** `http://localhost:8000/Bag3/Code/ChatBroadcast/` in Chrome, served by `python3 -m http.server 8000`.
- **Served files compared with this branch's `Bag3/Code/ChatBroadcast/`:**
  - `js/examples.js` differs.
  - 19 files are present in the served tree but not in this branch: `REPLY_HANDLING.md`, `bak/README.md`, `examples/cooking_corn.py`, `knowledge/` (14 `.md` files), and `tools/corn_example_preview.mjs`, `tools/ingredient_example_test.mjs`.
  - All other files are the same.
- **Unlock:** the app asks for a code on first load. The user typed it each time.

### Host tools

- `mpremote` (`python3 -m mpremote connect PORT resume …`) for reset, `exec`, `fs cp`, and `fs ls`.
- A serial capture script that writes `HH:MM:SS.mmm line` for every line from a port. It ran on both wand ports from 12:13:04 onward: 12:13–13:03 (one capture), then 13:14–15:44 (a second capture).
- A driver, `drive_hb.py`, copied from `Bag3/Code/Experiments/JointPlanHardwareRun/drive.py` (not on this branch). The only change is that it also logs heartbeat lines.
  - It opens the Dial's port at 115200, sends `{"cmd":"identify"}`, and waits 2 s.
  - Then it sends JSON lines from a command file. `sleep N` lines pause.
  - It logs every received line with host epoch time `ta`, then closes the port 3 s after the last command.
- **Trial runner** (zsh), used for "fresh" trials:
  1. `perl -e 'alarm 30; exec @ARGV' python3 -m mpremote connect /dev/cu.usbmodem3101 resume reset`.
  2. Wait 1.5 s, then wait for the port node.
  3. Open the port and wait for the first `"heartbeat"` line.
  4. Run the driver with this command file:

     ```
     A {"cmd":"fleet.scan"}
     sleep 7
     A {"cmd":"fleet.distribute","slug":"SLUG","macs":["B4:3A:45:8A:96:94","B4:3A:45:8A:36:F4"]}
     sleep 90
     ```

  A "rerun" trial is step 4 with no reset.
- **Memory read call:**

  ```
  perl -e 'alarm 40; exec @ARGV' python3 -m mpremote connect /dev/cu.usbmodem3101 resume exec "<script>"
  ```
  ```python
  import hashlib, binascii, gc, esp32
  for f in ('fleet.py','bdial_server.py','builtin_games.py','tag_cmds.py'):
      h = hashlib.sha256()
      with open('/flash/' + f, 'rb') as fh:
          while True:
              b = fh.read(512)
              if not b: break
              h.update(b)
      print('H', binascii.hexlify(h.digest()).decode()[:12], f)
  gc.collect()
  print("H2GC free", gc.mem_free())
  for r in esp32.idf_heap_info(esp32.HEAP_DATA):
      print("H2IDF total=%d free=%d largest=%d minfree=%d" % (r[0], r[1], r[2], r[3]))
  ```

  `exec` stops the Dial's running program. Every memory read below was followed by a reset before the next trial.

### Dial log lines used below

Heartbeat line: `{"mem": N, "up": MS, "type": "heartbeat"}`. In the logs it comes every 5.0 s at rest.

Named lines, counted per run:
- **N1:** `# code_link send failed: (-12391, 'ESP_ERR_ESPNOW_NO_MEM')`
- **`[ENX] offer …`**, **`[ENX] DONE …`**, **`[ENX] FAILED …`**, **`[ENX] session … idle 15000 ms, dropped`**

## What the user reported (chat, UTC)

| Time | The user reported |
|---|---|
| 12:05:28 | "oh done. I connect. I'll disconnect or you can from chrome" |
| 12:08:33 | "I freshed the chrome page and reset permissions 3101 free?" |
| 12:18:56 | "can you stick to quiet not beeping tests please" |
| 12:19:24 | "the wands are both beeping now" |
| 12:19:49 | "great, send only games with zero buzzer use" |
| 13:14:11 | "chrome tab is signed in and connected" |
| 13:14:43 | "do you see it" |
| 14:08:46 | "i can't find your tab" |
| 14:13:54 | "tab open devtools say keep log" |
| 14:13:57 | "now what" |
| 14:15:05 | "good? I'll leave now. say YES" |
| 14:33:31 | "unplugged" |

## Runs, in time order

### P0: wand and Dial reads, 12:03:49–12:08:51

**Wands:**
- **12:03:49:** `mpremote connect PORT resume reset` on 101 and 1101, rc=0, with a serial capture on each.
- **101 (36:F4):**

  ```
  12:03:49.965 rst:0xc (SW_CPU),boot:0x1e (SPI_FAST_FLASH_BOOT)
  12:04:00.288   [FAIL] NFC:
  12:04:00.305 OSError: [Errno 19] ENODEV
  12:04:01.121 >>>
  ```

  No other `rst:` line up to 12:04:09.9. This was before the stub was installed.
- **1101 (96:94):** `12:03:57.210   PN532 firmware 1.6 (IC 0x32) -- NFC ready`, then an identity line listing 21 games.
- **Hash reads:** both wands, 12:04.

**Dial:**
- **12:05:** Chrome held 3101. The user reported "oh done. I connect. I'll disconnect or you can from chrome". The port was free at 12:05:37. Then the Dial hash read ran.
- **12:06:03.775:** `mpremote connect /dev/cu.usbmodem3101 resume reset` rc=0.
  - 12:06:05.327: capture `read failed: [Errno 6] Device not configured`.
  - 12:06:26.545: `[Errno 16] could not open port /dev/cu.usbmodem3101: [Errno 16] Resource busy`.
- **12:08:39–12:08:49:** a passive read shows heartbeats `up` 154444, 159457, 164463 (5.0 s apart), `mem` 58416 / 57504 / 56640.

### D1: four Dial files copied, 12:09:16–12:10:41

1. **Before the copy:** `FREE 147456 TOTAL 786432` on /flash. Backup of `/flash/fleet.py` and `/flash/bdial_server.py` to the host.
2. **12:09:16.558:** `mpremote … resume reset`, rc=0.
3. **12:09:20–12:09:27:** one `mpremote … resume fs cp` with four `+`-joined copies (`fleet.py`, `bdial_server.py`, `builtin_games.py`, `tag_cmds.py` to `:/flash/`), rc=0.
4. **First read script** (`exec`):

   ```
   H c343ce7762f6 fleet.py
   Traceback (most recent call last):
     File "<stdin>", line 3, in <module>
   MemoryError: memory allocation failed, allocating 26112 bytes
   ```

5. **Read with the memory read call above:** hashes c343ce7762f6 / 05379f2164df / ac63153683f5 / 52d0af051766, `H2GC free 64112`.

   | IDF region total | free | largest | minfree |
   |---|---|---|---|
   | 8096 | 7716 | 7680 | 7716 |
   | 22308 | 4 | 0 | 4 |
   | 32768 | 284 | 272 | 284 |
   | 240264 | 1992 | 1536 | 216 |

6. **Boots:** 12:09:31.860 reset; the capture lost the port at 12:09:33.410 (`[Errno 6] Device not configured`) and reopened it. 12:10:15.783 reset again, the same. Both boots log:

   ```
   # games: 11 active=quiet_test
   {"nfc": true, "h": 240, "host_id": "004c", "device": "broadcast_dial", "nfc_kind": "click", "upload": 1, "id": null, "version": "0.1.0", "w": 240, "type": "identity"}
   {"games": 11, "ssid": null, "mode": "WRITE", "active": "quiet_test", "id": null, "type": "mode"}
   ```

7. **12:10:30–12:10:41:** driver: `identify` twice. Heartbeats at 12:10:31.640 and 12:10:36.681 (5.0 s).

### P1: stub installed on wand 36:F4, 12:11:12–12:12:46

1. **12:11:12:** back up `/wand_main.mpy` (2593fececb583fc1). `ls :/lib` shows `lis2dw12.py` 4727, `max17048.py` 2728, `opt3002.py` 4242, `pn532.py` 8184 (listing as printed).
2. **Reset**, rc=0.
3. **12:11:18–21:** one `fs cp` of `wand_main.mpy` and `lib/nfc_stub_TEMP.py`, rc=0.
4. **12:11:24 reset of 101:**

   ```
   12:11:24.338 rst:0xc (SW_CPU),boot:0x1e (SPI_FAST_FLASH_BOOT)
   12:11:34.783   [FAIL] NFC:
   12:11:34.798 OSError: [Errno 19] ENODEV
   12:11:34.99x   NFC: TEMPORARY TEST STUB, no reader -- not field firmware
   12:11:35.208 {"hub": "wand", "games": [...]}
   ```

   One `rst:` line up to 12:11:49.
5. **12:11:54 reset of 1101:** `12:12:02.166   PN532 firmware 1.6 (IC 0x32) -- NFC ready`.
6. **12:12:10 driver `fleet.scan`:** `ok`; status_report for 96:94 (rssi -43) and 36:F4 (rssi -73).
7. **12:12:38 driver `games.list`.**

### A1_t1 first attempt, slug `tilt_tones`, 12:13:59–12:15:49

- **12:13:59.218:** reset rc=0. Port back 12:14:03.547; first heartbeat 12:14:10.105 (`up` 9356).
- **Driver:** `fleet.scan` at 12:14:12.512, and `fleet.distribute` at 12:14:16.517, 4 s after the scan (the command file had `sleep 4`).
- **Reply:** `{"code": "busy", "id": 3003, "type": "error"}` at 12:14:16.560.
- **Heartbeats:** 19, all gaps 5.0–5.1 s.

### A1_t1, `tilt_tones` (8208 B, 34 chunks), fresh boot, 12:16:01–12:17:54

- **Reset:** 12:16:01.086 rc=0. First heartbeat 12:16:11.991 (`up` 9393).
- **Driver:** `fleet.scan` at 12:16:14.400; `fleet.distribute` at 12:16:21.406.
- **Heartbeats** (time and gap):

  | Time | Gap |
  |---|---|
  | 12:16:17.057 | |
  | 12:16:22.032 | 5.0 |
  | 12:16:39.676 | 17.6 |
  | 12:16:58.058 | 18.4 |
  | 12:17:03.058 to 12:17:53.127 | 11 heartbeats, 5.0 s each |

- **Counts:** N1 ×16; `[ENX] offer` ×2 (96:94, 36:F4); `[ENX] session … idle 15000 ms, dropped` ×2; Traceback 0.
- **Dial replies:**

  ```
  12:16:21.500 {"total": 2, "id": 3003, "slug": "tilt_tones", "cmd": "fleet.distribute", "type": "ok"}
  12:16:21.713 {"mac": "B4:3A:45:8A:96:94", ... "why": "pushed", "type": "dist_progress"}
  12:16:39.676 {"mac": "B4:3A:45:8A:36:F4", ... "why": "pushed", "type": "dist_progress"}
  12:16:58.058 {"mac": "B4:3A:45:8A:96:94", "total": 2, "ok": false, "done": 1, "why": "timeout", "type": "dist_progress"}
  12:17:09.704 {"mac": "B4:3A:45:8A:36:F4", "total": 2, "ok": false, "done": 2, "why": "timeout", "type": "dist_progress"}
  12:17:09.704 {"ok": 0, "type": "dist_done", "done": 2, "total": 2}
  ```

- **Wand 96:94:**

  ```
  12:16:22.904 # getcode (slug='tilt_tones' host='004c') via espnow
  12:16:28.512 [ENX] FAILED: /games/tilt_tones.py: stalled at chunk 0/34
  12:16:28.530 [ENX] FAIL tilt_tones.py: 8208 B total 5229 ms (offer 281, body 4905, verify 10) 1.6 KB/s body, gets=12 frames=0 dup=0 min_gc_free=176000
  ```

- **Wand 36:F4:** getcode at 12:16:41.251, `[ENX] FAILED: /games/tilt_tones.py: stalled at chunk 0/34` at 12:16:46.841, `gets=12 frames=0`.

### A2_t1, `tilt_tones`, rerun (no reset), 12:17:59–12:19:30

- **Driver:** scan 12:18:01.537; distribute 12:18:08.544.
- **Heartbeats:** 18, all gaps 5.0 s.
- **Counts:** N1 ×0; `[ENX] DONE` ×2:

  ```
  [ENX] DONE /flash/games/tilt_tones.py -> B4:3A:45:8A:96:94: 8208 B in 916 ms, gets=5 frames=34 send_fail=0
  [ENX] DONE /flash/games/tilt_tones.py -> B4:3A:45:8A:36:F4: 8208 B in 1037 ms, gets=5 frames=34 send_fail=0
  ```

- **Dial:** `{"ok": 2, "type": "dist_done", "done": 2, "total": 2}` at 12:18:14.227.
- **Wands:** `game_start` tilt_tones at 12:18:12.778 (96:94) and 12:18:15.709 (36:F4). Then repeated `Face Up  C6 -> 1047 Hz` lines on both. The user reported "the wands are both beeping now" (12:19:24).

### stop1, 12:19:31–12:19:40

Driver `{"cmd": "fleet.stop", "macs": [both]}` at 12:19:33.667. Reply `{"total": 2, "acked": [both], "cmd": "fleet.stop", "type": "ok"}`.

### A1_t2, `quiet_test` (1336 B, 6 chunks), fresh boot, 12:19:55–12:21:49

- **Reset:** 12:19:55.696 rc=0. First heartbeat 12:20:06.954 (`up` 9752).
- **Driver:** scan 12:20:09.364; distribute 12:20:16.368.
- **Heartbeat gaps:** 5.0, 10.8 (from 12:20:17.025), 10.1, 10.1, then 5.0–5.1 to the end (17 heartbeats).
- **Counts:** N1 ×15; offer ×3 (96:94 once, 36:F4 twice); `[ENX] session B4:3A:45:8A:36:F4 idle 15000 ms, dropped` ×1; and:

  ```
  [ENX] FAILED /flash/games/quiet_test.py -> B4:3A:45:8A:96:94: 1336 B in 30943 ms, gets=12 frames=57 send_fail=15 stalled at chunk 0/6
  ```

- **Dial:** 96:94 `timeout` at 12:20:47.960; 36:F4 `timeout` and `{"ok": 0, "type": "dist_done", ...}` at 12:20:57.869.
- **Wand 96:94:** getcode 12:20:17.227; `[ENX] FAILED: /games/quiet_test.py: stalled at chunk 0/6` at 12:20:22.642, `gets=12 frames=0`.
- **Wand 36:F4:**

  ```
  12:20:28.853 # getcode (slug='quiet_test' host='004c') via espnow
  12:20:32.006 [ENX] no sender answered code_req for 'quiet_test' (host '004c')
  12:20:32.018 {"type": "pull", "result": "nohost", "slug": "quiet_test", ...}
  ```

### A2_t2, `quiet_test`, rerun, 12:21:53–12:23:35

- Distribute at 12:22:02.778.
- Heartbeats: 20, gaps 5.0 s.
- N1 ×0. `[ENX] DONE` ×2 (343 ms and 360 ms, gets=1 frames=6 send_fail=0).
- `dist_done ok 2` at 12:22:07.807.

### A1_t3, `quiet_test`, fresh boot, 12:23:38–12:25:32

- **Reset:** 12:23:38.749 rc=0. First heartbeat 12:23:50.381 (`up` 10116).
- **Driver:** distribute at 12:23:59.803.
- **Heartbeats:** 20, gaps 5.0–5.1 s.
- **Counts:** N1 ×0. `[ENX] DONE` ×2 (533 ms, 451 ms, gets=1). `dist_done ok 2` at 12:24:04.564.

### A2_t3, `quiet_test`, rerun, 12:25:38–12:27:21

- Distribute at 12:25:48.080.
- Heartbeat gaps 5.0–5.1 s, one of 6.1 s (from 12:25:45.711).
- N1 ×0. DONE ×2 (498 ms, 499 ms). `dist_done ok 2` at 12:25:53.770.

### A3, `quiet_test`, fresh boot, 60 s idle, no scan, 12:27:28–12:30:14

- **Reset:** 12:27:28.399 rc=0. First heartbeat 12:27:39.375 (`up` 9469).
- **Driver:** idle 60 s, then the command file had no scan; distribute at 12:28:41.823.
- **Heartbeat gaps:** 10.0 (from 12:28:53.209), 10.0, then 5.0–5.1 (15 heartbeats).
- **Counts:** N1 ×15; offer ×3; FAILED ×1:

  ```
  [ENX] FAILED /flash/games/quiet_test.py -> B4:3A:45:8A:96:94: 1336 B in 31001 ms, gets=12 frames=57 send_fail=15 stalled at chunk 0/6
  ```

- **Traceback ×1:**

  ```
  12:29:14.345 Traceback (most recent call last):
  12:29:14.346 File "m5ui/port.py", line 41, in timer_cb
  12:29:14.346 RuntimeError: schedule queue full
  ```

  Heartbeats continue after it.
- **Dial:** `dist_done ok 0` at 12:29:23.237.
- **Wand 96:94:** `stalled at chunk 0/6` at 12:28:48.553, `gets=12 frames=0`.
- **Wand 36:F4:** `no sender answered code_req for 'quiet_test'` at 12:28:56.949.

The Dial was not reset again until 13:22:06.

### S3 / S4 / P / C: the app, 13:14–13:21:40 (Dial booted at 12:27:28, not reset)

**Connect and reload:**
- **13:14:11:** the user reported "chrome tab is signed in and connected".
- **Console after connect:** `requestPort()` with 0 granted ports, a port selected, open OK, identity `004c broadcast_dial nfc_kind click`, link state `waiting` → `live`. Heartbeats every ~5 s. The first received chunk held an older buffered heartbeat with `up` 168625.
- **13:15:43:** lsof 3101 shows `Google` pid 22951.
- **13:15:47:** the tab was reloaded (same URL).
  - Console: `reconnect()` begin → "reopenLastPort: reopened without prompting" → link idle → waiting → toast "Reconnected — waking up the Device…" → identity 004c → link `live` 339 ms after load.
  - No code prompt. The header shows "Teacher hub ready" and "Disconnect".

**Devices scan (13:16:25):** Teacher hub → Devices. The app sent `{"cmd":"fleet.scan","id":2}`.
- `status_report` for 96:94 (battery 82, rssi -35) and 36:F4 (battery 81, rssi -70), each twice. `status_done n=2` at 13:16:31.
- Panel: "2 found", W-8A9694 and W-8A36F4, "Not assigned".

**C0 (13:17:56–58):** the chat produced the game "Glow Shake", 65 lines. Its only sound-related parameter is `buz` in `play()`. The app wrote `/flash/games/glow_shake.py` (1797 B) and tags, then `games.rescan` with active `glow_shake`.

**C1 (13:17:45):** X on the send-confirm overlay. `hideOverlay`, overlay closed, no console error.

**C2:**
- fleet.scan id 14 at 13:18:03, `status_done` at 13:18:10.
- "Send to wands" at 13:18:22.4 → `fleet.distribute` glow_shake to both MACs.
- Dial pull 96:94 ok at 13:18:25, 36:F4 ok at 13:18:27, `dist_done ok 2` at 13:18:27.
- Wand logs: `[ENX] OK glow_shake.py` at 13:18:24.812 (96:94, 604 ms) and 13:18:27.336 (36:F4, 708 ms).
- Both rows show "Ready" by +5 s.

**C4, send 2:** distribute id 27 at 13:19:40.0. Pulls ok 699 ms / 617 ms. `dist_done ok 2` at 13:19:45. Rows "Ready" by +5 s.

**C4, send 3:** distribute id 39 at 13:20:43.2. Pulls ok 737 / 675 ms. `dist_done ok 2` at 13:20:49. Rows "Ready" by +6 s.

**Across C2–C4:**
- No N1 line in the console's serial pane, and no "Lost" toast.
- Each send in the app: fleet.scan, then 15–19 s later fleet.distribute.
- Sends 2 and 3 each logged two `confirmSend()` lines (a double click) and one upload.

**C7:** the tab was closed at about 13:21:25. lsof 3101 was empty at 13:21:29.496, 13:21:34.801 and 13:21:40.025.

### GA1_t1: `glow_shake`, 13:22:05–13:23

- **13:22:05.951:** reset rc=0. Port node back at 13:22:10.264.
- **The trial runner** did not see a heartbeat in 40 s. The driver logged nothing: its log files `GA1_t1.jsonl` and `GA2_t1.jsonl` are 0 bytes.
- **13:22:50.656:** the next reset printed `mpremote: failed to access /dev/cu.usbmodem3101 (it may be in use by another program)`. The runner was stopped.
- **13:23:33:** a new page at localhost:8000 listed 1 granted port; `open()` → `NetworkError: Failed to open serial port.`
- **13:38:11:** lsof shows `Google 22951` holding /dev/cu.usbmodem3101. No tab under my control was open then.
- **14:07:30:** lsof empty.

No distribute was sent in this run.

### M1a and M1b: memory reads around a first distribute, `glow_shake`, 14:08:43–14:10:58

**M1a:**
- 14:08:43.772: reset rc=0. First heartbeat 14:08:54.539 (`up` 9261).
- 14:09:04.559: memory read: `H2GC free 63648`.

**M1b:**
- **Reset:** 14:09:04.996 rc=0. First heartbeat 14:09:15.716 (`up` 9247).
- **Driver:** scan 14:09:18.123; distribute 14:09:25.128.
- **Heartbeats** (time and gap):

  | Time | Gap |
  |---|---|
  | 14:09:20.779 | |
  | 14:09:25.771 | 5.0 |
  | 14:09:40.551 | 14.8 |
  | 14:09:54.596 | 14.0 |
  | 14:10:08.629 | 14.0 |
  | 14:10:13.775 to 14:10:53.860 | 5.0–5.1 each (9 heartbeats) |

- **Counts:** N1 ×21; offer ×3 (96:94 once, 36:F4 twice); session dropped ×1 (36:F4); Traceback 0.

  ```
  [ENX] FAILED /flash/games/glow_shake.py -> B4:3A:45:8A:96:94: 1797 B in 43091 ms, gets=12 frames=75 send_fail=21 stalled at chunk 0/8
  ```

- **Dial:** 96:94 `timeout` at 14:10:08.629; `dist_done ok 0` at 14:10:10.549.
- **Wand 96:94:** getcode 14:09:25.710. `[ENX] FAILED: /games/glow_shake.py: stalled at chunk 0/8` at 14:09:31.712. `[ENX] FAIL glow_shake.py: 1797 B total 5609 ms … gets=12 frames=0`.
- **Wand 36:F4:** getcode 14:09:40.954. `no sender answered code_req for 'glow_shake' (host '004c')` at 14:09:44.350.
- **14:10:58.159:** memory read: `H2GC free 60352`.

**M1c:**
- 14:10:58.562: reset rc=0. First heartbeat 14:11:09.476 (`up` 9451).
- The runner was stopped before the distribute.

### C-R: the app, hard reboot and first distribute, 14:08–14:20:50

**Tab setup:**
- **14:08:** a new tab at the app URL showed the unlock prompt. The user reported "i can't find your tab" (14:08:46).
- **About 14:13–14:14:** the user unlocked the tab and connected the Dial through Chrome's port picker. The user reported "tab open devtools say keep log" (14:13:54).

**Tool limits in this tab:**
- Mouse and key input from the browser extension timed out, so every click below is a DOM `.click()` from page JavaScript.
- The reboot was sent through the page's own `BboxLink` instance. A wrapper on `BboxLink.prototype._emit` recorded events and called the original. No source file was edited.

**Reboot and send:**
- **14:17:13.333:** `reboot({hard:true})`. Then `bye {"reboot":"hard"}` at 14:17:13.352, identity 004c at 14:17:19.023, and the first heartbeat at 14:17:24.060 (`up` 9489).
- **14:17:25.6:** Teacher hub → Games.
- **14:17:26.510:** Distribute on Glow Shake. fleet.scan ok at 14:17:26.882; `status_done n=2` at 14:17:32.776.
- **14:17:45.016:** W-8A9694 checked, W-8A36F4 not checked. The second checkbox click did not register.
- **14:17:45.023:** "Send to wands". At 14:17:45.050 `ok fleet.distribute total 1`; at 14:17:45.324 `dist_progress` 96:94 `pushed`.

**Dial and app logs after the send:**
- **Heartbeats in the app:** the last was at 14:17:39.097, then 14:17:44.111, then none.
- **Serial pane** (keeps 80 lines): at least 5 lines of `code_link send failed: (-12391, 'ESP_ERR_ESPNOW_NO_MEM')`, then:

  ```
  INFO bboxLink detached
  INFO disconnect() requested
  WARN read loop: stream reported done (port closed by the other side)
  INFO read loop exited cleanly
  INFO disconnected (session totals: tx 207B, rx 25661B)
  ```

- **Console at 14:18:00:** `[serial:info] disconnected (session totals: tx 207B, rx 25661B)`. That is 15.9 s after the last heartbeat at 14:17:44.111.
- **DOM:** a `DIV.error` with text "Lost the Device — check the cable." (hidden when read). Its on-screen time was not observed.
- **Wand 96:94:**

  ```
  14:17:46.138 # getcode (slug='glow_shake' host='004c') via espnow
  14:17:51.576 [ENX] FAILED: /games/glow_shake.py: stalled at chunk 0/8
  14:17:52.194 [ENX] FAIL glow_shake.py: 1797 B total 5636 ms (offer 96, body 4900, verify 607) 0.4 KB/s body, gets=12 frames=0 dup=0 min_gc_free=175296
  ```

  Its heartbeats continue.
- **Wand 36:F4:** no getcode in this window.

**Screen after the send (14:18:17, screenshot):**
- Overlay "Sending to wands…", "Sending code…", row "W-8A9694" with "Getting it".
- A progress bar partway across, and the send button reading "Sending…".
- **14:18:28:** lsof 3101 empty.

**Trying to close the overlay:**
- **14:18:52, X (`btn-dist-close-x`):** console `Uncaught Error: not connected — call connect() first`. The overlay stays.
- **14:18:53:** Escape keydown on the document; the overlay stays.
- **14:18:55:** a click on the overlay backdrop; the overlay stays.

**Connect (14:19:05):** the header Connect opens the "What did you plug in?" dialog, behind the send overlay.
- **14:19:13, "Teacher hub":** console `=== connect() begin ===` and `requestPort() -- 1 port(s) already granted to this origin`.
- The dialog shows "Couldn't find a Broadcast Device — check the cable."
- No port picker appeared, and there were no heartbeats.
- **14:19:35:** lsof 3101 empty; the node is present.

**Reloads:**
- **14:20:03.004, `location.reload()`:** no code prompt and no picker. The app reopened 3101, and Dial heartbeats show `up` 169505. lsof at 14:20:13: Google 22951.
- **14:20:18.562, hard reload (cmd+shift+r):** the same. Console shows "bboxLink attached (JSON line mode)" and heartbeats `up` 184555 / 189578. lsof at 14:20:28: Google 22951.

**After closing the tab:**
- The tab was closed by 14:20:39.861.
- lsof 3101 was empty at 14:20:39.870, 14:20:45.062 and 14:20:50.277.
- `chrome://device-log` was not read.

### M1c2: `glow_shake`, fresh boot and rerun, 14:21:24–14:25:01

**M1c2 (fresh boot):**
- **Reset:** 14:21:24.802 rc=0. First heartbeat 14:21:35.922 (`up` 9622).
- **Driver:** scan 14:21:38.337; distribute 14:21:45.342.
- **Heartbeat gaps:** 5.0, 15.0 (from 14:21:46.004), 14.1, 14.3, then 5.0–5.1 (14 heartbeats).
- **Counts:** N1 ×21; offer ×4 (96:94 once, 36:F4 three times); session dropped ×1; Traceback 0.

  ```
  [ENX] FAILED /flash/games/glow_shake.py -> B4:3A:45:8A:96:94: 1797 B in 43067 ms, gets=12 frames=75 send_fail=21 stalled at chunk 0/8
  ```

- **Dial:** `dist_done ok 0` at 14:22:31.027.
- **Wand 96:94:** `stalled at chunk 0/8` at 14:21:51.798, `gets=12 frames=0`, 5129 ms.
- **Wand 36:F4:** `no sender answered code_req for 'glow_shake'` at 14:22:05.069.

**M1c2_rerun (no reset):**
- Distribute at 14:23:27.805.
- Heartbeats: 21, gaps 5.0–5.1 s.
- N1 ×0. DONE ×2 (397 ms and 734 ms, gets=1 frames=8 send_fail=0). `dist_done ok 2` at 14:23:33.304.
- Wands: `[ENX] OK glow_shake.py` at 14:23:29.967 (96:94) and 14:23:32.838 (36:F4).

**14:25:00.849:** memory read: `H2GC free 59664`.

### Memory readings (region table, all with the memory read call)

| Reading | Time | GC free | 8096 region free/largest/minfree | 22308 | 32768 | 240264 |
|---|---|---|---|---|---|---|
| D1, after boot | 12:10 | 64112 | 7716 / 7680 / 7716 | 4 / 0 / 4 | 284 / 272 / 284 | 1992 / 1536 / 216 |
| M1a, after boot, no distribute | 14:09:04 | 63648 | 7716 / 7680 / 7716 | 4 / 0 / 4 | 284 / 272 / 284 | 1992 / 1536 / 216 |
| M1b, after a distribute with `dist_done ok 0` | 14:10:58 | 60352 | 7716 / 7680 / 7716 | 4 / 0 / 4 | 284 / 272 / 284 | 3796 / 1792 / 76 |
| M1c, after `ok 0` then `ok 2` | 14:25:01 | 59664 | 7716 / 7680 / 7716 | 4 / 0 / 4 | 284 / 272 / 284 | 3796 / 1792 / 76 |

### R0: Dial reads, 14:26:50–14:27:32

1. **`fs ls :/flash`:** `bdial_server.py` 40326, `code_sender.py` 14134, `fleet.py` 9872.
2. **One `fs cp`** of `fleet.py`, `bdial_server.py` and `code_sender.py` from the Dial to the host. Their hashes: c343ce7762f6, 05379f2164df, 0ee253f9a137.
3. **14:27:05:** `exec` of a script that prints the sha256 (12 hex) of every .py/.json/.bin in /flash:

   ```
   HF 05379f2164df bdial_server.py   HF 7af027e2d4bc boot.py           HF ac63153683f5 builtin_games.py
   HF 70c4c4b83795 card_writer.py    HF 781550c754aa code_link.py      HF 0ee253f9a137 code_sender.py
   HF 59602f23dd46 dial_board.py     HF 01a1c7c1089a dial_input.py     HF c343ce7762f6 fleet.py
   HF a9fd10e4603c game_upload.py    HF 5c39f60006a7 json_link.py      HF cee92c1d8139 kb_letters.bin
   HF 7cab1ef11cde kb_rings.json     HF f3456430721c main.py           HF e2bbfb9784b8 nfc_detect.py
   HF ed71f48626e0 nt3h2111.py       HF 671c00c413f5 pn532.py          HF 1b0c6903e700 pn532_writer.py
   HF bd2184d9a047 reset_log.py      HF 2d55f9704be5 station.py        HF 941171993df5 station_fonts.py
   HF 0f7a715c3de3 station_ui.py     HF c84a08614b50 stats_log.py      HF 52d0af051766 tag_cmds.py
   HF b36ea7aebf46 tag_emulator.py   HF d8b8bddd73aa text_entry.py     HF 618bc359b5da ws1850s.py
   ```

4. **14:27:29:** `fs cp` of `game_upload.py` and `station.py` from the Dial to the host.

### Dial with no serial output after a reset, 14:27:43–14:33:40

- **14:27:43.887:** `mpremote connect /dev/cu.usbmodem3101 resume reset`, `reset1 rc=0`.
- **About 1.5 s later**, when the port node existed, `mpremote … resume fs cp code_sender.py :/flash/code_sender.py`:

  ```
  mpremote.transport.TransportError: could not enter raw repl
  cp rc=1   (14:27:58.977)
  ```

  Nothing was written.
- **14:28:02:** `/dev/cu.usbmodem3101` present; lsof empty; no mpremote process.
- **14:28:11:** the same `fs cp` again: `TransportError: could not enter raw repl`, rc=1 (14:28:21).
- **14:28:25:** opened the port and read for 6 s: 0 bytes.
- **14:28:41:** read for 15 s: `passive bytes 0 b''`; wrote `\r\n`, read 1 s: `after CRLF b''`.
- **14:31:41:** ioreg shows the Dial's USB device:

  ```
  "idProduct" = 33245   "USB Product Name" = "Dial_UiFlow2_"   "idVendor" = 12346   "USB Serial Number" = "1051db56004c0000"
  ```

  Both wands appear as `"USB JTAG_serial debug unit"`, with serial numbers B4:3A:45:8A:36:F4 and B4:3A:45:8A:96:94.
- **14:33:31:** the user reported "unplugged".
- **14:33:35:** all three port nodes present.
- **14:33:40.570:** first line read, `{"mem": 53536, "up": 35018, "type": "heartbeat"}`.

This is where the report ends. At 14:33:46 a `code_sender.py` that differs from this branch was copied to the Dial.

### Wand captures, 12:13:04–14:33:46 (outside the runs above)

- **Both wands:** heartbeat lines `{"up": MS, "type": "heartbeat"}` every ~5.1 s, from 12:13:04 to 13:03:03 and from 13:14:06 on.
- **`rst:` lines:** none in either capture window.
- **Other `getcode` lines:** none besides those listed in the runs above.
