# hw_bench working notes (raw; REPORT.md is the summary)

## H1 baseline (2026-12-04 02:21-02:26)
| Port | Device | MAC | vs repo |
|---|---|---|---|
| /dev/cu.usbmodem101 | wand (old) | B4:3A:45:8A:97:58 | all manifest files = de3404fe except lib/hubtype.py (local config); lib/game_tags.py differs from dbb274ea (expected) |
| /dev/cu.usbmodem1101 | wand (new) | B4:3A:45:8A:8F:D8 | same as above; 23 extra files not in the manifest (old Splat host / lobby libs, games/) |
| /dev/cu.usbmodem3101 | Broadcast Dial | 3C:DC:75:EE:50:94 | all DIAL_FILES = dbb274ea; 21 extra files (UIFlow res/, tools/, stats.log, active.txt) |

Neither wand is B4:3A:45:8A:9F:84, the spare named in the shared plan, and the user named no spare, so H5 is skipped.
Logs: logs/h1_*.txt (every file's sha256). Compare: `python3 h1_compare.py logs/h1_101.txt wand dbb274ea de3404fe`.
Note: on the C6, machine.unique_id() reads B4:3A:45:FF:FE:8A (EUI-64 style), not the MAC; the script now reads the MAC from network.
Note: the log shows the wand boot countdown is "Ctrl-C within 2s", not 30 s.

## H2 radio memory (IDF HEAP_DATA largest free block)
| Device | Boot log `MEM after-imports` (taken AFTER main.py's radio prewarm, main.py:16-33, so not a pre-radio figure) | After boot (program stopped, h1 script) |
|---|---|---|
| wand 101 | `MEM tag=after-imports idf=183472 idfmax=172032` | largest 172032 (371648-byte region), gc free 201024 |
| wand 1101 | `MEM tag=after-imports idf=183472 idfmax=172032` | largest 172032, gc free 200720 |
| Dial | boot log has no IDF figure (only GC: `mem[after _init_nfc]: free=60448`) | largest 7680 (8 KB region); main 240264-byte region free=2236 largest=1536 minfree=216; gc free 60416 |
Correction: no boot log here gives a pre-radio figure; the wand prewarms the radio before any import. The Dial's main DRAM region is nearly exhausted after boot (2236 B free, min 216 B); its boot log shows mode IDLE.
Logs: logs/h2_boot_*.txt.

## H3 ESP-NOW loss and delay
Setup: wand 101 pings the Dial and wand 1101 every 200 ms (unicast, `HWB` payload, sync send = waits for MAC ack);
each responder echoes back. All three run scripts from RAM; device firmware is stopped, so nothing beeps.
- Run 1 (02:28, `*_run1_pm_default.txt`): test-setup fault. The pinger got 3-5 echoes per minute, ~80% no-ack.
- Run 2 (02:30, `*_run2_pm_off.txt`): power-save off; still 0 echoes at the pinger, responders heard ~45%.
- Run 3 (02:31-03:47, main run): also re-applies the 4096-byte ESP-NOW rxbuf the firmware uses (`ESPNOW_RXBUF`)
  and the wand antenna pins (the log shows they were already 0/1 = external). First minute: 297/300 echoed per peer.
  The log shows the scripts' first two runs failed because, after Ctrl-C, ESP-NOW was left with what the test took
  to be the default rxbuf (~2 frames): restarting with rxbuf=4096 fixed it. Not a firmware finding.
Caveat: round-trip times include the pinger's blocking sync send and 5 ms recv poll; compare runs, not absolutes.
Run 3 result (02:31-03:46, 75 min, 22500 pings per peer, logs/h3_*.txt):
| Peer | Sent | Echoed | Lost | No MAC ack | Late (>100 ms) | Avg RTT | Max RTT |
|---|---|---|---|---|---|---|---|
| wand 1101 (8A:8F:D8) | 22500 | 22362 | 138 (0.61%) | 496 | 3510 | 61 ms | 1258 ms |
| Dial (EE:50:94) | 22500 | 22340 | 160 (0.71%) | 502 | 2439 | 42 ms | 1189 ms |
The log shows all losses and no-acks came in the first ~20 min (lost count stops changing by t=1200 s); none after.
No responder reset or traceback in the logs (both echo scripts ran to t=4500 s). Dial gc free steady at ~56.8 KB.

## H4 boot loop
Each cycle: plain `mpremote reset`, then read the port until the main-loop line (wand: identity JSON; Dial: mode JSON) or 45 s.
- Dial (03:46-03:52): **20/20 boots reached the main loop**, boot 4.0-6.8 s after the reset, no traceback, no beep line.
  Three resets (cycles 11, 17, 19) took 62 s to break into the running program; the others took 0.2-0.7 s.
  Per-cycle lines: logs/h4_dial_3101_summary.txt. Raw boot lines survive only for cycles 1-3 (logs/h4_dial_3101.txt):
  my 03:47 status push rebased the worktree and replaced the open log file. Logs are now written outside the
  worktree and copied in afterwards.
- Wands: the first parallel run (03:47) lost its log the same way and was stopped after a few cycles; rerun from 03:53.
- Wands rerun (03:52-04:00, 50 resets each; logs/h4_wand_*.out per cycle, *.txt raw):
  - wand 101: 50/50 reached the main loop. Cycle 5: first boot hit `[FAIL] NFC: RuntimeError: Bad ACK`
    (pn532.py `_read_ack`, from `_boot` line 983), the log then shows a ROM banner (rst:0xc) and the second boot
    completed (16.7 s).
  - wand 1101: 49/50. Cycle 3: the same NFC Bad ACK, ROM banner (rst:0xc), then boot complete (17.8 s).
    Cycle 16: `mpremote reset` returned rc=1 after 10 s; the log shows heartbeats continuing, so the wand never
    reset and that cycle tested no boot. Cycle 17 reset and booted normally.
  - No beep line, no other traceback. Normal boots: 7-9 s from reset to the identity line.

## End check (04:01-04:03)
Every device re-hashed with h1_baseline.py, then reset: all files byte-identical to the H1 baseline
(101: 50 files, 1101: 67, Dial: 47; logs/end_*.txt). A 30 s capture after the reset shows heartbeats and no
traceback on all three (logs/end_boot_*.txt). Nothing was written to any device.
