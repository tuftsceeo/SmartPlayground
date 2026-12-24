---
title: Splat command map, and audit of the Splat rules against the current driver
date: 2026-12-23
status: report only; no driver, game, knowledge, check or Simulator file was changed
base: September_2026 at e4c994b1
related:
  - Bag3/Code/known_issues/2026-12-03-splat-soundoff-alltasksoff-mute.md
  - Bag3/Code/known_issues/2026-12-04-splat-pairing-and-sleep.md
  - Bag3/Code/Experiments/JointPlanHardwareRun/2026-12-03-splat-soundoff-report.md
---

# Splat command map and knowledge audit

## 1. Summary

**Not aligned.** The live Bag3 driver is sound on the main point: it never sends `soundOff` or
`allTasksOff`. The rules around it are a mix of your decisions, tested facts and debugging leftovers.

The most important mismatches:

1. **"Never hold, time or stop a note" is stale.** An agent wrote it on 2026-12-03, about 5 hours before
   the mute was found (`6e20058d`). You reported a held note working later that day (test H1).
2. **Splat Piano does not do what you want.** It plays about 0.3 s whatever the release does. Its reset
   and 150 ms wait predate the mute fix. No test shows they are needed.
3. **The 1 second limit is a real rule of yours,** from 2026-12-02. It conflicts with holding a note until
   release. The Simulator's room test enforces it. You need to choose (section 6, question 1).
4. **The Simulator plays wrong pitches.** It still has the old note numbers. Seven of the eight notes
   sound wrong. Middle C is right only by luck.
5. **The Simulator does not model the mute.** After `soundOff` it still plays notes.
6. **ChatBroadcast's checks have a hole.** They do not check action names in the Splat file, and they do
   not refuse `soundOff`, `allTasksOff` or `.link`.
7. **A muted Splat stays muted.** Nothing in the Bag3 driver clears a mute left by a Bag2 device or old
   firmware. A note game on that Splat is silent until an animal sound plays.
8. **The companion README still describes the old stop** (`noteOff` + `soundOff`).

**Two points where the evidence does not agree with itself:**

- You said on 2026-12-23 that `soundOff` mutes **all** sounds. On 2026-12-03 you reported hearing animal
  sounds straight after `soundOff` (tests C3 and R2). Both agree that notes are muted.
- With the old driver, `soundOff` and `allTasksOff` were sent **before** the first note, and you still
  heard that first note (`2026-12-03-splat-soundoff-report.md:35`). In test C1 a `soundOff` silenced everything after it. The gap was about 0.25 s in
  the first case and 1.5 s in the second. The mute may take time to act. That is a guess.

Neither point changes the rule: never send them.

## 2. The command map

### How to read it

- **Bytes** are hex. Bracketed bytes are arguments, in the order they are sent.
- **Sequences** come from running the current code against the simulated Splat in
  `SplatCompanions/tests/compboot.py`. They show what we send, not what a Splat does.
- **Test names** (C1, R2, H1 …) are rows in
  `Experiments/JointPlanHardwareRun/joint-hw-run results.md`, called "results" below.
- All clean note tests used **one Splat**, on 2026-12-03, unless stated.
- **Driver function** names are in `SplatCompanions/lib/ble_splat.py:510-574`.

