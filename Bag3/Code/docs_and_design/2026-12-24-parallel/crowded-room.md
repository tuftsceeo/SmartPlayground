# Crowded Room: status note

Branch `claude/room-scale-sim`, started from `f1b5fbbc` (origin/midDecember-additions, not moved).
New files only, in `tools/devtests/`. No firmware, app, `wandsim.py` or `wandboot.py` change.

- **SIMULATED**: real wand, Broadcast Dial and Broadcast Box code on a fake radio and clock.
- **EXISTING BENCH LOGS**: the 2026-11-18 recordings in `../2026-11-18-multi-controller-bench/`.
- **HARDWARE**: none run.

## Answer

| Question | SIMULATED, today's code |
|---|---|
| Device lists | Still go wrong when wands are idle, worst when they are being held. Near-perfect when wands are in a game. |
| Claims | No wrong claims by card, in any room. |
| Find Me | Never ended a game, and only the wand asked for reacted. Often late or lost on idle wands. |
| Sends | Every send ended, but many wands were reported as timed out in crowded rooms. |

**Cause in the simulation.** An idle wand reads one radio message per pass of its main loop. A pass
takes about 0.1 s when the wand lies still and about 0.5 s when it is held. Every other device's
replies queue up in front of the message that matters, so it is read late, or dropped when the
queue is full. In a game the wand reads every 20 to 40 ms and keeps up.

**The bench log supports this.** The two copies of a wand's reply are one loop pass apart. More than
0.35 s apart means the slow loop. With no Find Me at all that is 4 to 8% of replies; in the 5 to
35 s after a wand's own Find Me it is about 50 to 60%. That also fits the bench's unexplained "missing
8 to 20 s after a Find".

## Results: today's code (SIMULATED, 3 rooms per row)

_Runs in progress; table to follow._

- **rest**: lying still. **hand**: being moved. **game**: in Picture Moves.
- **Missed**: wands not listed within 6.3 s of a scan. Each controller scans every 6.5 to 13.5 s,
  which is a busy room, not a typical one.
- **Full list**: seconds until every wand has been heard at least once. The app keeps rows between
  scans, so this is what a teacher sees after pressing Refresh repeatedly.
- **One controller with held wands is the worst list.** With 8 controllers a list fills up from
  replies to the others' scans.

## Fixes tried in a throwaway copy, ranked (SIMULATED)

_Runs in progress; table to follow._

## Is the simulator trustworthy?

_Runs in progress; table to follow._

## Step 1: existing devtests on the unmodified tree

| Test | Result |
|---|---|
| test_status_timing.py, test_wand_cards.py, compile_check.sh | pass |
| test_deploy_changed.py | fails: `deploy` has no `_remote_hashes` |
| test_dial_code_link.py | fails: `CodeLink` has no `arm` |
| test_joint_display.py | fails: several checks |
| test_joint_wand.py | one check fails: needs `origin/Chat_to_Tap_Doggle`, not in this clone |
| test_wand_copies.py | fails: `splat_api.py` differs from the SplatCompanion copy |
| test_wand_espnow_code.py | fails: expects a `MockWand/lib` path |
| icon_panel.mjs | fails: `ChatBroadcast/js/ledicons/iconPanel.js` not found |
| chatbroadcast_flow.mjs | fails: no icon named "ready", and three other checks |
| role_state.mjs | one check fails: the role list now includes `splat` |

## Run it

From `Bag3/Code`:

- `python3 tools/devtests/test_room.py`: the 27 rooms, about a minute. Exits 1 today, because the
  problems above are real failures. `--fix drain` applies a trial fix to a temporary copy.
- `python3 tools/devtests/room_bench.py`: the bench comparison, under a minute.
- `python3 tools/devtests/test_roomsim.py`: checks of the simulated radio, seconds.


