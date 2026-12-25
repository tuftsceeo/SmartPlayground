# Bug Review: Splat driver, Splat Bar, ChatBroadcast 2.0

**Session:** Bug Review. **Date:** 2026-12-24. Nothing was fixed and no hardware was used.

| Part | Branch and commit | Report |
|---|---|---|
| 1. Splat driver | `claude/splat-library-cleanup` `9b3310b1`, results `claude/super-splat-bench-results` `15326696` | **ready** |
| 2. Splat Bar | `claude/splat-control-bar` `b85685ea` | **ready** |
| 3. ChatBroadcast 2.0 | `design-2` `16d69238` | **ready** |

**Branches that moved during the review:**
- **Bench results:** `5c556912` to `128c839f` to `15326696`, which is the commit reviewed.
- **Splat Bar:** `b85685ea` to `d44c13d6`, after Part 2 was published. Its note says B1 to B8 are fixed. **I have not checked those fixes or its new code** (`lib/bar_splats.py`, `bench/`, the new knob filter).

**Labels**
- **REPRODUCED:** the real code failed in a throwaway test off-device.
- **MODEL:** a simulation of rules or radio traffic, because the code is not written. The numbers are estimates.
- **READ ONLY:** found by reading.
- **HIGH** breaks play, a lesson or a send in normal use. **MEDIUM** needs a plausible situation. **LOW** is rare or small.

A second reviewer tried to disprove every finding. Only what survived is here.

---

## Part 1. Splat driver

Paths are in `Bag3/Code/SplatCompanions/` unless a longer one is given. **Owner: the driver branch**, unless named. No named session owns that branch or the Splat companion; Splat Testing is testing it.

**Nothing here has to stop the bench tests.** In simulated tests the new driver catches presses as well as the old one or better, and no new way to lose a press was found. S1, S6 and S7 are new on this branch; the rest were there before.

### Can a press be lost before it reaches the driver?

**Yes, and the driver can only repair part of it.**
- **What the log of the real presses shows** (run `2026-12-24_164706_press`, own pace, 117 presses seen by the game): 3 changes never arrived as a message, 2 releases and 1 press. The driver recovered all three from the Splat's answers.
- **What it cannot show:** the right side came twice in a row 6 times. Each is a left press that never arrived, or a double press. The log cannot tell them apart, and you reported that some very quick taps may have been too light.
- **Where it hurts:** quick taps. A press after a lost release is missed when it comes within about 0.4 s (S4).
- **MicroPython itself drops nothing:** Bluetooth events go straight to the driver, with no queue in between.

**What "0 of 800 lost" does not prove**
- The taps were injected on the board, above the radio. A press lost over the air cannot appear.
- Wand radio (ESP-NOW) was off and `main.py` was not running. The bench README does not say so.
- All taps lasted 60 ms, and one lost plus one extra press cancel out in the count.
- The real-press run used only the new driver, so there is no measured comparison with the old one.
- `press_test.py` can also hide a press the driver lost, not only invent one (`Bag3/Code/Experiments/SuperSplatCompanion/bench/ab_tester.py:87-90`). Its "0 lost" needs the check by hand, which was done for this run. Owner: Splat Testing.

### Bugs

**S1. MEDIUM, NEW, REPRODUCED. Taps made while a game loads are played into the new game.** `mini_splat.py:188-193`, `main.py:305-330`
- **Seen by a child:** the game starts with points nobody scored, an instant win, or a burst of notes.
- **Trigger:** a teacher sends a game and a child pats the Splat 3 or 4 times while it loads. 4 taps gave a score of 4 before anyone touched the running game. Up to 8 taps are kept and they never expire.
- **Not affected:** built-in games and games already installed, apart from their very short load time.
- **Smallest fix (tested):** in the start of `GameSplats`, read events until there are none: `while ctl.poll(): pass`.

**S2. MEDIUM, older, REPRODUCED. One error inside the Bluetooth callback kills the Splat connection until a restart.** `lib/splat_hub.py:178-218`; errors start at `lib/ble_splat.py:98`, `:120`, `:148`
- **Seen by a child:** the Splat never connects, or stops answering, until the companion is switched off and on.
- **Cause:** MicroPython removes the callback for good after any error in it.
- **Trigger:** any of these.
  - A malformed Bluetooth advert from any device nearby while the companion is searching. Normal adverts are fine. How common malformed ones are is not known.
  - Out of memory at the moment of connecting.
  - READ ONLY: a link that drops in the middle of connecting.