| Command | Bytes | Arguments | Driver function | Sent by (`splat_api.py`) | What the Splat does | Evidence | Status | Safe to use |
|---|---|---|---|---|---|---|---|---|
| noteOn | `00 40 [n] [o] [v] [i]` | note, octave, velocity, instrument. The Python order differs: `noteOn(note, velocity, octave, instrument)` | `noteOn` :566 | `note()`, `play()` | Starts a note. It sounds until noteOff | results: scale rows 102-103; F2; H1 | Confirmed by user. Meaning of velocity and instrument: Unknown | Yes, with the current values |
| noteOff | `01 40 [n] [o] [v] [i]` | Same four bytes as the noteOn | `noteOff` :571 | `note()` (previous note), `note_off()`, `off()`, `sound()`, `poll()` timer | Ends the note. Does not mute | H1: "note holds while pressed, stops on release". One earlier failure with the old note bytes: see section 3, row 5 | Confirmed by user | Yes |
| playSound | `00 20 [index] [vol]` | sound index, volume | `playSound` :534 | `sound()`, `play()` | Plays a built-in sound. Clears a mute. `vol` seems to set the overall volume | R2, R3, C3, C4 | Confirmed by user. Overall volume: inferred from C3 and C4 | Yes. Avoid index 1 (harsh noise, R2) |
| setVolume | `01 10 [vol]` | 0-255 | `setVolume` :531 | `poll()`, once per connection | Sets loudness. Does not unmute. 0 is quiet, not silent | R1, C4, V0; you, 2026-12-23 | Confirmed by user | Yes |
| **soundOff** | `02 00` | none | `soundOff` :513 | **Nothing in live Bag3 code** | Mutes all later notes until a playSound. Survives a power cycle. It, or allTasksOff, also seems to cut off a playing sound | C1, C3; results line 29 (cut-off meows); you, 2026-12-23 | Confirmed by user. Whether animal sounds are muted: reports conflict | **Never** |
| **allTasksOff** | `04 00` | none | `allTasksOff` :519 | `off()`, only if `OFF_SENDS_ALLTASKS` is True. It is False (:97) | Mutes all later notes until a playSound | Test T, second run | Confirmed by user | **Never** |
| setLEDs, all 14 | `01 50 FF 3F [r] [g] [b]` | red, green, blue | `setLEDsON` :543 | `color(name)`, `play()` | Sets every LED | Colour rows in results; colours set by eye (`9d7ce95a`) | Confirmed by user | Yes |
| setLEDs, some | `01 50 [low] [high] [r] [g] [b]` | LED bit mask, low byte first; then colour | `setLEDs` :548 | `color(name, part)`, `waiting()`, ID code | Sets only the LEDs in the mask | LED layout and ID code runs, 2026-12-02/03 (`JointPlanHardwareRun/results.md`); splatecho, 2026-10-01 | Confirmed by user. The exact left/right halves: Assumed (`splat_api.py:46`) | Yes |
| allLEDsOff | `03 00` | none | `allLEDsOff` :516 | `off()` | Turns the LEDs off. Notes still play afterwards | F2 and H1 sent it before every note | Confirmed by user, only as part of a sequence. Never tested alone | Yes |
| readSwitches | `05 00` | none | `readSwitches` :522 | `poll()`, every 150 ms | Asks for the button state. Does not stop notes | F2 and H1 ran with it on; replies seen on benches | Seen in logs only; notes unaffected: Confirmed by user | Yes |
| keepAlive | `01 00` | none | `keepAlive` :510 | `poll()`, every 60 s | Meant to stop sleep | None | Unknown | Yes. No harm seen |
| identifySplat | `00 10` | none sent. A missing argument is possible | `identifySplat` :528 | Nothing in Bag3. Bag2 sends it on connect | Unknown | None | Unknown | Untested |
| readBattery | `06 00` | none | `readBattery` :525 | Nothing | Unknown | None | Unknown | Untested |
| playRecordedSound | `01 20 [index] [vol]` | index, volume | `playRecordedSound` :537 | Nothing | Unknown | None | Unknown | Untested |
| LEDsOff | `04 20 [low] [high]` | LED bit mask | `LEDsOff` :540 | Nothing | Unknown | None | Unknown | Untested |
| playLEDSequence | `01 60 [seq] [r] [g] [b] [dur] [loops]` | as named | `playLEDSequence` :556 | Nothing | Unknown | None | Unknown | Untested |
| flashLEDs | `01 70 [low] [high] [r] [g] [b] [dur] [n]` | as named | `flashLEDs` :561 | Nothing | Unknown | None | Unknown | Untested |

### Note bytes in use

All eight send velocity `FF` and instrument `10`. You heard this scale as "perfect" (results line 102).

| Name | note, octave | Name | note, octave |
|---|---|---|---|
| `note_c`, `playnote` | 1, 4 | `note_g` | 10, 4 |
| `note_d` | 3, 4 | `note_a` | 13, 4 |
| `note_e` | 6, 4 | `note_b` | 15, 4 |
| `note_f` | 7, 4 | `note_c_high` | 1, 5 |

### Exact sequence for each `splat_api.py` call

Times are ms from the first write. Two writes are always at least 50 ms apart.

| Call | Writes |
|---|---|
| `off()`, no note playing | `03 00` |
| `off()`, note playing | noteOff; +50 `03 00` |
| `note("note_c")` | `00 40 01 04 FF 10`; +400 `01 40 01 04 FF 10`, sent by `poll()` |
| `note()` while a note plays | noteOff for the old note; +50 noteOn |
| `note("note_c", hold=True)` | noteOn; noteOff at +3000 if nothing stops it sooner |
| `note_off()` | noteOff. Nothing if no note plays. Always returns None |
| `sound("cat")` | `00 20 13 FF`. If a note plays, noteOff goes first |
| `color("turnred")` | `01 50 FF 3F FF 00 00` |
| `color("turnred", "inner")` | `01 50 55 15 FF 00 00` |
| `color("turnoff")` | `01 50 FF 3F 00 00 00` (not `03 00`) |
| `play(["cat", "note_c", "turnred"])` | playSound; +50 noteOn; +100 setLEDs; +451 noteOff |
| `play(["turnred", "note_c", "cat"])` | setLEDs; +50 noteOn; **+100 noteOff**; +150 playSound. The note is cut to 50 ms |
| `waiting("turnblue")` | inner ring off; +50 one LED on. Then every 450 ms: that LED off, next LED on |

### Automatic writes

| When | Writes |
|---|---|
| First `poll()` after every connect | `01 10 FF` (setVolume). Never a playSound, so a mute stays |
| Every 150 ms while connected | `05 00` |
| Every 60 s while connected | `01 00` |
| Game start (`mini_splat.py:191`) | `off()` |
| Game end (`mini_splat.py:152-155`) | `off()`, then 3 setLEDs for the ID code |
| Find Me during a game (`main.py:151-160`) | `sound("cat")`. This also clears a mute |

