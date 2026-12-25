# Radio loss: status note

Branch `claude/lossy-room-test`, from `design-2` at 16d69238 (not moved).
**SIMULATED:** everything below. **HARDWARE:** none run.

## Result

| Target | Result (simulated, 40 runs of 60 s per game and level) |
|---|---|
| No rule failures at 5% loss | Met: 0 of 200 runs |
| At 15%, two deciders sort themselves out within 3 s | Met: no two deciders in 200 runs. In `hotpotato`, two wands held the potato together for at most 1.2 s (20 runs) |
| 0% works as before | Met: 0 of 200 runs fail (before: 7 of 200: 5 Splat Colors, 2 `hotpotato`) |

No existing rule was changed. A "one holder" rule was added on 2026-12-25 (below).

Failed runs out of 40, before → after:

| Game | 0% | 5% | 15% | 30% |
|---|---|---|---|---|
| `vote` | 0 → 0 | 11 → 0 | 31 → 0 | 39 → 0 |
| `splatgame` | 5 → 0 | 5 → 0 | 8 → 0 | 8 → 0 |
| `hot_potato` | 0 → 0 | 0 → 0 | 1 → 0 | 15 → 0 |
| `hotpotato`, with the "one holder" rule | 2 → 0 | 8 → 0 | 13 → 0 | 26 → 1 |
| `twodisplays` | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |

Messages per second, whole room, at 0% loss, before → after: `vote` 2.2 → 3.3, `splatgame`
2.7 → 9.6, `hot_potato` 6.7 → 6.7, `hotpotato` 1.3 → 2.0, `twodisplays` 4.3 → 7.5.

Harder conditions, after the fix (30 runs of 60 s each):

| Condition | Failed runs |
|---|---|
| 15% loss in 500 ms bursts, all games | `vote` 2, `hot_potato` 1, others 0. Longest dispute 0.8 s |
| 5% loss, up to 100 ms delay, 10% duplicates, all games | 0 |
| 5% loss, one device switched on at 20 s, all games | `hot_potato` 1 (slow stop), others 0 |
| 15% loss, the device in charge switched off at 30 s (`vote`, `hot_potato`, `splatgame`) | `hot_potato` 1 (slow stop), others 0 |

- **Slow stop:** a `hot_potato` wand ended 1.14 s after stop (limit 1 s), because stop came while it played its
  tune. Not caused by loss: the original game did the same in 1 of 30 runs (1.02 s). Not fixed.
- **Takeover after switch-off:** at most 4.1 s for `vote` and `hot_potato`, and 6.0 s for `splatgame`, whose wand may
  be busy celebrating for 2 s.

## What already failed (step 1, code untouched)

- Simulator: 99 Python and 16 JavaScript tests passed.
- `DemoGames/tests/run.sh` failed at `splatgame`: two wands decided at 0% loss. It depends on timing;
  4 of 4 reruns of that game passed. The tests after it, run separately, passed.

## The test (step 2)

`Simulator/py/room.py` has new options: `--loss`, `--burst`, `--delay`, `--dup`, `--late`, `--leave`,
`--seed`, `--seeds`, `--log`. The default is still 0% loss. The room now runs on a simulated clock,
so a seed always gives the same run. `Simulator/README.md` describes the options. Start and stop
messages are never lost in the test, because the real controllers send them with a radio receipt.

## Why vote broke (step 3)

The suspected cause is right. The display's "about every second" is 25 loops, which is really
1037 ms, and the other display takes over after 2000 ms.

- **Two repeats missed in a row** always cause a takeover (3 × 1037 ms).
- **One missed repeat** leaves a gap of 2074 ms, just over the limit, so one can be enough.

From the log (seed 1, 15% loss): `icon1` misses `icon0`'s repeats at 48078 and 49118 ms, sends its own
at 50032 ms, and `icon0` sends at 50160 ms.

Two other faults do not need lost messages:

- **`splatgame`:** the wand in charge celebrates for about 2 s without sending, so the other wand took
  over. A following wand could also count past 5 presses and crash (`IndexError`).
- **`hotpotato`:** two wands could reach the same pass count and both keep the potato. The longest was
  28 s at 0% loss and 57 s at 15% (20 runs each). No rule caught this
  until "one holder" was added.

## Fixes compared on vote (step 4)

40 runs of 60 s each. "Changed" is lines added plus removed in `vote_icon.py`. "Late" switches on the
lower-`src` display at 20 s, 0% loss. Takeover: the display in charge is switched off, 15% loss.

| Fix | Failed 5% | 15% | 30% | 15% in 500 ms bursts | Late | Takeover median / max | Messages/s | Changed |
|---|---|---|---|---|---|---|---|---|
| Before: 1 s, 2 s | 13 | 31 | 39 | 35 | 40 | 1.5 / 2.5 s | 2.2 | – |
| A: wait 5 s | 1 | 1 | 8 | 5 | 40 | 4.5 / 5.5 s | 2.2 | 2 |
| B: every 400 ms, 2 s | 0 | 2 | 20 | 23 | 40 | 1.7 / 2.1 s | 3.6 | 4 |
| C: every 500 ms, 3 s | 0 | 0 | 7 | 8 | 40 | 2.8 / 3.0 s | 3.1 | 6 |
| D: ask before taking over | 1 | 1 | 6 | 8 | 40 | 2.6 / 3.6 s | 2.3 | 13 |
| E: C, and whoever is in charge stays | 0 | 0 | 6 | 10 | 0 | 2.2 / 3.0 s | 3.1 | 14 |
| **F: E, but wait 4 s (chosen)** | **0** | **0** | **0** | **3** | **0** | 3.2 / 4.0 s | 3.1 | 14 |