- **Smallest fix:** wrap the callback in `try/except` and count the errors.

**S3. LOW today, MEDIUM for the Splat Bar, older, REPRODUCED. A note's stop can be lost when a Splat leaves range.** `lib/splat_link.py:242-245`, `:331`
- **Seen by a child:** the Splat may keep sounding after it is back. Not known: a Splat may silence itself when its link drops, and then there is no fault (bench check below).
- **Trigger:** a held note while the link fades. The driver stops the note after 2.0 s, but the radio notices the loss only after about 2.6 s. The stop goes into the dead link and is not sent again.
- **Smallest fix:** always send one stop after a reconnect.
- **Also:** `README.md:61` and `:148` say the stop is never lost. That is wrong here.

**S4. LOW, older and much improved, REPRODUCED. After a lost release message, a quick next press is missed.** `lib/splat_link.py:106-109`, `lib/ble_splat.py:182-198`
- **Seen by a child:** one fast tap does nothing.
- **Trigger:** the release message is lost and the next press comes 100 to 250 ms later: always missed. At 300 to 400 ms: sometimes. From 500 ms: never. The old driver missed it at every gap up to 3 s.
- **How often:** in a simulation with releases lost at the rate in the log, 35 of 2400 quick taps (1.5 %).
- **Smallest fix:** count a second "pressed" message as a release and a press, but only if the latest answer said "up". On a real board this helps only partly, because an answer often does not come in time.

**S5. LOW until measured, older, REPRODUCED. Taps that arrive together after a radio pause merge into one.** `lib/splat_link.py:104`, `:113`, `:121-134`
- **Seen by a child:** two quick taps count as one.
- **Trigger:** a pause of 250 ms or more in the radio. No log shows one, but no log has ESP-NOW running.
- **Smallest fix:** none yet. Measure first (bench check below).

### Smaller bugs

| ID | Label | What happens and when | Where | Smallest fix |
|---|---|---|---|---|
| S6 | LOW, NEW, REPRODUCED | A color or sound set just before a game ends by itself mostly never reaches the Splat (color 6 of 30, sound 0 of 30). The Simulator shows it working. The chat guidance already forbids this, and no game in the tree does it. | `mini_splat.py:150-155`, `lib/splat_api.py:278-284` | Send waiting commands for about 200 ms when a game returns by itself, never on "stop" |
| S7 | LOW, NEW, REPRODUCED | The send check blocks some correct Splat games, such as `pad.play([TURN["red"], "note_c"])`. The teacher can only ask the chat to rewrite it. **Owner: Teacher App** | `Bag3/Code/ChatBroadcast/js/splat/splatActionCheck.js:43-51` | Check only strings that are list items themselves |
| S8 | LOW, older, REPRODUCED with forced timing | If a connection completes in the few ms in which the driver gives up (20 s), the Splat stays dead until a restart. | `lib/splat_link.py:336-344`, `:355-373` | Close or adopt a link that arrives late (not tested) |
| S9 | LOW, older, REPRODUCED | If the Bluetooth stack refuses one subscribe request, the Splat lights up but never reports a press. Unlikely with one Splat. | `lib/ble_splat.py:204-210` | Try again, or drop the link |
| S10 | LOW, older, REPRODUCED | After 6.2 days switched on without a press, presses are ignored until day 12.4. | `lib/splat_link.py:76`, `:138` | Do not compare against a very old press time |
| S11 | LOW, older, READ ONLY | "Find me" during a game ends the waiting light or a held note, and nothing restarts it. | `main.py:149-158`, `lib/splat_api.py:215` | Restart the waiting light afterwards |
| S12 | LOW, bench tool, REPRODUCED from the log | "23 of 24 colors seen" is a fault of the tool. The log shows 48 of 48. The old and new drivers still compare the same way. **Owner: Splat Testing** | `Bag3/Code/Experiments/SuperSplatCompanion/bench/benchlib.py:171` | `KEEP_S = 30` |

### Tests, and where they are too kind