### Splat Piano, one press (`SplatCompanions/splat_piano.py`)

The writes are the same for a 100 ms, 600 ms or 2500 ms press:

| Time after the press | Write | From |
|---|---|---|
| 0 | `03 00` | `pad.off()` :98 |
| +150 | noteOn | after `sleep_ms(150)` :99 |
| +200 | setLEDs, all | `color()` :102 |
| +470 | noteOff | `_stop()` :106 |
| +520 | `03 00` | `_stop()` |
| +570 | noteOff again | `_stop()` :39 |
| +620, +670 | LEDs off, inner ring on | idle hint :91-92 |

The note starts 150 ms late and lasts about 320 ms. Three presses 200 ms apart gave only **two** notes.
A trial version with no reset and no sleeps gave three. It is not in the repo.

## 3. Rules and claims

**Verdicts:** Keep (user decision), Keep (supported), Stale, Unproven, Contradicts the driver.
"Mute-confounded" means the test may have run on a Splat that was already muted.

### Notes and sound

| # | Rule or claim | Where | Origin | Verdict | Proposed change |
|---|---|---|---|---|---|
| 1 | "Never hold, time or stop a note (no sleeps or timers around it, no `off()` for it)" | `ChatBroadcast/knowledge/devices/splat.md:56` and its copies (section 4) | Agent, `6e20058d`, 2026-12-03 12:22 local. The mute fix is `343782b4`, 17:29. Kept on 12-04 as a demo default: "not offered to generated games for the demo" (`2026-12-demo/2026-12-04-fix-everything-plan.md`, R16) | **Stale** as a fact about Splats. "No sleeps" is still good advice: a sleep stops `poll()` | See wording A below |
| 2 | `note()` lasts about 0.4 s and stops itself; call it once per press | `splat.md:55`; `splat_api.py:89` | Agent, `c53ffa01` | Keep (supported): F2 | None |
| 3 | A note off within 1 s; no Splat sound longer than 1 s | `JointPlanHardwareRun/results.md:113`; `splat_api.py:84`; `Simulator/py/room.py:35, 71`; `test_companion.py:764, 801-802` | **You, 2026-12-02**: "a sound longer than a second is just painful". Said after the fog-horn tone (row 5) | User decision, now **in conflict** with yours of 2026-12-23. Also contradicts `HOLD_MAX_MS = 3000` | Question 1. Then make the room test allow a held note up to the agreed limit |
| 4 | Held note: stop on release, or after 3 s | `splat_api.py:90-93` | `5d7fc3b9`. You heard hold and release (H1). The 3 s value has no recorded source | Keep (user decision) for hold. 3 s: Unproven choice | Set the maximum from question 1 |
| 5 | "A held note droned on hardware and `noteOff` alone did not reliably stop it" | `SplatCompanions/README.md:51-52`; `main.py:55`; `DemoGames/splatgame/README.md:12-13`; `JointPlanHardwareRun/games/splatsoak_splat.py:9` | One event, 2026-12-02 (`results.md:111`). You heard a long loud tone after the Find Me chime | **Unproven for today's driver.** Not mute-confounded, since the note was heard. But it used the old bytes (note 0-7, velocity 127, instrument 17). No log of the bytes is in the repo. H1 and both scales contradict it with today's bytes | Replace with: "On 2026-12-02 one note with the old bytes did not stop on noteOff. With the current bytes noteOff has worked (H1)." |
| 6 | A note stops with `noteOff` + `soundOff`; `off()` sends `soundOff`; `OFF_SENDS_ALLTASKS` is True | `SplatCompanions/README.md:49-51` | `c53ffa01`, `6e20058d` | **Contradicts the driver** | "`poll()` sends `noteOff` after `NOTE_MS`. `off()` sends `noteOff` (if a note plays) and `allLEDsOff`. Neither sends `soundOff` or `allTasksOff`." |
| 7 | `OFF_SENDS_ALLTASKS` switch | `splat_api.py:94-97, 285, 293-294`; `test_companion.py:879-888` | Added to compare with and without, `6e20058d` | **Stale.** Its only effect if used is a mute | Remove the switch and its test |
| 8 | "reset so the note plays again": `off()`, then 150 ms | `splat_piano.py:98-99`; `tests/games/splat_piano.py:51-52`; tested as "the user's failing game" in `test_companion.py:833-854` | In the game before the mute was found. `6e20058d` describes it at 12:22 local; the fix was at 17:29 | **Stale, very likely.** The old `off()` was itself sending the mute. But every *heard* piano run had this step, so "not needed" is not proven by itself. The chat-made piano of 12-04 called `note()` with no reset, and you reported three Splats "all doing the same note", so notes did play | Remove. Confirm with test 1 |
| 9 | 30 ms sleep after the note | `splat_piano.py:101` | Same debugging period; Bag2 code has the same sleep | **Stale.** The driver already spaces writes by 50 ms | Remove |
| 10 | Send noteOff twice "so a lost write cannot leave the note sounding" | `splat_piano.py:31-39` | `a1dfd703`, 2026-12-04 01:01 local. No test behind it. The later write test logged every write acknowledged | **Unproven.** It also calls `pad.link` directly, which games are told not to do | Remove, once a refused noteOff is retried (section 9). The maximum length does **not** cover a refused stop |
| 11 | Fixed 250 ms note, release ignored | `splat_piano.py:4-5, 21` | `dbb274ea`, 2026-12-04 01:33 local, after red and blue Splats "misbehaved" with held notes (`SplatWriteAck/README.md:18`). What was heard is not recorded | **Contradicts your 2026-12-23 decision.** ChatBroadcast also describes it as "plays its own note while pressed" (`examples.js:138`) | Press: `note(hold=True)`. Release: `note_off()`. See question 3 first |
| 12 | "Splat button notifications corrupt the note engine" | `Bag2/Code/Splat Companion/ble_splat.py:161, 223`; quoted in `2026-12-03-splat-notes-report.md:21` | Bag2, `ac497a04`, 2026-03-13 | **Stale, mute-confounded.** That file sends `allTasksOff` on every release (:279), which would mute the next note. F2 and H1 play notes from presses | Mark as probably explained by the mute. Drop as a design input |
| 13 | The extra stop writes may land next to a new note and cut it off | `docs_and_design/2026-12-03-splat-diff-summary.md:102` | A guess before the fix | **Stale** | Add "superseded by the mute finding" at the top |
| 14 | The mute's cause and the recovery (a quiet cat, then `setVolume(255)`) | known issue 2026-12-03 | C1, T, C3, C4 | Keep (supported) | Add: survives a power cycle (you, 2026-12-23). Add the two conflicts in section 1 |
| 15 | "Whether a Splat power cycle clears it is untested" | known issue 2026-12-03, lines 25-26 | True on 12-03 | **Stale** | Replace with your report |
| 16 | "The old values (0..11, 127, 17) were never heard on a bench Splat" | `splat_api.py:55-56`; `b8e1d11e` | Agent | **Unproven.** The fog-horn chime used those bytes and was heard, on a different Splat. Raw notes with them were silent on 12-03 (results line 32) | "Not used: results were inconsistent." |
| 17 | `sound()` stops a note first, "so the note's automatic stop cannot cut the sound short" | `splat_api.py:211-212` | `c53ffa01`, when the stop included `soundOff`, which does cut sounds | **Unproven** now that only noteOff is sent. Harmless | Keep the code. Reword the comment |
| 18 | ".play([...]) takes any mix of these" | `ChatBroadcast/js/prompt/buildRequest.js:81`; `splat.md:47` | Agent | **Contradicts the driver** for a note followed by a sound: the note is cut to 50 ms | "Use one note or one sound in a `play()`, not both." |
| 19 | setVolume is sent on every connect | `splat_api.py:76, 141-143` | `93af5cca`, V0 | Keep (supported) | None. One companion still has the bench file `/splat_volume.txt` (`DEVICE_VERSIONS.md:112`), so games other than Splat Piano are quiet on it. Delete that file |

