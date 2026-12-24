# Splat driver fix: written, partly tested on hardware

**Bag3 experiment: super splat companion.** Written 2026-12-22, updated 2026-12-24. The user approved the queue
work below (changes 1 to 4 and 6) on 2026-12-24. It is written on `claude/splat-library-cleanup` (`e3058286`), Bag3 only.
**Not yet verified on hardware: do not merge it until the user says it is** (user, 2026-12-24). Made-up taps on 4 real
Splats: 0 of 800 lost, old version 595 of 800 (`bench/runs/2026-12-24_161114_ab/`). Real presses and sounds are untested. `bench/ab_test.py` compares it with
the old driver; the prompt for that run is `bench/AB_LOCAL_PROMPT.md`. Names below are the old ones.

**Also found on the bench:** a Splat answers `readSwitches` with `05 00 <state>`, and the driver only read messages
starting with `03`, so polling never corrected a lost press or release. Fixed on that branch in `efda769b`.

**Approved by the user on 2026-12-23, done separately** on branch `claude/splat-library-cleanup`:
- `off()` is deleted from the driver, with no version kept for older saved games. Games use `note_off()`
  and `color("turnoff")`.
- `soundOff` is never used: it mutes the Splat, even after a power cycle. That branch removes it and
  `allTasksOff` from the live driver.
- A `noteOff` is kept and retried until it is accepted, and sent after a reconnect.
- Splat Piano holds until release, with no time limit. It stops if no button message arrives for 2 s. It has no "reset" and no sleeps.

Build the queue on top of that branch. Evidence:
`docs_and_design/2026-12-23-splat-command-map-and-knowledge-audit.md` on `claude/splat-knowledge-audit`.

**Goal:** no lost presses, and no colour or sound skipped by our code, for 1 to 12 Splats on one hub.

**Why now, if the hub replaces the one-to-one companions:** the hub uses the same driver. The fix can be
built and tested on today's companion hardware first, then moved to the hub.

## Problems

Paths are in `Bag3/Code/SplatCompanions/`.

| # | Problem | Where | Effect |
|---|---|---|---|
| 1 | `poll()` returns only the last button change (`events[-1]`) | `lib/splat_api.py` `SplatAPI.poll` | A press and release between two polls reads as a bare release. The press is lost |
| 2 | Each write sleeps until 50 ms after the previous one | `lib/ble_splat.py` `_write_command` | The whole loop stops, so problem 1 gets worse and ESP-NOW waits |
| 3 | A write the Bluetooth stack refuses returns False and is not retried | same | That colour or sound is lost |
| 4 | The group event queue holds 16 and drops the newest | `lib/splat_api.py` `SplatGroup.poll` | Presses lost with many Splats |
| 5 | Splat Piano sleeps 150 ms and 30 ms on each press | `splat_piano.py` | More blocking, on top of problem 2 |

Items SC-04 and SC-05 in `docs_and_design/2026-12-17-chatbroadcast-knowledge-alignment-v2.md` already
record problems 1 and 2. Simulated losses are in `README.md`, from `tools/tapsim.py`.

## Changes

**1. Report every button change, in order** (`lib/splat_api.py`)
- Each `SplatAPI` keeps its own list of changes. `poll()` returns the oldest, one per call.
- `SplatGroup.poll()` takes from each Splat in turn, so one busy Splat cannot hide another.
- When a list is full, drop the oldest press and release as a pair and count it. Never leave a press
  without its release.
- Each event keeps the time it happened, for games that compare who was first.

**2. Queue writes instead of sleeping** (`lib/splat_link.py`, overriding `_write_command`)
- `_write_command` adds to that Splat's queue and returns at once. If the queue is empty and 50 ms have
  passed, it sends immediately.
- `service()` sends at most one command per Splat per pass, once 50 ms have passed since the last.
- **Keep game commands in order, oldest first.** Do not reduce to the newest colour by default: that
  would itself skip colours in a fast sequence.
- **Shorten only a real backlog.** With more than 4 colour changes waiting (about 200 ms), drop the
  oldest that a later write to the same LEDs replaces. Count each one. Never drop a sound or a note-off.
- Switch reads and keepalives wait for game commands, but go out at least once a second.

**3. Retry refused writes** (`lib/splat_link.py`)
- Leave the command at the head of the queue and try again after 10 ms, 3 times. Then count a failure.
- Clear the queue when the link drops, except a `noteOff` for a note that is still playing. Send that
  first after a reconnect. A `noteOff` is never given up while the link is up.

**4. Time notes from when they are sent** (`lib/splat_api.py`)
- `NOTE_MS` starts when the note leaves the queue, not when the game calls `note()`.
- At game end the runtime clears waiting game commands, then queues `noteOff` and all LEDs to black.

**5. Remove the sleeps from Splat Piano** (`splat_piano.py`)
- Required, not optional: the queue only moves when `poll()` runs, so a game that sleeps holds it up.
- Done on `claude/splat-library-cleanup`. The 150 ms "reset" is very likely a leftover from before the mute
  was found, so do not carry it into the queue. A five-press hardware test should confirm.
- Check for other sleeps: `main.py` sleeps 120 ms on an idle press.

**6. Count what happens** (`lib/splat_link.py`)
- Per Splat: presses seen, debounced and delivered; commands sent, retried, replaced and failed; longest
  queue and longest wait. The bench reads these.

## What changes for games

- `color()`, `sound()`, `note()` and `play()` return True for "queued", not "sent".
- Game files keep the same calls. Generated games need no edits unless they sleep.
- **Exit paths need care.** Anything queued just before `close()` or a reset is lost. Add
  `flush(timeout_ms)` and call it where a game ends and the link then closes.

## Copies to keep in step

- `Simulator/vendor/lib/splat_api.py` matches `SplatCompanions/lib/splat_api.py` today. Update it too.
- `Wand Module/lib/splat_api.py` has already diverged (note values, instrument). Leave it, and report it.
- Run `ChatBroadcast/tools/sync_splat_actions.py --check`. No action names change.
- Afterwards, update SC-04 and SC-05 and the generated-game guidance they feed.

## Checks

1. `python -m py_compile` on each changed file.
2. `SplatCompanions/tests/test_companion.py`: passes today, must still pass. Add cases for a tap between
   polls, queue order, retry, backlog and `flush()`.
3. `tools/tapsim.py` with the real new driver in place of its built-in prototype: 0 % lost in every row.
   Note: the prototype's Splat Piano rows also leave out the 150 ms and 30 ms sleeps.
4. Hardware: the bench in `README.md`, old driver against new, on one Splat. Then a game played by people.

## Not fixed by this

- A Splat that ignores a command it has accepted.
- Two presses within 80 ms: the debounce treats them as one.
- ESP-NOW messages lost between hub and wands.