- **Pass:** `test_queue` 25, `test_companion` 220, ChatBroadcast Splat checks 51, Simulator 125, bench tools 60, three devtests 77.
- **Fail, and also fail without this branch:** six devtests (`test_deploy_changed`, `test_dial_code_link`, `test_joint_display`, `test_joint_wand`, `test_wand_copies`, `test_wand_espnow_code`), `Stations/` `test_splat_companion.py`, and the DemoGames room `2026-12-04-splat-piano-game-v2`.
- **Too kind:** the fake Bluetooth (`Bag3/Code/tools/devtests/stubs/ubluetooth.py`) always delivers, notices a lost link at once, never loses or bunches a message, and survives an error in the callback. It hides S2, S3, S4, S5, S8 and S9.
- **1 to 12 Splats:** taps 150 to 400 ms apart gave 0 lost with 1, 2, 4 and 12 simulated Splats. At 80 to 150 ms, 3 of 7292 were lost.
- **For the Splat Bar, READ ONLY:** all Splats on one board share 24 send buffers. By arithmetic, one Splat that leaves range while it shows `waiting()` could fill them for 2.6 s, so others miss colors. Measure it (bench check below).

### Not reviewed in this part

- Memory use on the real board.
- ESP-NOW and Bluetooth sharing the radio, and the chip maker's closed radio code.
- Splat games written by the live chat model.
- `espnow_code.py`, `game_store.py` and `game_slots.py` were only skimmed. This branch does not change them.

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

---

## Part 3. ChatBroadcast 2.0

Paths are in `Bag3/Code/ChatBroadcast/` unless a longer one is given. **Owner: Teacher App**, unless named.

### Hub connection (Teacher App: read this first)

**None of these is new in design-2.** All were in the app before it. They were run in the real page in Chromium with a fake serial port that follows Chromium's own port rules. No hardware was used.

**What `origin/fix-hub-state` (`3cc36250`) already covers:** H1 and half of H4, tested by porting it by hand. It does not merge cleanly: 6 of 17 parts of its `js/app.js` change are rejected on design-2.

**H1. HIGH, REPRODUCED. Picking the hub while the page already holds its port locks the teacher out.** `js/device/serialAdapter.js:36-45`, `:107-136`; `js/app.js:3105-3136`, `:1204-1229`, `:1399-1408`
- **Seen by a teacher:** "Couldn't find a teacher hub — check the cable." every time, with the hub plugged in and running. Unplugging and replugging the hub gets out of it.
- **Trigger:** any of these.
  - The cable falls out. The teacher clicks Connect, sees the pop-up, plugs the cable in, clicks "Teacher hub" and picks the port. The app had already reconnected behind the pop-up.
  - The same, but the teacher cancels Chrome's list and tries again.
  - The cable drops and returns while the Send pop-up is open. The teacher presses Send while the hub is waking up, then picks the hub.
- **Cause:** `connect()` never closes the port the page holds, so opening it again fails. The cause was already recorded as M2 in `Bag3/Code/tools/devtests/hw_bench/logs/2026-12-05-send-hang/issue1-plan.md`, without a fix on design-2. The triggers above are new.
- **Smallest fix:** port the one on `fix-hub-state`: keep the port if it is the one already held, and close it whenever the link becomes idle or lost. Also close the connect pop-up when the app reconnects by itself.

**H2. MEDIUM, REPRODUCED. A Box send that fails leaves the hub stopped, while the app says "Connected".** `js/device/boxFirmwareInstaller.js:72-132`, `js/app.js:3588-3594`
- **Seen by a teacher:** program text in the pop-up, such as "OSError: 28". Wands get no games. About 15 s later: "Lost the teacher hub".
- **Trigger:** a write error on the hub during the send, for example full storage. No log I searched shows one.
- **Way out:** send again once the cause is gone, or connect, wait and restart the hub.
- **Smallest fix:** restart the hub after a failed send too, and show a plain sentence. Three conditions:
  - The restart gets its own `try/catch`, so it does not hide the first error.
  - The CrowPanel is resumed, not reset (`meta.resume`).
  - H5 is fixed as well, or its message appears here too.

**H5. MEDIUM, REPRODUCED. Every successful Box send also shows "disconnected — check the cable".** `js/app.js:1157-1165`, `:1417-1424`
- **Seen by a teacher:** "Sent!" and that warning at the same time, for up to 5 s. They may pull the cable or send again.
- **Trigger:** any Box send, because the Box restarts afterwards and its USB drops. The Dial only when its normal send fails.
- **Smallest fix:** after a send that worked, go to "rebooting" without the message, in both places. Start the 20 s restart timer there too, or a hub that never returns is not reported.