**Wording A**, for `splat.md:55-57`:

> Sounds: `note(name)` plays a short note (about 0.4 s) and stops by itself. To play a note for as long
> as the Splat is pressed, call `note(name, hold=True)` on the press and `note_off()` on the release. The
> companion stops a held note after N seconds if the release is missed. Call `note` once per press, not
> every loop, and put no sleep before or after it. `off()` also turns the lights off, so use `note_off()`
> to stop only the note. `sound(name)` plays an animal sound. To be quiet, play nothing: there is no
> silence command. Never use `pad.link`.

Also add `note(name, hold=True)` and `note_off()` to the table at `splat.md:47`.

### Lights, connection and timing

| # | Rule or claim | Where | Origin | Verdict | Proposed change |
|---|---|---|---|---|---|
| 20 | Never leave the Splat dark in a game; use `waiting()` | `splat.md:50-53, 123`; `splat_api.py:98-101`; `room.py:37` | Recorded as yours, 2026-12-03 (`splat_api.py:100-101`, `SplatCompanions/README.md:56-57`). I found no quote of your words, only these notes | **Keep (user decision)** | None. The built-in `jumpin` breaks it: dark at start and after each release (`jumpin.py:45, 74`) |
| 21 | "The companion starts the game only when its Splat is connected" | `splat.md:36`; `SplatCompanions/README.md:119-120` | True until 2026-12-04 | **Contradicts the driver.** A game now starts with no Splat and one can join later (`mini_splat.py:195-199`; a passing test covers it) | "`splats` is never `None`, but the Splat may not be connected yet. Check `pad.connected` and draw the lights again when it becomes True." |
| 22 | 50 ms between writes: a Splat "occasionally drops a command that arrives 20-30 ms after the previous one" | `splat_link.py:37-41`; `SPLAT_GAME_AUTHORING_GUIDE.md:28`, marked "[measured]" | `2632164f`, 2026-10-01. The run notes say you reported some Splats not lighting and late or missing sounds. I found no log of a 20-30 ms test | **Unproven.** Not mute-confounded: it was about lights and animal sounds. But the hub had a weak radio signal in the same period. A 100 ms test on 12-04 did not cure the problem it targeted | Keep 50 ms. Reword: "50 ms is a cautious choice; the real limit is not measured." The bench on `claude/super-splat-bench` can measure it |
| 23 | keepAlive every 2.5 s | `2026-12-03-splat-soundoff-report.md:58`; `2026-12-03-splat-notes-report.md:15`; results line 71 | True on 12-03. Changed to 60 s that evening (`9d7ce95a`) | **Stale** as current fact; correct as history | None in the reports |
| 24 | "Splat held a connection for minutes without one" (reason for 60 s) | `splat_api.py:103` | `9d7ce95a`. No log cited | **Unproven.** `readSwitches` runs every 150 ms, so a linked Splat is never without traffic. The interval probably does not matter | "readSwitches already gives constant traffic; keepAlive is a spare." |
| 25 | Splats sleep after about 2 min with no Bluetooth traffic | known issue 2026-12-04 | You, 2026-12-03 | Keep (user report) | Note that a linked companion always sends traffic. The risk is an unlinked Splat |
| 26 | Splats pair first come, first served | known issue 2026-12-04; `splat.md` | You, 2026-12-04 | **Keep (user decision)** | None |
| 27 | One light split at a time (inner/outer or left/right) | `splat.md:59-60` | Agent | Keep (supported): the two splits share LEDs | None |
| 28 | The companion turns the Splat off after the game | `splat.md:60` | Agent | Keep (supported) by the code | None |
| 29 | Each Splat gets its note from one decider; never from a MAC or ID byte | `game_patterns.md:159-173` | 2026-12-04 piano run and the shared-ID known issue | Keep (supported). The `ccr/relaxed-ride-24ngbc` review records one gap: the others must also announce themselves (MG-10) | Follow MG-10 |
| 30 | Splat Companion "Never run on hardware" | `SplatCompanions/README.md:10, 19` | True in November | **Stale.** 8 were updated on 2026-12-04 | Update the status line |

