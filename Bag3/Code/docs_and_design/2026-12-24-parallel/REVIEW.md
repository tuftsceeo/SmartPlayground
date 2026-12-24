# Bug Review: Splat driver, Splat Bar, ChatBroadcast 2.0

**Session:** Bug Review. **Date:** 2026-12-24. Nothing was fixed and no hardware was used.

| Part | Branch and commit | Report |
|---|---|---|
| 1. Splat driver | `claude/splat-library-cleanup` `9b3310b1`, results `claude/super-splat-bench-results` `15326696` | in progress |
| 2. Splat Bar | `claude/splat-control-bar` `b85685ea` | **ready** |
| 3. ChatBroadcast 2.0 | `design-2` `16d69238` | in progress |

**Branches that moved during the review:** only the bench results, `5c556912` to `128c839f` to `15326696`.

**Labels**
- **REPRODUCED:** the real code failed in a throwaway test off-device.
- **MODEL:** a simulation of rules or radio traffic, because the code is not written. The numbers are estimates.
- **READ ONLY:** found by reading.
- **HIGH** breaks play, a lesson or a send in normal use. **MEDIUM** needs a plausible situation. **LOW** is rare or small.

A second reviewer tried to disprove every finding. Only what survived is here.

---

## Part 2. Splat Bar

Paths are in `Bag3/Code/SplatControlBar/` unless a longer one is given. **Owner: Splat Bar**, unless named.

The main programs of both boards and the relay do not exist yet, so nobody meets these today. They matter before that code is written.

### Bugs in code that exists

**B1. HIGH, REPRODUCED. After about 1 s without contact, the serial link can stay dead until a restart.** `lib/bar_link.py:218` (also `:115`, `:201`)
- **Seen by a child:** the bar shows a fault, or the Splats stop changing color and presses do nothing.
- **Trigger:** either of these.
  - A loose wire for 1.5 s from the Bluetooth board to the main board, with 4 Splats connected: dead in 25 of 25 runs, whatever the loop order. The other wire does the same while a game keeps sending colors.
  - One board busy for 1 s (800 ms for the main board), if its loop then sends before it calls `poll()`.
- **Cause:** HELLO goes out only when nothing else was written for 250 ms. The board that is still up keeps sending, so it never sends the HELLO that the other one waits for.
- **Smallest fix:** give HELLO its own 250 ms timer. All 760 test cases then recovered.
- **Test too kind:** `tests/test_link.py` recovers only because nobody sends anything during its outage.
- **Also:** `SPEC.md:87` uses the reset wire after "10 s of silence". The main board still hears messages in this state, so the rule must say "10 s with the link down".

**B2. HIGH if the knob's switch bounces (not measured), REPRODUCED. One press counts as two.** `lib/bar_knob.py:78-85`
- **Seen by a teacher:** a press opens the menu or undoes the pick. Holding 2 s does not stop the game.
- **Trigger:** one 0.3 ms bounce as the switch closes: wrong in 40 of 40 runs. The knob's firmware does not filter bounce, and its schematic shows no capacitor on the switch.
- **Smallest fix:** measure first (bench check below). If it bounces:
  1. Treat "clicked and pressed" as a missed edge only when the last read was "pressed".
  2. Drop the click flag when the last read, under 60 ms ago, was not pressed.
  3. Ignore changes for 30 ms after one.
  4. Set the resting state only on the very first answer, not after a dropout.
- **Do step 1 only together with the others.** Alone, it can turn a 100 ms knob dropout into "stop game, clear all".
- **Test too kind:** the fake knob gives only clean edges.

**B3. MEDIUM, REPRODUCED. A card whose first read fails is ignored for as long as it lies there.** `lib/bar_nfc.py:115-126`
- **Seen by a teacher:** the card does nothing until it is taken away for 1.5 s.
- **Trigger:** the first page read fails, for example while the card is still moving.
- **Smallest fix:** try 2 or 3 times before remembering the card. Forgetting it at once would report an unknown card every 200 ms.

**B4. MEDIUM, REPRODUCED. A game that follows the guide can lose nearly all its colors.** `GAMES.md:37` against `lib/bar_config.py:28` and `SPEC.md:79`
- **Trigger:** the guide allows one `tick()` a second, but the link gives up after 1000 ms. With 980 ms of work between ticks, 20 of 20 colors arrive. With 1000 ms, 1 of 20.
- **Smallest fix:** raise `LINK_SILENT_MS` to 3000 and change `SPEC.md:79` to match.

**B5. LOW, REPRODUCED. One I2C error switches the card reader off for 5 s.** `lib/bar_nfc.py:75-80`
- **Seen by a teacher:** the first card after switching on, or after one glitch, is ignored.
- **Smallest fix:** retry at once the first time, and wait 5 s only after a second failure.

**B6. LOW, REPRODUCED with a forced error. Running out of memory while writing the crash log skips the clean restart.** `lib/bar_watchdog.py:73`
- **Seen by a child:** the Splats are not released, and the board restarts up to 8 s later by its watchdog.
- **Smallest fix:** put the log call at line 73 in its own `try/except Exception`.

