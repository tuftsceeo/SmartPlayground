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
| 1.2 | STOPPED (waiting) | Version check: log shows **both controllers run UIFlow MicroPython v1.27.0** (Dial `v1.27.0-dirty on 2026-03-19`, Box `v1.27.0-dirty on 2026-06-26`), not v1.28.0. The plan says stop. A: `bdial_server.py`, `code_sender.py`, `fleet.py` were already copied in the same call as the version check (the test games were not: `mkdir /flash/games` failed, folder exists); A is left at the REPL, not reset into the new code. B: untouched, reset back into its old program. Logs: `logs/A-dial-1.2-deploy.log`, `logs/B-box-1.2-version.log`. |

Deploy note (Dial): `mpremote reset` returns before the board drops off USB (gone at 1.4 s, back at 4.1 s). A copy sent straight after fails with `Device not configured`; one sent 5 s later finds the program running and fails with `could not enter raw repl`. Waiting for the port to vanish and reappear, then copying at once, worked.