### Checks, Simulator and tests

| # | Rule or claim | Where | Verdict | Proposed change |
|---|---|---|---|---|
| 31 | "A Splat game naming an action outside that list is refused at send time" | `AGENTS.md`, "Shared libraries"; `splatActionCheck.js:2-3` | **Contradicts the code.** Names are checked in the wand file only (`upload.js:123-131`, `app.js:2882-2889`). A Splat file with `note("note_zz")` passed | Check the Splat file too |
| 32 | `soundOff`, `allTasksOff` and `.link` in a game | `upload.js:133-136` | **Gap.** A Splat file calling both mute commands passed | Refuse all three, with a plain reason |
| 33 | Note numbers 0, 2, 4, 5, 7, 9, 11 | `Simulator/js/splats.js:39-42` | **Contradicts the driver.** F plays as G. D, E, G, A, B and high C all play as middle C. Middle C is right only because it is the fallback | Copy the driver's numbers |
| 34 | The Splat model test compares note **names** only, and uses note 0 | `Simulator/tests/js/splats.test.mjs:17-28, 46-56` | **Locks in the error** | Compare values, as it does for colours |
| 35 | `soundOff` and `allTasksOff` clear the current sound | `Simulator/js/splats.js:206-213` | **Contradicts the evidence.** The next note still plays | Keep a "muted" state; block notes until a playSound |
| 36 | A Splat note always sounds for 250 ms | `Simulator/js/panels/splats.js:291` | Contradicts the driver for held notes | Stop the tone on noteOff |
| 37 | Room test: no `soundOff` or `allTasksOff` | `Simulator/py/room.py:36, 435-438` | Keep (supported) | None |
| 38 | Room test: noteOff within 1 s | `room.py:71, 423-433` | Follows row 3. A held-note game **failed** it: noteOff after 1688 and 3017 ms | Change with row 3 |
| 39 | A sent game named `splat_piano` is hidden by the built-in | `SplatCompanions/main.py:88-95`; `game_store.py:6-8` | Keep: deliberate | ChatBroadcast should warn. `gameName.js` does not reserve the name |
| 40 | The Splat Piano example is shown to the chat model | `ChatBroadcast/js/examples.js:134-146` | **Contradicts** `splat.md`: it holds, sleeps, calls `off()` and uses `pad.link` | Fixed by row 11 |

**No Splat rule needing change** was found in `policy.md`, `troubleshooting.md`, `platform.md` or
`simulator.md`.

### The planning documents on other branches

These are on `ccr/relaxed-ride-24ngbc`. I did not edit them.