**B7. LOW, REPRODUCED. The test bar drops releases that the guide says are kept.** `tests/fake_bar.py:89` against `GAMES.md:25`
- **Effect:** if the real bar copies the fake, a Splat stays lit or a note keeps sounding. The two games written so far are not affected.
- **Smallest fix:** decide the rule, then make the fake match before the real bar is written.

**B8. LOW, REPRODUCED. The firmware steps fail in the Mac's default shell.** `BUILD_FIRMWARE.md:41-43`
- **Trigger:** zsh passes `$ARGS` as one word, and `make` stops with "Invalid BOARD specified".
- **Smallest fix:** write the arguments out in each command.

### Faults in the design, to settle before the relay is written

**D1. HIGH, MODEL. Bar messages can make wands miss or delay the Dial's Start.** `SPEC.md:48,55`, `CHANGES_NEEDED.md:10`, `Bag3/Code/Wand Module/main.py:1267-1316`
- **Seen by a teacher:** Start does nothing for seconds, or never works, on wands near a bar. The Dial still counts them as reached.
- **Cause:** each press and each release goes out 3 times to every wand in range. A wand on its idle screen reads about 2 messages a second, and messages that find its buffer full are dropped.
- **Who:** wands moved in the last 30 s. Wands lying still longer read faster and answer within about 1 s.

| Bar traffic | Start arrives after (median) | Start lost |
|---|---|---|
| 1 group, no presses | 0.3 s | 0 % |
| 1 group, a press every 5 s | 3 s | 0 % |
| 1 group, a press every 2 s | 12 s | 11 % |
| 3 groups, a press every second in each | 14 s | 43 % |

- **Smallest fix:** wands skip bar messages that are not for them inside `poll()`, with a limit per call. **This needs new firmware on every wand near a bar, which the plan says is not needed, so it is Jenn's decision.** Fewer repeats alone do not solve it.
- **Owner:** Splat Bar for the design. Nobody owns the wand code.

**D2. HIGH if built as written, READ ONLY. A restarted wand gets its Splats back, but they ignore it.** `SPEC.md:47,52,53`
- **Cause:** the wand counts its commands from 1 again and the bar drops them as old. The radio still confirms them, so the game is not told.
- **Smallest fix:** put a boot number in `bar_ask`, keep one sequence per wand, and restart it when the boot number changes. Treat the first press counts a wand hears as the starting point, not as presses.

**D3. MEDIUM, READ ONLY. One lost `bar_free` undoes the teacher's choice.** `SPEC.md:44,49,64`
- **Cause:** the 5 s sign of life is the same message as a request, so the wand takes back the Splats just freed with the knob.
- **Smallest fix:** the bar remembers freed request numbers and answers them with `bar_free`.

**D4. MEDIUM, READ ONLY. One child leaving can take the whole group's Splats.** `SPEC.md:49,53`, `CHANGES_NEEDED.md:7`
- **Cause:** no rule says who belongs to a group, or when its Splats are free.
- **Smallest fix:** the bar keeps a member list per group and frees the Splats when the last member goes.

**D5. MEDIUM, READ ONLY. A command or a point can be lost with nobody told.** `SPEC.md:36,47,48`
- **Cause:** the radio's confirmation does not mean the program read the message, and `bar_say` has no number or repeat. A color stays wrong, or a point is missed or counted twice.
- **Smallest fix:** `bar_state` and `bar_game` carry the last number received from each wand, and wands repeat until they see theirs. This needs D2's boot number.

**D6. MEDIUM, REPRODUCED. A bar game with no wand file does not show on the Dial or Box and cannot be sent.** `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py:601,848`, `Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py:664,899`
- **This answers the open question in `CHANGES_NEEDED.md:19`.** Pop-up is such a game: sending it returns `unknown_slug`.
- **Smallest fix:** list `_bar.py` files in the hub's game list, and send each device type only the file it has.
- **Owner:** nobody owns Dial and Box code.

**D7. LOW, READ ONLY. Two bars in one class can split a group** when one reply is lost in the 0.3 s wait. `SPEC.md:54`. *Fix:* a wand told of another bar for its group moves to it.

**D8. LOW, estimate. Eight long color names do not fit one message:** about 260 bytes against the limit of 240. `SPEC.md:40,47`. *Fix:* write the JSON without spaces, and limit by bytes instead of by count.

### Older bug found on the way (not from this branch)

**O1. LOW, REPRODUCED. A card lifted during reading can give a shortened game name,** such as `getcode:jum`. `Bag3/Code/SplatCompanions/lib/nfc_reader.py:346,430`. Usually it ends in "game not found". *Fix:* refuse text shorter than its stated length. **Owner:** nobody.

### Tests and what was not reviewed

- **Existing tests:** all 124 checks pass, on normal Python and on MicroPython v1.28.0 for desktop.
- **Checked and fine:** message checksums, resync and ordering on a clean wire, LED current limit and color order, knob counter wrap, I2C addresses, pins, firmware option names, and both games in 120 rougher runs with 1 to 12 Splats.
- **Not reviewed, because it does not exist:** boot order, memory before the radio starts, watchdog feeding during slow work, and which code owns the I2C bus.
- **Not checked:** a full firmware build, real radio timing, real switch bounce, and Bag2 wands near a bar.
