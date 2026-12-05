# Memory diagnostic: first send after a Dial boot — STOPPED twice, needs user

Prompt: `mem-diag-prompt.md` (origin/Chat_to_Tap_Doggle 3b8d6d10). Times UTC, 2026-12-05. "The log shows" = what I read.

**Status:** stopped in V0 trial 1, before any reading or distribute. No variant has run. Nothing was copied to the Dial, so its files are as they were at 18:23 (R4 state).

## Setup

- **18:19:48:** Chrome (pid 22951) held `/dev/cu.usbmodem3101`. My tab group no longer existed, so I stopped and reported `needs user`. The user closed the tab.
- **18:23:32:** captures started on 101 and 1101 (`MD_wand_101.txt`, `MD_wand_1101.txt`). Both stayed at 0 bytes until they were stopped at 18:26:40. The earlier captures end with both wands in `game_start` glow_shake at 14:43 and no later lines.
- **18:23:33:** `mpremote … resume exec` of a hash script (`MD_setup_hash.txt`), rc=0:
  - `sys.implementation`: MicroPython 1.27.0, `M5STACK Dial with ESP32-S3-FN8`, `_mpy=11014`;
  - `code_sender.py` 7d4568030613, `fleet.py` c343ce7762f6, `bdial_server.py` 05379f2164df; all other files as in the R0 list.

## V0 trial 1 (`MD_trials.txt`, `MD_V0_t1.jsonl`)

| Time | Step | Log shows |
|---|---|---|
| 18:24:26.591 | `mpremote connect … resume reset` | rc=0 after 0.16 s |
| 18:24:31.107 | port node back | |
| 18:24:31–18:25:11 | port open, wait for first heartbeat (40 s) | 0 lines; `MD_V0_t1.jsonl` is 0 bytes |
| 18:25:30–18:25:40 | passive read, 10 s | `0 bytes b''` |
| 18:25:40 | retry: `mpremote … resume reset` | `mpremote.transport.TransportError: could not enter raw repl` (the `rc=0` in `MD_trials.txt` is the `tee` exit status, not mpremote's) |
| 18:25:52–18:26:32 | port open, wait for a heartbeat (40 s) | 0 bytes |
| 18:26:40 | ioreg / lsof (`MD_stop_usb.txt`) | `"USB Product Name" = "Dial_UiFlow2_"`, idVendor 12346, idProduct 33245, serial `1051db56004c0000`; 3101 not held by any process; all three port nodes present |

The step before the first reset was an `exec` (18:23:33), and the reset followed it about 53 s later. At 14:27 the log shows the same sequence: `exec` of a hash script at 14:27:05, `resume reset` at 14:27:43, then `could not enter raw repl` and 0 bytes until the user unplugged and replugged the Dial (14:33:31).

## Restart after the user's replug (`MD_trials.txt`)

| Time | Step | Log shows |
|---|---|---|
| 18:54:03.039 | passive read after the user reported the replug | `{"mem": 50240, "up": 10441, "type": "heartbeat"}` |
| 18:54:08 | wand captures restarted | both 0 bytes when stopped at 18:55 |
| 18:54:08.388 | V0_t1 `mpremote connect … resume reset` (no `exec` since the replug) | rc=0 after 0.18 s |
| 18:54:12.922 | port node back | |
| 18:54:13–18:54:53 | port open, wait for first heartbeat (40 s) | 0 lines; `MD_V0_t1.jsonl` still 0 bytes |
| 18:55:04–18:55:14 | passive read, 10 s | `0 bytes b''`; ioreg still lists `Dial_UiFlow2_`; 3101 not held |

No second reset was sent after this failure.

- **After 18:55:** the user reported the Dial's screen as "normal screen working".
- **19:08:43–19:08:55:** probe on 3101 (not held): passive read 6 s, `0 bytes`; wrote `{"cmd":"identify","id":5999}`, read 6 s, `0 bytes`.
- **Stopped at the user's decision** ("Stop here"). The run was not resumed; no other reset method was tried. The Dial's serial is still silent, so it needs a replug before its next use.

## Not run

V0, V1, V2 and V3: no trials. The temporary V1 `fleet.py` (sha256 621649e1…) and V2 `code_sender.py` (5d6f6166…) are prepared in a scratch folder outside the repo and were not copied.

## Needs user

Both stops came on the first `mpremote … resume reset` of the run, once after an `exec` and once straight after a replug. A replug brings the Dial back, but the trials need about 18 resets each way, so a replug alone does not let the run continue. Needs the user: say what the Dial's screen shows now, and whether to go on with a different reset method (none is named in the prompt).
