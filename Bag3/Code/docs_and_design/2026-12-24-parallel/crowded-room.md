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

| Controllers | Wands | State | Missed per scan | Missed, with Find Me | Most missed in one scan | Full list, median / worst | Find Me over 8 s or never | Find Me never (within 40 s) | Sends timed out |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 10 | rest | 0% | 7% | 3 | 3 / 3 s | 0% | 0% | 0% |
| 1 | 10 | hand | 34% | 42% | 9 | 6 / 43 s | 75% | 0% | 0% |
| 1 | 10 | game | 0% | 0% | 0 | 3 / 3 s | 0% | 0% | 0% |
| 1 | 17 | rest | 0% | 7% | 2 | 3 / 3 s | 3% | 0% | 0% |
| 1 | 17 | hand | 52% | 51% | 17 | 20 / 45 s | 90% | 7% | 0% |
| 1 | 17 | game | 0% | 0% | 0 | 3 / 3 s | 0% | 0% | 0% |
| 1 | 30 | rest | 0% | 5% | 3 | 3 / 3 s | 4% | 0% | 0% |
| 1 | 30 | hand | 63% | 48% | 30 | 29 / 33 s | 96% | 22% | 2% |
| 1 | 30 | game | 0% | 0% | 0 | 3 / 3 s | 0% | 0% | 0% |
| 3 | 10 | rest | 0% | 15% | 5 | 3 / 4 s | 22% | 1% | 0% |
| 3 | 10 | hand | 10% | 13% | 9 | 12 / 21 s | 74% | 9% | 37% |
| 3 | 10 | game | 0% | 0% | 0 | 3 / 3 s | 0% | 0% | 0% |
| 3 | 17 | rest | <1% | 17% | 7 | 3 / 5 s | 30% | 5% | 6% |
| 3 | 17 | hand | 11% | 15% | 14 | 11 / 24 s | 86% | 31% | 37% |
| 3 | 17 | game | 0% | 0% | 0 | 3 / 3 s | 0% | 0% | 0% |
| 3 | 30 | rest | 10% | 15% | 15 | 6 / 46 s | 24% | 6% | 0% |
| 3 | 30 | hand | 11% | 16% | 14 | 13 / 40 s | 91% | 29% | 24% |
| 3 | 30 | game | <1% | 0% | 1 | 3 / 4 s | 0% | 0% | 0% |
| 8 | 10 | rest | 0% | 11% | 5 | 4 / 5 s | 44% | 3% | 3% |
| 8 | 10 | hand | <1% | 7% | 4 | 2 / 4 s | 79% | 21% | 60% |
| 8 | 10 | game | 0% | 0% | 0 | 2 / 3 s | 0% | 0% | 0% |
| 8 | 17 | rest | <1% | 13% | 6 | 3 / 5 s | 48% | 12% | 41% |
| 8 | 17 | hand | <1% | 5% | 4 | 4 / 10 s | 88% | 40% | 55% |
| 8 | 17 | game | 0% | 0% | 0 | 3 / 4 s | 0% | 0% | 0% |
| 8 | 30 | rest | <1% | 10% | 11 | 3 / 10 s | 40% | 16% | 50% |
| 8 | 30 | hand | 1% | 3% | 5 | 5 / 16 s | 95% | 59% | 74% |
| 8 | 30 | game | <1% | <1% | 2 | 3 / 5 s | 2% | 1% | 0% |

- **rest**: lying still. **hand**: being moved. **game**: in Picture Moves.
- **Missed**: wands not listed within 6.3 s of a scan. Each controller scans every 6.5 to 13.5 s,
  which is a busy room, not a typical one.
- **Full list**: seconds until every wand has been heard at least once. The app keeps rows between
  scans, so this is what a teacher sees after pressing Refresh repeatedly.
- **One controller with held wands is the worst list.** With 8 controllers a list fills up from
  replies to the others' scans.

## Fixes tried in a throwaway copy, ranked (SIMULATED)

| Change | New firmware on | Missed with Find Me: rest / held | Median full list, 1 controller, held | Find Me over 8 s or never: rest / held | Sends timed out: rest / held |
|---|---|---|---|---|---|
| Today | none | 12% / 11% | 27 s | 37% / 91% | 14% / 34% |
| **Wand reads all waiting messages each pass** (`drain`) | every wand; each updated wand gains on its own | 0% / 0% | 4 s | <1% / <1% | 0% / 0% |
| `drain` on every second wand | half the wands | 5% / 5% | 33 s | 17% / 45% | 6% / 18% |
| Wand replies once, not twice (`one_report`) | every wand | 11% / 9% | 20 s | 35% / 91% | 12% / 28% |
| Controller listens 12 s, not 6 s (`window12`) | controllers only | 11% / 10% | 15 s | 37% / 91% | 7% / 28% |
| Controller also lists replies to other controllers (`listen`) | controllers only | 11% / 10% | 15 s | 37% / 91% | 14% / 34% |
| Find Me sent one-to-one (`find_direct`) | controllers only | 10% / 10% | 27 s | 43% / 92% | 11% / 34% |