**Chosen: F.** It has the fewest failures everywhere. Its costs are about one more message a second
and a slower takeover: up to 4 s with nobody in charge if that device is switched off. It is
simple to write: one flag, one timer, no extra message.

## What changed in the games (step 5)

- **`vote`, `hot_potato`, `splatgame`:** fix F.
- **One-time messages** (a tapped card, a pass, `newvote`) are repeated until the state shows them, or
  for about 2–3 s. Splats send their total presses, so a lost message loses no press.
- **`hotpotato`:** on equal counts the lower `src` keeps the potato; the wand that cooked it says so for
  3 s more.
- **Tests:** six existing tests checked the old messages, so I updated them to the new ones
  (two each for `hotpotato`, `twodisplays` and `splatgame`). `run.sh` now also runs every game at
  5% and 15% loss.

## Limits

- Loss is random or in bursts. Real loss may differ, and simulated loops run faster than a real wand
  whose card reader blocks.
- **`splatgame` sends 3.5 times as many messages** (three Splats pressed every 1.7 s). A first version
  sent 13 a second and the wands fell behind, so its loop now runs every 20 ms. Check this one first
  on hardware, with many Splats.
- All files of a game must be updated together. An old `twodisplays` or `splatgame` file does not
  work with a new one.
- In `vote`, the wand that taps `newvote` repeats it as long as no display is on.

## The "one holder" rule (added 2026-12-25)

No two wands may hold the one thing (the potato) for more than 3 s at once. A game opts in with one
comment line in its wand file, naming the variable that is true while the wand has it:
`# room test: one holder = holding`. `hotpotato` and `hot_potato` have the line; other games skip the
rule. A chat-made game is not checked unless its file has the line.

- The original `hotpotato` fails it (table above); the fixed one fails 1 of 40 runs at 30% loss, where two
  wands held the potato for 3.1 s.
- `hot_potato` never fails it, before or after the fix.

## Decisions and open question

1. **Add a rule "one holder at a time"?** Decided 2026-12-25: yes, done.
2. **Change `game_patterns.md`?** Decided 2026-12-25: not until the hardware check passes. The wording is
   ready below. Until then, chat-made games keep the 1 s / 2 s pattern that failed.
3. **Is up to 4 s without a decider acceptable?** I think so: it only happens when a device is switched off (up to 6 s in `splatgame`).

## Proposed wording for `ChatBroadcast/knowledge/game_patterns.md`

**1. Replace the "Messages can be missed" bullet:**

> - **Messages can be missed.** The device in charge repeats its whole state every 500 ms, by the clock
>   (`ticks_ms`), not by counting loops. Anything that happens once (a card, a press, a pass) is also
>   repeated: about 3 times a second for 2 s, with a number `"k"` that goes up each time, so
>   receivers skip repeats. To count presses, send the total, not "one press".

**2. In Pattern B, replace** `if role == "caller" and frame % 20 == 0:` **with a 500 ms timer**, and in
Pattern E and the notes section change "last 2 s" to "last 4 s".

**3. Replace the bullets and code of "One decider among several":**

> - Every message a deciding device sends carries `"src"` (as now).
> - After its start signature a deciding device listens for half a second, then takes charge unless
>   another one is. The one in charge stays in charge; a device that joins later copies it.
> - If two are in charge at once, the one with the higher `src` stops.
> - A device takes over only after 4 s of quiet (8 missed repeats). Never use 2 s.
> - Do not block for more than 2 s while in charge; send the state just before a celebration.

```python
SAY_MS = 500      # the device in charge repeats its state this often
LEAD_MS = 4000    # quiet this long: another device takes over
...
in_charge = False
lead_at = time.ticks_add(time.ticks_ms(), 500 - LEAD_MS)   # listen half a second first
said_at = 0
while True:
    msg_type, data, mac = enow.poll()
    now = time.ticks_ms()
    if msg_type == "raw" and isinstance(data, dict) and data.get("type") == "<slug>":
        s = data.get("src", 0)
        if s and (s < me or not in_charge):
            lead_at = now                    # that device is in charge
            state = data.get("e")            # copy its state
    in_charge = time.ticks_diff(now, lead_at) >= LEAD_MS
    if in_charge:
        # decide here (random picks too), then:
        if time.ticks_diff(now, said_at) >= SAY_MS:
            said_at = now
            enow.broadcast({"type": "<slug>", "e": state, "src": me})
```

## Commands

```sh
cd Bag3/Code/DemoGames
python3 ../Simulator/py/room.py vote --loss 0.15 --seeds 40 --run-ms 60000
python3 ../Simulator/py/room.py vote --loss 0.15 --seed 1 --run-ms 60000 --log /tmp/vote.log
```

## One hardware check to do (not run yet)

Two wands, two displays, the `hot_potato` files from this branch:

1. Tap `leader` on one wand and start a round. Both displays should show the same picture, and only
   one wand should hold the potato.
2. Switch off one display during a round, wait 5 s, and keep passing. Play should continue.
3. Repeat, switching off the other display, so that the one in charge has been off once.