| Document | Conflict |
|---|---|
| `DRIVER_FIX_PLAN.md:56` | It rightly removes the piano's sleeps, but says: "The 150 ms gap after a reset was added so the note replays. Keep it as a queue delay of 150 ms." This keeps a debugging leftover (row 8). Drop it unless test 1 says otherwise |
| `DRIVER_FIX_PLAN.md`, all | Does not mention hold until release, or the 1 s conflict |
| `README.md` and the 2026-12-22 known issue | No conflict. They already call the 50 ms spacing unproven |
| Bench tools (`claude/super-splat-bench`) | No conflict. They refuse both mute commands |

The planned fix for lost presses matters here. `poll()` keeps only the last button change
(`splat_api.py:153-156`), so a release can be lost and a held note would run to its maximum. This is a
possible cause of the 12-04 trouble. It is not proven.

## 4. Driver copies

> **Update, 2026-12-24** (`claude/splat-library-cleanup`). The tables below describe the code as audited.
>
> | Live Bag3 copy | `05 00 xx` replies read | `soundOff` / `allTasksOff` | `off()` |
> |---|---|---|---|
> | `SplatCompanions/lib/` | Yes | Removed; codes refused | Removed |
> | `Bag3/Code/lib/ble_splat.py` | Yes | Removed; codes refused | Never had one |
> | `Stations/SplatCompanion/Companion/` | Yes | Removed; codes refused | Still in its `splat_api.py`, used by its own games |
> | `Wand Module/lib/splat_api.py` | No driver here | None | Removed |
>
> Not changed: Bag1, Bag2, `Live_Page/`, `wand_backups/` and `Experiments/`.
>
> **Seen on hardware** (`claude/super-splat-bench-results`, commit `e6bad6e9`): with the button held for
> 10 s, every reply said pressed (`05 00 0F`), and after each release every reply said up. The low 4 bits
> also take partial values; any non-zero value is a press. One message joined a reply and a change
> (`05 00 02 03 00 02`). These are bench recordings; the changed driver itself has not run on hardware.

### `splat_api.py`

| Copy | Live? | Note bytes | Hold and `note_off()` | soundOff / allTasksOff |
|---|---|---|---|---|
| `SplatCompanions/lib/` | **Yes. The only one that runs Splats** | Current | Yes | `allTasksOff` behind the False switch |
| `Simulator/vendor/lib/` | Yes, in the Simulator. Identical, made by `Simulator/tools/sync_sources.py` | Current | Yes | Same |
| `Live_Page/Simulator/vendor/lib/` | Yes, on the website. Identical | Current | Yes | Same |
| `Wand Module/lib/` | Not run. Only the source of action names for `sync_splat_actions.py` | **Old** (0-11, 127, 17) | No. A note plays until the next note or `off()` | None |
| `Stations/SplatCompanion/Companion/` | No, historical | Old | No | None |
| `Experiments/SplatAuthoringRows/wand/lib/` | No | Old | No | None. Also old colours and 2.5 s keepAlive |
| `JointPlanHardwareRun/backups/W-862EA8/lib/` | No, a backup | Old | No | **Sends `allTasksOff`** in `off()` |

`AGENTS.md` calls the Wand Module copy the source of truth. That holds for names and colours. It is wrong
for note values. `tools/devtests/test_wand_copies.py` already fails, because it expects the wand and
Station copies to match; they differ in one error message.

### `ble_splat.py`

Every copy **defines** `soundOff()` and `allTasksOff()`. In Bag3 only the switch above can call one.

| Copy | Compared with `SplatCompanions/lib/` |
|---|---|
| `Experiments/SplatAuthoringRows/wand/lib/`, and the W-862EA8 backup | Identical |
| `Bag3/Code/lib/`, `Stations/SplatCompanion/Companion/lib/` | Same commands. Prints every send error |
| `Experiments/SplatWriteAck/lib/` | Same commands. Asks for an acknowledgement |
| `wand_backups/` (two) | Identical to Bag2's |
| `Bag2/Code/lib/` | Same command bytes. Older connection code |

### Copies of the knowledge

| Copy | How it is made | Has the stale lines? |
|---|---|---|
| `ChatBroadcast/knowledge/` | Source | Yes |
| `Live_Page/ChatBroadcast/` | Copied from the source by hand (`c950b19d`). Identical today | Yes |
| `CoderKit/skill/knowledge/`, `skill/priming.md:1306`, `skill.zip`, `skill/kit/coderkit.js`, `artifact/coderkit.js` | Generated by `CoderKit/tools/build_skill.mjs` | Yes |

Fix the source, rebuild CoderKit, then copy to `Live_Page/`.

## 5. Proposed changes, in order

Each item can be approved on its own. Nothing here has been started.

1. **Knowledge.** Replace the note rule with wording A. Fix the "Splat is connected" line (row 21) and
   the `play()` line (row 18). Rebuild CoderKit. Needs questions 1 and 2.
2. **Splat Piano.** Hold until release or the maximum. Remove the reset, both sleeps and the second
   noteOff. Needs questions 1 and 3. Run test 1 first.
3. **Send checks.** Refuse `soundOff`, `allTasksOff` and `.link`. Check action names in the Splat file.
   Warn when a game is named Splat Piano.