17 and 30 wands, 1, 3 and 8 controllers together, 2 rooms per case. The best fix is first.

- **`drain` is the only change that fixes lists, Find Me and sends together.** It is about 12 lines in
  `Wand Module/lib/espnow_manager.py`: `poll()` keeps reading, up to 12 messages, until it finds
  one the wand must act on, and skips other devices' `status_report`s.
- **It can be rolled out gradually.** With half the wands updated, the late and lost Find Mes and
  the timed-out sends fall by about half.
- **Controller-only changes help lists a little.** `window12` and `listen` shorten the time to a full
  list with one controller. "Missed" counts the first 6.3 s only, so it does not credit the longer window.
- **`find_direct` did not help**, because the message still waits in the wand's queue.
- **Adding `one_report` to `drain`** gained nothing and lost a little: one copy leaves no spare.
- **The app needs no change for this.** It already keeps rows from earlier scans and shows "Not heard".

**Does the ranking depend on my guesses?** No, in the 30-wand rooms tried (one room per case): 5 or
15 ms to read a message, 5% or 15% loss, or a controller loop of 20 ms instead of 6. With `drain`,
95% or more of Find Mes were answered within 8 s, at least 97% of sends worked, and scans missed
under 4%. Without it the same failures stayed.

## Is the simulator trustworthy?

**Yes for device lists, partly for sends.** `room_bench.py` replays the recorded command times on the
code from before `e2aa0aef` with 17 simulated wands, and scores both logs with the same function.
Average devices listed per scan, out of 17:

| Recorded test | EXISTING BENCH LOGS | SIMULATED, code before `e2aa0aef` | SIMULATED, today's code |
|---|---|---|---|
| One quiet controller | 17.0 | 17.0 | 17.0 |
| Polls every 2 s | 14.4 | 13.6 | 17.0 |
| Polls every 1 s | 6.5 | 7.0 | 17.0 |
| Polls every 0.5 s | 6.6 | 5.6 | 17.0 |
| Random polls, about 2 s apart | 15.1 | 15.2 | 17.0 |
| Random polls, about 1.3 s apart | 12.7 | 12.7 | 17.0 |
| Three controllers, busy | 15.6 | 15.8 | 17.0 |
| Finds and scans together | 12.5 | 12.9 | 15.5 |
| Scans only (`k1`) | 14.9 | 14.9 | 17.0 |
| Finds to real devices (`k3`) | 14.2 | 14.0 | 14.8 |

So in simulation `e2aa0aef` fixes repeated polling, but not the loss after a Find Me.

**Where it does not match, or is not proven**

- **Sends are too fast and too reliable.** Each device finishes about 2 s sooner than in the bench log,
  and the log's first quiet send (3 of 4 timed out) does not happen in the simulation. Real sends
  are probably worse than the table above.
- **Very fast polling (0.5 s)** loses about one device more than the log.
- **Not a blind prediction.** Loss (0.4%) and the two wand loop times were set from these same logs.
  The rest follows from the firmware.
- **Only 17 devices were ever recorded.** The 30-wand and 8-controller rows go beyond the evidence. No
  recording has wands being held or in a game.
- **All devices are wands here.** One recorded device was an Icon Display. Splat Companions are not included.
- **The Box's USB dropped during `k3`**; its later scans are left out of both sides.
- **The code before `e2aa0aef` has no claim card and no Picture Moves tag**, so it was not compared for claims or games.
- **An unclaimed wand obeys every controller**, by design. Rooms here claim all wands before the
  measured part, so mix-ups among unclaimed wands were not measured.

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

## Parked questions, with my recommendation

1. **Put `drain` in the Bag3 wand firmware?** Recommend yes, on its own branch, then a bench check with
   held wands before a classroom. Real message-reading time and memory use are unmeasured.
2. **Update controllers as well?** Recommend no for now; `drain` alone removed nearly every failure.
3. **Bench check to run first:** one controller, as many wands as you have, scan while they lie still and
   again while they are being moved. The simulation predicts far fewer devices listed in the second case.
   If that does not happen, the cause above is wrong.