| ID | Label | What a teacher sees and when | Where | Smallest fix |
|---|---|---|---|---|
| H3 | LOW, REPRODUCED | A wand picked as "Teacher hub" may show "Connected", and Send then stops that wand. Only if a wand does not restart when Chrome opens its port (bench check below). | `js/app.js:1005-1031`, `js/device/bboxDeviceLink.js:119-131` | Refuse to send until the hub has said what it is |
| H4 | LOW, REPRODUCED | If the hub's port refuses its first open after a replug, the app stays on "Connect". Also when two other allowed boards were plugged in while the hub was out. Clicking Connect works. | `js/app.js:1204-1229` | `fix-hub-state` covers the second case. Add a retry after 1 s for the first |
| H6 | LOW, REPRODUCED | "Sending…" does not end if the hub stops reading its USB. No log shows this during a send. | `js/device/serialAdapter.js:303-332`, `js/app.js:1334-1337` | Limit each write to about 20 s. 5 s is too short: a Dial stall of over 15 s that recovered is in the logs |
| H7 | LOW, READ ONLY by the second reviewer | A refresh during a Box send leaves the hub stopped until it is restarted from a game screen. The window is about 1 to 14 s, by game size. The Dial is fine. | no `beforeunload` in `js/`; `js/app.js:3145-3156` | Ask before leaving during a send (same handler as A2). Do not restart a silent hub automatically: a busy one can be quiet for 30 s |
| H8 | LOW, REPRODUCED | "Send to devices": if the cable drops during the 6 s search, "Looking…" stays, even after a replug. Closing with X works. | `js/distribute.js:620-635` | End the search on both pages, and search again when the hub is back |
| H9 | LOW, REPRODUCED for the files | Send a game with a display part, remove that part, send again: the hub still hands out the old display or Splat file. **Owner: nobody** (Dial and Box firmware), and Teacher App for the Box send. | `Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware/game_upload.py:61-80`, `:118`; `bdial_server.py:353-354`; `Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py:465-475` | Delete the old parts on every re-send. For the Box, the app must do it in `pushPayload` |

**Tests:** 9 scripts, 156 checks, all pass. **Too kind:** the fake serial port in `tools/app_harness.mjs:314-345` opens and closes without ever failing, never blocks a write, and never reports an unplug or a restart. It hides H1, H4, H5, H6 and H7.

### Rest of the app

**None of these is new in design-2.** All were in the app before it, so they do not argue against merging it. Each was run in the real page in Chromium with a fake hub and fake AI replies.

**A1. MEDIUM, older, REPRODUCED. Send works while the second device's file is missing.** `js/app.js:3209-3222`, `:4235-4241`, `:4257-4265`
- **Seen by a teacher:** "Sent!", but the display or Splat has no game, and nothing says a part is missing.
- **Trigger:** a game with two devices. The chat writes one file per reply. Press Send while the second one is still being written, or after that second request failed with "Network error".
- **Partly guarded:** if the wand sends messages to the display, Send is refused. The reason it gives ("use the same message type in every file") is misleading, because the display file was never written. Knowledge Sync says it has corrected that message on its branch.
- **Smallest fix:** turn Send off while a reply is on its way. If the second request fails, remember it, say "The display part was not written", and refuse Send until it is there.

**A2. MEDIUM, older, REPRODUCED. Refreshing or closing the page loses unsaved work without asking.** No `beforeunload` handler exists.
- **Seen by a teacher:** the game, the chat and the typed text are gone.
- **Trigger:** make a game, do not save it, press refresh.
- **Smallest fix:** let the browser ask first, using the same test as `confirmUnsavedWork()` (`js/app.js:1661-1670`), and also while a reply is on its way.