4. **Simulator sound.** Correct the note numbers, model the mute, and end the tone on noteOff. Make the
   test compare values.
5. **Room test and driver comment.** Replace the 1 s limit with the agreed one.
6. **Retry a refused noteOff** (section 9). Do this before or with item 2.
7. **Driver tidy-up.** Remove `OFF_SENDS_ALLTASKS` and the `allTasksOff` branch, with its test. Correct
   the comments in rows 16, 17, 22 and 24. Make `note_off()` return True or False, like the other calls.
8. **Documents.** Correct `SplatCompanions/README.md`, `splatgame/README.md`, `main.py:55` and the mute
   known issue. Mark `2026-12-03-splat-diff-summary.md` as superseded. Correct `AGENTS.md` on note values.
9. **Optional: clear an old mute.** Needs question 4.
10. **Optional: `jumpin`.** Use `waiting()` so it is never dark.
11. **Live site.** Copy the approved ChatBroadcast and Simulator changes to `Live_Page/`.

### Bag2, separately

Bag2 is fielded. Any change needs a hardware test before merge.

| File | Sends | Effect |
|---|---|---|
| `Bag2/Code/Splat Companion/main.py:119-124` | On every release: noteOff, `allLEDsOff`, **`soundOff`** | Mutes later notes. Animal sounds were heard after a mute on 12-03, so sound-only cards would seem fine |
| `Bag2/Code/Splat Companion/ble_splat.py:279` | **`allTasksOff`** on release | Mutes. This file is wand code under the wrong name; `main.py` needs `lib/ble_splat.py` instead |
| `Bag2/Code/Splat Companion/ble_splat.py:351` | **`soundOff`** when idle | Mutes |
| `Bag2/Code/Splat Companion/main.py`, on connect | `identifySplat` | Unknown |

- **Smallest fix:** delete the `soundOff` call at `main.py:124`.
- **Side effect:** an animal sound would no longer be cut off on release.
- **Shared Splats:** a Splat used with Bag2 arrives at a Bag3 companion already muted.
- **Not muting:** `Live_Page/If_Splats/` defines both commands but never calls them.

## 6. Open questions and small tests

### Questions for you

1. **How long may a held note last?** Your 2026-12-02 rule says 1 s. Your 2026-12-23 rule says until
   release or a maximum. The driver has 3 s.
2. **May games made in ChatBroadcast use held notes,** or only Splat Piano?
3. **What did the red and blue Splats do on 2026-12-04,** just before the note was fixed at 250 ms? The
   notes say only "misbehaved". It matters because hold was dropped then.
4. **Should a companion clear an old mute when it connects?** It would play a quiet cat each time.
5. **Does an animal sound play on a muted Splat?** You reported that it did on 2026-12-03 (C3). On
   2026-12-23 you said all sounds are muted.

### Small tests

One Splat, full volume. First play an animal sound, so the Splat is not muted. No test sends `soundOff` or
`allTasksOff`.

| # | Test | Settles |
|---|---|---|
| 1 | Play the same note 5 times: 0.4 s on, then the next at once, with no reset. Count the notes heard | Rows 8 and 9 |
| 2 | Press and hold for 2 s, 10 times, using `hold=True` and `note_off()` only. Then repeat on a second Splat. Does every note stop on release? | Rows 4, 5 and 10; hold has been heard on one Splat only |
| 3 | Leave a Splat linked and idle for 5 minutes, then press it | Rows 24 and 25 |
| 4 | Run the spacing bench on `claude/super-splat-bench` | Row 22 |

### Evidence that is missing

- No byte log exists for the 2026-12-02 fog-horn tone.
- No log exists for the 20-30 ms dropped-command claim.
- No record says what was heard on 2026-12-04 with held notes on several Splats.
- The logs for the first 2026-12-03 note tests (`splat-audio-*`, `splat-note-t*`) are not in the repo.
- The results file says all early 12-03 tests went to a Splat that was not on the bench. But you reported
  its colours and ten meows in the first of them, so that correction is too broad. I used none of those
  tests as evidence for or against noteOff.

## 7. How this was checked

- **Sequences:** a script booted the real companion `main.py` on the simulated Splat and recorded every
  write. It is not in the repo.
- **Room test:** run on a held-note game and on one that sends both mute commands.
- **Send checks and Simulator model:** run under Node with the driver's own note bytes.
- **Existing tests:** `test_companion.py`, the Simulator's companion, room and Splat model tests, and the
  Splat and send check tests all pass. They pass with the errors above in place.
- **History:** traced with full git history, since the integration branch is squashed.

## 8. Does the library need `off()`?

You asked for this to be considered. This section gives the facts. It decides nothing.

### Who calls it

Only live callers are listed. "Both" means stop the note and clear the lights.

