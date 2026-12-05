# Hardware bench, round 2 (2026-12-04)

The local hardware agent ran this on branch 12_3_fixes, ChatBroadcast served from the worktree on :8001.
Devices:
- Dial 3C:DC:75:EE:50:94 on /dev/cu.usbmodem3101;
- wand B4:3A:45:80:C3:E8 on /dev/cu.usbmodem101 (swapped in by the user for 97:58);
- companion SPLAT1 B4:3A:45:80:CC:1C on /dev/cu.usbmodem1101;
- Icon Display D-868748 (A0:F2:62:86:87:48), not on USB.

Details are in STATUS.md, issues in ISSUES.md, and logs in `logs/`. "The log shows" means what I read. "The user saw" means what the user reported.

## Summary

| Task | Result |
|---|---|
| H6 Dial C7 server | Copied bdial_server.py (C7 card.exit) to the Dial; the file stays there. The H2 memory figures are unchanged from H1 (free 2228 / largest 1536 / minfree 212). Card mode PASS on the 2nd try: card.exit → ok, then fleet.scan ok, with no "press back". |
| H6 step 5 / H4 again (Dial, 20 resets) | 16/20 boots reached the main loop (identity + mode in 5.9–6.2 s); 0 Tracebacks, no beep lines (`logs/h4r2_dial.txt`). In the other 4, `mpremote reset` gave up after 10 s (rc=1) and the Dial was not reset: the log shows its heartbeats going on (up 19.6 s → 59.8 s). That's a host-tool miss, not a boot failure. Round 1 had 20/20 with 3 slow resets. |
| H5b Find Me on 97:58 | **Not run.** The user swapped 97:58 out for 80:C3:E8 before a Find Me happened. 97:58 still has the 12_3_fixes `wand_main.mpy` and has **not been restored**; the backup is in `logs/backup_wand101/`. |
| H7, 7 generated games | 5 of 7 reached hardware and started with 0 Tracebacks. 1 was refused at send (#1, now fixed app-side). 1 was stored on the Dial but couldn't be distributed (#6). |
| Wand 80:C3:E8 update | Done on the user's request (all 44 manifest files, hashes match). Needs a DEVICE_VERSIONS row; cloud owns that file. |

## H7 per game

The sim column is 60 s in the ChatBroadcast simulator. The hardware column is 60 s of serial logs after the game was sent to the Dial and distributed only to the devices under test.

| # | Game (devices) | Sim | Chat told? | Hardware (log shows) | Sim vs hardware |
|---|---|---|---|---|---|
| 1 | Star Shake (wand+display) | No errors. The display stayed green. | No | Not sent: the send check refused "show" (#1) | Sim passes; the send check refuses. Fixed in 6a65f3e1, not re-tested yet (needs a reload, so it waits for #5) |
| 2 | Heart Colors (wand+display) | Blue heart on tag tap | No | Pull 1871 B; game_start; 60 s of heartbeats | No card tapped on hardware |
| 3 | Frog Splat → Frog Tap (wand+Splat) | Splat turned green | No | Both started. Start restarted the companion (#3). | The name was refused at send (#2) |
| 4 | Color Match (wand+Splat) | Shake → blue on the Splat | No | Both started; one ETIMEDOUT that recovered | The user saw a yellow star and a white Splat. The code picks a random color, so this is probably not a disagreement (#4). |
| 5 | Rainbow Steps (Splat; the chat added a wand file) | Red → orange → yellow | No | Both started on the pull | The user saw a red Splat and the wand screen off, the same as the sim. The user said "the color game looks great". |
| 6 | Countdown Smiley (display only) | 10→0, then a smiley | No | `unknown_slug`. The file is on the Dial, but the catalog needs a wand file (#6, confirmed). | Hardware never ran it |
| 7 | Flip Rainbow (wand only) | Flip → screen lit purple (it took 3 presses) | No | 1st distribute: `ESP_ERR_ESPNOW_NO_MEM` (#7); retry ok, game_start | I can't flip it, so there is nothing to compare |

No sim run showed an error line, so the chat was never told anything.

## Issues (ISSUES.md)

| # | Issue | Blocks a demo piece? | Cloud state |
|---|---|---|---|
| 1 | Display-only "show" refused at send | yes, for wand → display games | merged as 6a65f3e1, re-test pending |
| 2 | Name ending in "Splat" refused | minor (rename works) | in progress, pd-hw-4 |
| 3 | Start restarts a game the pull already started | low | after the demo; workaround: don't press Start |
| 4 | Color Match idle differs | probably not a bug (random pick) | files attached |
| 5 | A reload loses the unlock and the Dial link | no, but costly in class | in progress, pd-hw-5 |
| 6 | A display-only game can't be distributed | yes, for display-only games | confirmed on the Dial; no reply yet |
| 7 | Dial ESP-NOW NO_MEM on the first distribute | partly (a re-send worked) | new |

## Not done / for the user

- The #1 re-test and the companion green-blink re-test (`SplatCompanions/main.py` on a bench companion only) are still waiting:
  - #1 needs a page reload, so it waits for #5;
  - SPLAT1 is the user's claimed companion, so I haven't copied to it without asking.
- Wand 97:58 is not restored (see H5b).
- Minor and not filed: the Flip Rainbow chat reply shows the internal phrase "Type 1: solo wand game."
- Minor and not filed: wand 8F:D8's status_report says `"sh": "BATTERY_EMPTY"` with battery 104.