| ID | Label | What a teacher sees and when | Where | Smallest fix |
|---|---|---|---|---|
| A3 | LOW, older, REPRODUCED | "See the code" on an old wand answer overwrites the display's file, if the display is the device showing. Send is then refused. The back arrow restores it. | `js/app.js:351-352`, `js/markdown.js:49` | Pass the device of that code block to `setCode` and `saveVersion` |
| A4 | LOW, older, REPRODUCED | "Save & Continue" while a reply is on its way saves the old version. The new answer is lost once another game is opened. | `js/app.js:1683-1693` | Cancel the reply and say the change was not made |
| A5 | LOW, older, REPRODUCED | Wi-Fi drops during a reply: half-written code stays in the chat above "Network error". | `js/app.js:4235-4241` | Remove the half message, as the other error paths do |
| A6 | LOW, older, REPRODUCED | A reply cut short without an error counts as complete. Half a game can be sent. Rare. | `js/app.js:4115` | Treat a missing stop reason like "too long" |
| A7 | LOW, older, REPRODUCED | Save does nothing and says nothing when the browser's storage is full. This takes hundreds of games. | `js/library.js:17`, `js/app.js:1800` | Catch the error and show a message |
| A8 | LOW, older, REPRODUCED | A game with only a display file says it needs a wand. | `js/app.js:3227` | Use `isRunnableCode()` there |
| A9 | LOW, older, REPRODUCED | Home during the guided questions drops the answers without asking. | `js/app.js:1628-1634` | Count running questions as unsaved work |
| A10 | LOW, older, REPRODUCED for the first two | A slow outside host leaves part of the page waiting with no message. Google Fonts: a blank page for 30 s or more (`index.html:7`). GitHub: the Unlock button does nothing (`js/app.js:296-298`). READ ONLY by the second reviewer: Icons tab, simulator and a stalled chat request. | as listed | Load the fonts without blocking; make Unlock work, or say "Loading", before the download ends |

**A10 depends on the school network.** A host that is refused quickly does no harm; only one that never answers does. Raise it if a school is known to drop these requests.

**Tests:** 22 ChatBroadcast scripts and the Simulator smoke test pass, and the three drift checks are clean. **Too kind:** the fake answers every outside host at once and always sends whole replies, so A1, A5, A6 and A10 can never show up.

### Not reviewed in this part

- Real hubs, USB timing, Windows and Mac port behavior, and a real school network.
- The CrowPanel, and the direct wand link beyond H3.
- Replies from the live chat model, touch screens, the Icon Maker's own page, and CSS in full.
- `prompt_eval` and four screenshot tools were not run.

---

## Bench checks worth your time, in order

**1. Do real quick taps get lost in normal play?** (S4, S5, and the 6 unexplained double presses)
- **Set up:** the companion started normally with its own `main.py`, and a hub switched on nearby. Splat Testing must first make its press tool run this way.
- **Do:** tap two Splats in turn as fast as you can for 1 minute, filmed. Once with the new driver, once with the old one.
- **Read:** the raw messages against the video, by hand.

**2. How badly does bar traffic delay Start?** (D1, before the relay is written)
- **Set up:** a spare ESP32 that sends about 7 broadcasts of 125 bytes a second.
- **Do:** pick up a wand near it, then press Start on the Dial. Repeat 10 times.
- **Decides:** whether wands near a bar need new firmware.

**3. Does a held note stop when a Splat leaves range?** (S3, 2 minutes)
- **Do:** hold a Splat so its note sounds, carry it out of range for 5 s and bring it back.
- **Decides:** whether S3 is a real fault.

**4. Does the knob's switch bounce?** (B2)
- **Do:** read the knob's status byte every 10 ms during 50 normal presses. Look for "clicked and pressed" on a press that has just begun.

**5. Does the hub come back after a replug?** (H4, H3)
- **Do:** unplug and replug the hub 10 times and count how often the app does not reconnect by itself.
- **Then:** pick a wand as "Teacher hub" and see whether the app says "wrong device" or "Connected".

**6. Does one Splat that leaves range disturb the others?** (Splat Bar)
- **Do:** connect 4 Splats that show `waiting()`, carry one away, and read `stats["failed"]`.

**After a fix, not before:** S1 (tap 4 times while a game loads) and H1 (cable out, Connect, cable in, pick the hub). Both are certain in the code, so testing them now adds nothing.

## Not reviewed at all

- **Splat Bar after `b85685ea`:** the fixes for B1 to B8, `lib/bar_splats.py`, `bench/` and the new knob filter.
- **Anything on real hardware.** Every result here comes from simulation, reading, or logs that Splat Testing saved.
- Each part above lists its own gaps.
