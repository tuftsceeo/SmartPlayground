# Joint plan hardware run: results

Staging commit under test: `joint-claim-splat` @ `2c02b513`. Results branch: `joint-hw-run`.
Devices this session owns: Dial (port id 3101), Box (port id 101); A/B assignment pending.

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