| Caller | Where | Needs |
|---|---|---|
| Game start | `SplatCompanions/mini_splat.py:191` | Lights cleared, so no ID code is left. No note should be playing |
| Game end | `mini_splat.py:154` | Both. A game can end in the middle of a held note |
| Splat Piano, before a note | `splat_piano.py:98` | Nothing, if the reset is a leftover. `note()` already stops the old note |
| Splat Piano, stop | `splat_piano.py:35` | Both. The idle hint then redraws the lights |
| `jumpin`, start | `jumpin.py:45` | Lights only, and the runtime has just cleared them |
| `SplatGroup.off()` | `splat_api.py:390-396` | Calls each Splat's `off()` |
| Simulator companion | `Simulator/py/companion_host.py:85, 208` | Same as game start and game end |
| Simulator drawing model | `Simulator/js/splats.js:156, 171` | A separate "off" action, not this function |
| Tests | `test_companion.py:825, 848, 853, 882, 1009`; bench game `tests/games/splat_piano.py:35, 51, 58, 62` | They test `off()` itself, or copy the piano |
| Knowledge | `splat.md:47` lists it; `:51-52` says it stops `waiting()`; `:56` says not to use it for a note | The template does not call it |
| Example and demo games | none | `splatgame` and both saved chat-made pianos do not call it |

Historical code in `Stations/SplatCompanion/` and `Experiments/` has its own copies and callers.

### Would `note_off()` plus `color("turnoff")` cover it?

**In our code, yes, for every caller above.** Both ways send noteOff, then one lights command, and both stop
`waiting()`. `note_off()` alone does not stop `waiting()`.

| | `off()` | `note_off()` + `color("turnoff")` |
|---|---|---|
| Lights command | `03 00` (allLEDsOff) | `01 50 FF 3F 00 00 00` (all 14 set to black) |
| Evidence | Sent in the fixed piano, F2. You reported "splat lights off" on 2026-12-02 | Used for the piano's hint and `jumpin`'s release. I found no report about it alone |

**Is there a difference on the Splat?** Unknown. `03 00` might also stop a built-in light sequence. We never
start one. No test compares the two.

### What `off()` does not do

- **It does not stop an animal sound.** `sound("cat")` then `off()` sends only `00 20 13 FF`, then `03 00`.
- **Nothing safe does.** The only commands seen to cut a sound also mute. A new sound replaces the old one
  (`SPLAT_GAME_AUTHORING_GUIDE.md:30`). Sounds are short: 0.5 to 1 s.
- **It does not clear a mute,** and it does not disconnect the Splat.

### What would break if it were removed

- **The runtime and Simulator callers above,** until they are changed.
- **Splat Piano and `jumpin`,** until they are changed.
- **Stored games that call it.** The game would stop with an error at that line. The knowledge has listed
  `off()` since 2026-12-02, so some stored games may use it. I cannot see what is on hubs or companions.
- **Tests** listed above.

A middle way exists: leave `off()` in the driver so old games run, and take it out of the knowledge.

## 9. Lost stops: three more checks

Run off-device on the current driver.

**1. A refused noteOff is never sent again. Confirmed.** `_note_off()` clears its record before it writes,
and ignores the result (`splat_api.py:256-262`). I made the first noteOff fail. The log showed noteOn, then
nothing for 6 s. The 3 s maximum did not help. A later `off()` sent only the lights command. If the timed stop
at 3 s is the one refused, the result is the same. No committed log shows a refused write, so this is a
weakness, not a known cause.

**2. No evidence of a lost write was found.** The second noteOff was added "so a lost write cannot leave the
note sounding". The write test logged every write acknowledged (`SplatWriteAck/README.md:18-20`). The
early 12-03 logs had no `[ERR]` lines (results line 34).

**3. Could the second noteOff have covered a button release that we missed?** Not directly: it is only sent
after a stop was already triggered. Can a release be missed for long? It depends:

| Case | Result |
|---|---|
| Several changes between two polls | The last one is reported, so the final state is right. A short press can be lost |
| The release message is lost, link up | **Corrected 2026-12-23:** nothing corrected it in the code audited here. A real Splat answers `readSwitches` with `05 00 xx`, and the driver only read messages starting with `03`, so every reply was dropped. The simulated Splat wrongly answered with `03`. Fixed on `claude/splat-library-cleanup`: the replies are read, and two in a row, at least 300 ms after the last button message, correct a lost press or release. Bench replies took about 104-148 ms (`claude/super-splat-bench-results`, commit `ecdc2c9e`) |
| The game stops polling | Nothing is reported until it polls again. The piano's sleeps add about 0.2 s |
| **The link drops while the button is held** | **The release is never reported.** The state is reset on reconnect (`splat_link.py:205-206`). The note runs to its maximum. If the link is still down then, the stop is not sent at all (`splat_api.py:258-259`) |

So with the link up and the game polling, a missed release should last well under a second **once the replies are read (see the correction in the table)**. In the code audited here it lasted until the note's maximum. A dropped link is
the case that needs your maximum. Whether a Splat stops its own note when the link drops is unknown.

The 2026-12-02 fog-horn tone had no button involved, so a missed release cannot explain it.

**Suggested change:** keep the record until the noteOff is accepted, and try again from `poll()`. Also send a
pending noteOff after a reconnect.
