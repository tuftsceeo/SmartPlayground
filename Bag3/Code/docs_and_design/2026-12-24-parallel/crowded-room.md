# Crowded Room: status note

Branch `claude/room-scale-sim`, started from `f1b5fbbc` (origin/midDecember-additions, not moved).
In progress. Everything below is SIMULATED or read from EXISTING BENCH LOGS. HARDWARE: none run.

## Step 1: existing devtests, unmodified tree

| Test | Result |
|---|---|
| test_status_timing.py, test_wand_cards.py | pass |
| test_deploy_changed.py | fails: `deploy` has no `_remote_hashes` |
| test_dial_code_link.py | fails: `CodeLink` has no `arm` |
| test_joint_display.py | fails: several checks |
| test_joint_wand.py | one check fails: needs `origin/Chat_to_Tap_Doggle`, not in this clone |
| test_wand_copies.py | fails: `splat_api.py` differs from the SplatCompanion copy |
| test_wand_espnow_code.py | fails: expects a `MockWand/lib` path |

Not run: `compile_check.sh` and the `.mjs` tests.

## Step 2: the simulator

`tools/devtests/roomsim.py`: real wand `main.py` and real Dial/Box server, link, sender and fleet code, on one virtual clock and one shared radio.

## Step 3: replay of the bench

`python3 tools/devtests/room_bench.py` replays the logged command times. First result: close match, except the 2 s and 2.5 s scan storms and Finds sent alone.
