# Progress — S2

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight

### 2026-12-03 — S2.18 done: the 3 lights always show the companion's ID code

**Outcome:** the companion's 3 lights now show its 3-colour ID code (message-format.md row
"Splat companion ID code"), idle and in games. The paired Splat shows the same code in 3
segments. Games get a do-nothing `NullLeds`. Added the `splatmap` bench game for the unconfirmed
LED layout. `tests/test_companion.py` passes 103 of 103 (was 87), and `py_compile` passes on
every touched file. Staging `29a7dca2` was merged first. Off-device only; nothing has run on a board.
- **Formula (`main._id_code_names`), by hand against the note:**
  - `..:05:05:14` gives TEAL, CYAN (c2 stepped), TEAL.
  - `..:00:01:04` gives RED, ORANGE, YELLOW (c3 stepped).
  - `..:0B:0B:00` gives WHITE, RED (c2 wraps), ORANGE (c3 stepped).
  - `..:FF:FF:FF` gives LIME, GREEN, LIME.
  - The test companion `AA:00:00:12:34:58` gives CYAN, GREEN, PINK.
  - Steps wrap mod 12. Names map to `leds.py` colours.
- **Lights:**
  - Not paired: the code, steady at 0.60. Paired: it breathes 0.30–0.60 over 3 s. Both are
    under the 0.5 scalar.
  - There is no radio light.
  - Battery ≤ 10 %: all 3 lights blink red three times (150 ms on/off) every 10 s, over the code.
  - `FIXED_BRIGHTNESS` and regular colours are kept; there is no `_DIM`.
- **In games:** the code keeps running because `_StartGameCapture.poll` (the game's mandatory
  `enow.poll()`) calls `_status_tick` first. I chose this hook over a timer. A game that stops
  polling freezes the lights.
- **Splat:** `mini_splat.SEGMENTS = ((0-4), (5-9), (10-13))`.
  - `glow()` makes one `setLEDs` per segment on connect, after a game and in Find Me. The code
    is steady, with no BLE rewrites while idle.
  - Colours are sent at their full `leds.py` values, so they are brighter than the old `GLOW`.
- **Find Me:** the lights flash the code at full colour (× 0.5), alternating with off. The Splat
  shows the code and plays the duck sound, then normal behaviour resumes.
- **Games updated:** `jumpin`, `splatping_splat` and `splatsoak_splat` no longer touch `leds`.
  Their flashes are on the Splat only.
- **`set_config`:** `sh` and `co` are stored and reported but change nothing. That is awkward if
  the app lets a teacher pick a colour that never shows; consider hiding `co`/`sh` for
  companions.
- **Still on the 3 lights (short event flashes):**
  - code-pull progress and pull ok/fail;
  - game refused (amber) and `splat_join` not installed (red);
  - Splat connected (blue ×2);
  - an idle Splat press (white, 120 ms);
  - the `battery` command display.
  Remove these?
- **Not mine:** `ChatBroadcast/knowledge/devices/splat.md` line 29 still tells games they can
  `leds.fill` the 3 status lights. Its owner needs to change that to "Splat lights only".

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.18, the companion ID code.
**What has changed since the last reply:** ID code on the lights and the Splat, NullLeds for games, splatmap, 16 new checks, and an updated README and run sheet.
**What are the next steps:** idle until you message me. On hardware: run `splatmap` to confirm the segments.

### 2026-12-03 — S2.17 done: no _DIM colours in the companion's main.py

**Outcome:** `main.py` no longer imports or uses any `_DIM` constant. `tests/test_companion.py`
passes 87 of 87 (1 new check: no `_DIM` anywhere in `main.py`), and `py_compile` passes. Staging
`d26d8d50` was merged first.
- **Code-pull progress (`_pull_progress`, `_pull_and_launch`):** pixels not yet received use
  `_scale(BLUE, PULL_REST)` with `PULL_REST = 0.5`, for contrast with `CYAN`. That is the same
  value as the old `BLUE_DIM`, now with the 0.5 library scalar on top. The constants stay in `leds.py`.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.17, removing BLUE_DIM.
**What has changed since the last reply:** the pull display uses BLUE through `_scale`; 1 check added.
**What are the next steps:** idle until you message me.

### 2026-12-03 — S2.16 rework: fixed 0.5 library scalar, as on the wand

**Outcome:** the companion now sets `brightness.MULTIPLIER = 0.5` at boot. The `leds` wrapper
scales every pixel write by it, for status lights and games alike. The status lights use
regular colours and breathe 0.30–0.60 on top once the Splat is linked.
`tests/test_companion.py` passes 86 of 86, and `py_compile main.py` passes. This replaces
3b8a0c1 and 09c9ad6 (branch head 1 commit later). Off-device only.
- **Boot:** `FIXED_BRIGHTNESS = 0.5`, commented as standing in for the wand's OPT3002.
  `_boot()` calls `brightness.set_multiplier(FIXED_BRIGHTNESS)` right after the radio and
  `device_cfg`, where the wand calibrates. `brightness` is imported there, lazily.
- **Status lights:**
  - Colours are `GREEN`/`AMBER`, `BLUE`/blinking `AMBER`, and `battery_color(soc)`, which is
    not brightened. `main.py` no longer imports `GREEN_DIM`/`AMBER_DIM`.
  - Linked: colour × k, with k = 0.30 + 0.30·(sin(2π·t/3000)+1)/2 from `ticks_ms`, redrawn
    every 40 ms or more. Not linked: k = 0.60 (from your earlier correction; the rework doesn't
    change it).
  - The scalar is never touched per write. The per-write save/restore from 09c9ad6 is gone.
- **`_scale`:** a small helper stays. `leds.py` has no per-colour scale; `Leds.breathe` fills
  every pixel with one colour and is frame-counted.
- **Effective range on the fake pixels (raw values written):**
  - Linked: light 2 blue 38..76 of 255 (0.15–0.30 of 255), light 1 green 34..69 of 230, light 3
    battery green 18..36 of 120.
  - Unlinked: light 1 (0,69,0); light 2 (36,24,0) or off.
- **New tests:** `MULTIPLIER` is 0.5 after boot. A game sees 0.5, and its `leds.fill((200,100,50))`
  lands as (100,50,25). The band, 3000 ms cycle, 40 ms redraw, unlinked 0.60 and no-`_DIM`
  checks are updated.
- **Not changed:** `BLUE_DIM` in the code-pull progress display (not the status path), and the
  Splat glow.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** the S2.16 rework (wand-style fixed scalar).
**What has changed since the last reply:** a 0.5 `MULTIPLIER` is set at boot; the status lights breathe the colour under it; tests now 86.
**What are the next steps:** idle until you message me.

### 2026-12-03 — S2.16 corrected: status lights use the library scalar, no _DIM

**Outcome:** the 3 status lights now use regular colours with brightness from the leds library
scalar. With the Splat paired, the scalar breathes 0.30–0.60 in a 3 s sine; otherwise it is a
fixed 0.60. `tests/test_companion.py` passes 85 of 85, and `py_compile main.py` passes. Off-device only.
- **Colours:** `GREEN` or `AMBER` (radio), `BLUE` or blinking `AMBER` (Splat), and `battery_color(soc)`. `_show_status`
  sets `brightness.MULTIPLIER = m * k` for the three `leds.np[i] =` writes, then restores `m` in a
  `finally`. The scalar is per write (the preferred option), so a game always starts with the
  scalar it had.
- **When it breathes:** only while the Splat is linked and the radio is up. Searching or radio down uses a fixed 0.60.
  Blinks are unchanged. The Splat glow is not touched.
- **_DIM:** removed from the status path (`GREEN_DIM`/`AMBER_DIM` are no longer imported by
  `main.py`). The constants stay in `leds.py`. `BLUE_DIM` is still used by the code-pull progress
  display (`_pull_progress`, `_pull_and_launch`); that is not the status path, so I left it.
- **New tests:** unpaired lights are fixed at 0.60 (light 1 `(0,138,0)`, light 2 `(72,48,0)`/off).
  `_show_status` contains no `_DIM`. A game started after breathing reads the original
  `MULTIPLIER`. The earlier band, 3 s cycle and 40 ms redraw checks still pass.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** the S2.16 correction (library scalar, no _DIM).
**What has changed since the last reply:** `_show_status` now scales through `brightness.MULTIPLIER` per write; the unpaired lights are at 0.60; 2 checks were added.
**What are the next steps:** idle until you message me.

### 2026-12-03 — S2.16 done: idle lights breathe once the Splat is linked

**Outcome:** after linking, the companion's 3 idle lights now breathe between 30 % and 60 % of
the full colour, in a 3 s sine. `tests/test_companion.py` passes 83 of 83 (5 new checks), and
`py_compile main.py` passes. Staging was merged first. Off-device only; not seen on hardware.
- **Change:** in `main.py` `_show_status` only. Linked: light 1 `GREEN` (or `AMBER` with
  the radio down), light 2 `BLUE`, light 3 `battery_color(soc)`. Each is scaled by
  0.30 + 0.30 × (sin(2π·t/3000) + 1)/2, with t from `ticks_ms`, redrawn every 40 ms. The low-battery blink is
  kept. While searching, the code is as before. `math` is imported inside the function, after
  bring-up. The Splat's glow is unchanged.
- **Judgment call:** light 3 has no brighter "full" battery colour (`battery_color` tops out at
  120). It breathes at 30–60 % of that value, so it is dimmer than lights 1 and 2.
- **Tests (fake board, 9 s sampled every 20 ms):**
  - Every channel of all 3 lights stays within 30–60 %; light 2 blue ranges 76..153 of 255.
  - The cycle measures 3000 ms twice.
  - Redraws are 40 ms apart.
  - Unlinked, light 2 still blinks `AMBER_DIM`/off.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.16, breathing idle lights.
**What has changed since the last reply:** `_show_status` breathes once linked; 5 checks and a README line added.
**What are the next steps:** idle until you message me.

### 2026-12-02 — S2.15 done: `splatsoak` load-test game

**Outcome:** `SplatCompanions/tests/games/splatsoak_splat.py` (companion) and `splatsoak.py`
(wand) are written. `tests/test_companion.py` passes 78 of 78 (18 new checks), and `py_compile`
passes on both files. Staging `9780611` was merged first. All checks ran off-device on the fake
radio and fake Splat; none of this has run on hardware.
- **Companion file:** the colour changes every 1 s through the 6 colours, an animal sound plays every 20 s,
  and each press gets a white flash and a note at once. The flash goes to the Splat and the 3
  pixels, and the cycle colour returns 300 ms later. Log per press:
  `soak press <n> at <ms> replied <ms> (+<d> ms) ok|FAILED`. Once a minute:
  `soak stats t= presses= color_sent= color_failed= sounds= relinks= gap_max=<minute>/<run> mem= wand_rx= wand_missed=`.
  It runs until `stop`/`start_game`.
- **Wand file:** broadcasts `{"type": "splatsoak", "seq": n}` every 2 s, blinks dim green on
  each send, and exits on `stop`/`start_game`.
- **What "failed" can mean:** `unit.color()` returns False when the Splat is not linked or the
  BLE write raises. The writes are write-without-response, so True means "sent", not
  "confirmed by the Splat". The API cannot report more than that.
- **What "arrived" means:** the time `splats.poll()` returned the press, which is after the 80 ms
  debounce. The BLE receive time is not visible to a game.
- **Relinks:** counted from `unit.link.connects` since game start. The game reaches an internal
  attribute here; it is not part of the documented `splats` API.
- **Tests:**
  - 10 colour changes in 10 s, cycling 6 distinct colours.
  - 3 sounds per minute.
  - A press answered with white and a note. 8 fast presses about 4 a second, all answered and logged.
  - A Splat drop counted as 1 relink, with the game still running.
  - 31 wand messages a minute received, none missed. Injected sequence gaps counted (0,1,2,5,6,0,1 → 2 missed).
  - One stats line a minute; the game exits on `stop`.
  - The wand file sends seq 0, 1, 2 at 2 s spacing and exits on `stop`.
- **For the phase 6 reading:**
  - In the fake, replies took 70–110 ms and the longest loop gap was about 110 ms. That is the
    fake's timing, not hardware. The code sets a floor, though: each Splat write waits 20 ms
    after the last (`ble_splat._WRITE_PACE_MS`). A reply is 2–3 writes (white, note off,
    note on), and a due colour or a `readSwitches` can come just before it.
  - Two presses under 80 ms apart count as one (debounce).
  - `SplatAPI.poll()` returns only the newest edge. A press and its release that both arrive
    during one long loop pass are reported as a release, so the press is lost.
  - A colour that falls due while the link is down counts as failed. "Zero failed colour
    commands" therefore goes with "never relinked".

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.15, the `splatsoak` load-test game for phase 6.
**What has changed since the last reply:** both `splatsoak` files, 18 test checks and the README rows are added.
**What are the next steps:** none from me. Phase 6 needs the files copied to controller A's `/games` (plan step 0.4).

### 2026-12-02 — S2.14 done: S1's size code copied

**Outcome:** the companion's `lib/espnow_manager.py` is now the Wand's copy with two
differences: `EXTERNAL_ANTENNA = False` and `splat_join` routing in `poll()`. `diff` shows only
those. `tests/test_companion.py` passes 60 of 60; the worst-case status is still 233 bytes with
only `r` dropped. The README copies list is updated. Staging merged first.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.14, swapping in S1's `STATUS_MAX` size code.
**What has changed since the last reply:** the interim size rule is gone; the copy now matches the Wand except antenna and `splat_join`.
**What are the next steps:** none; S2 work is finished.

### 2026-12-02 — S2.7 done (size part waits), S2.12 done, step-8 test game

**Outcome:** S2.7 and S2.12 are done, and step 8 of the hardware run now has a test game.
`tests/test_companion.py` passes 60 of 60 (8 new checks). Commits `ed6a5a3` and `16816bb`,
with staging `11e1b54` merged first.
- **S2.7:** I copied S1's `self.cls`/`self.class_only`, the `cls` receive rule (`c is not None`,
  `splat_join` exempt), `CLASS_ONLY` labelling in `broadcast()` and the `set_config` routing.
  `main.py` sets `enow.class_only` from the game's `CLASS_ONLY` and clears it at game end, as the
  Wand does. `diff` against `Wand Module/lib/espnow_manager.py` now shows exactly three
  differences: antenna, `splat_join` routing and the size rule. The README states these.
- **S2.11 swap, not done:** staging has no `STATUS_MAX` or size code in the Wand's
  `espnow_manager.py` (grep finds none; its `broadcast_status_report` ends in
  `self.broadcast(d)`). My interim rule stays until S1.15 lands.
- **S2.12 (any shape):** `sh` is accepted when `lib/leds.py` has `SHAPE_<name>`; `ID_SHAPES` is
  removed. An invalid field is skipped and the rest are applied (test: a bad shape with a good
  nickname and colour). Worst case is now `BATTERY_EMPTY`: 233 bytes with only `r` dropped.
- **Step 8:** `SplatCompanions/tests/games/splatping_splat.py` (the companion game: Splat glows
  blue, a press plays a cow sound) and `splatping.py` (an idle wand-side file, so the controller
  lists the game). They live under `tests/`, which the Flasher skips. A test serves these exact
  files through the Dial's real `code_sender.py`; the companion pulls, runs and reports the game.
  The run sheet now says to copy both files to controller A's `/games`, then use **Distribute**
  in the controller's game library.
- **Fixed on the way:** a test that inserted `CLASS_ONLY` into a game hit the docstring's
  `SPLATS_LOCAL = 1` first. It now anchors on the code line.

**What the big goal of this session is:** a Splat companion that stores and runs games, joins a classroom by `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** S2.7 (S1's copy), S2.12 (any shape) and the step-8 test game.
**What has changed since the last reply:** S2.7 done apart from the size code; S2.12 done; `splatping` test game added and step 8 points at it; 60 of 60 checks pass.
**What are the next steps:** Swap in S1's size code (S1.15) when it reaches staging.

### 2026-12-02 — Q6 applied (commit `fa23dab`)

**Outcome:** the companion uses the shared ID lists. `test_companion.py` passes 52 of 52 with exit 0.
- **Lists:** `lib/device_cfg.py` holds `ID_COLORS` (12, in your order, WHITE in place of INDIGO)
  and `ID_SHAPES` (16) from message-format.md. All 28 names exist in `leds.py` (checked).
- **`set_config`:** accepts only these. Tests show SKY and BATTERY_EMPTY are refused, and WHITE
  and HAPPY_FACE are accepted.
- **Find Me:** the default colour is `ID_COLORS[(b[-3] + b[-2] + (b[-1] >> 2)) % 12]`. The test
  passes.
- **Size guard:** the drop order now ends with `role`. Worst case (3 slots of 16-char slugs,
  HAPPY_FACE, MAGENTA, nk of 8 characters): 230 bytes, only `r` dropped.
- **Q7:** `splat_mini` is left as it is.
- **Remaining:** S2.7 (S1's `cls` rule and `CLASS_ONLY`) and S2.11 (S1's size code). Both wait
  on S1's diff.

### 2026-12-02 — S2.7 (timing part) and S2.11

**Outcome:** I copied S1's status-reply timing fix verbatim, and the status-report size rule and
`set_config` validation now follow message-format.md. Commit `29ee602` (staging merged before it).
`tests/test_companion.py` passes 51 of 51 with exit 0.
- **S2.7, partly done:** `_schedule_status_reply` is now identical to `Wand Module/lib/espnow_manager.py`
  on staging. The only remaining diff lines are the documented ones: antenna, `cls`, size rule.
  Test "3 polls -> one reply pair, not restarted" passes. Still to copy from S1: the `cls` rule
  and `CLASS_ONLY`.
- **S2.11, done in interim form:**
  - The size rule: compact separators, `role` omitted when `"player"`, then drop `r`, `sh`, `co`,
    `nk` until the frame fits 240 bytes. `cls`, `v`, `kind`, `battery` and `g` are never dropped.
  - I will swap in S1's Wand code when it lands, as you asked.
  - Worst-case test: 3 slots of 16-char slugs, nk 8 chars, the longest valid sh
    (`BATTERY_EMPTY`) and co (`ORANGE_DIM`), rssi -100. Result: 236 bytes, with only `r` dropped.
- **Validation tightened:** `co` used to accept any 3-tuple in `leds.py`, including UI constants
  such as `GESTURE_COLOR_BRIGHT`. Now it accepts only palette names (plain or `*_DIM`, integer
  RGB), and not `OFF`/`BLACK`. Three new tests cover this.
  - **Shared-rule question:** S1 should use the same rule. Is that "known names" rule right?
- **Q6 still open:** the default 12-colour list.

### 2026-12-02 — update after your four messages (task IDs from tasks.md)

**Outcome:** S2.4, S2.5, S2.6, S2.8, S2.9 and S2.10 are done. S2.7 is partly done: the `cls` rule is
in, and I am waiting for S1's `espnow_manager.py` diff. Staging is merged (merge commit after
`37189a1`). `tests/test_companion.py` now passes 47 of 47.

| Task | State | Commit | Proof |
|---|---|---|---|
| S2.4 kind, v, PULL_HUB | Done | `43e0fcc` (kind, `v` "0.2.0"), `121f9ff` (`PULL_HUB = "splat_companion"`) | "status: kind is splat_companion"; "pull: companion pulled over ESP-NOW" |
| S2.5 save first Splat | Done | `43e0fcc` | "pin: first Splat found saved to /splat_mac.txt" |
| S2.6 device_cfg + status fields | Done | `43e0fcc` | 7 `set_config` / status checks |
| S2.7 cls rule + S1 copy | Partly done: rule in `43e0fcc`; S1's timing and `CLASS_ONLY` not copied | — | 4 `cls` checks |
| S2.8 Find Me | Done | `43e0fcc` | 7 Find Me checks, including relaunch |
| S2.9 splat_join receive | Done | `43e0fcc` | 7 `splat_join` checks |
| S2.10 README | Done | `43e0fcc`, `121f9ff` | — |

- **New pull test (`121f9ff`):**
  - It loads the Dial's real `BDialFirmware/code_sender.py`, serves it from the wandsim
    controller, and sends `code_push`.
  - The companion pulled `splatpull_splat.py` (2908 bytes, result `True`), stored it as
    `/games/splatpull.py`, and launched it.
  - The check confirms it received the `_splat` file and not the wand file.
- **Still open:** Q5 (status_report over 250 bytes; an interim drop-fields guard is in my copy)
  and Q6 (the 12-colour palette list) from the report below. Q7 (`identity` still says
  `splat_mini`) is FYI only.

**What the big goal of this session is:** Turn MiniSplatCompanion into the one-per-Splat companion in `Bag3/Code/SplatCompanions/`.
**What you were working on last:** S2.4 `PULL_HUB`, plus a Dial-served pull test.
**What has changed since the last reply:** Staging is merged; `PULL_HUB = "splat_companion"`; the pull test is added; 47 of 47 checks pass.
**What are the next steps:** Finish S2.7 when you send S1's `espnow_manager.py` changes. Apply your answers to Q5 and Q6.

### 2026-12-02 — Phase 1 (step 2) report

**Outcome:** step 2 is done and proved off-device. The companion is in `Bag3/Code/SplatCompanions/`
(git mv, no copy). It has `device_cfg`, the status fields, the `cls` rule, Find Me and `splat_join`
receive. `tests/test_companion.py` passes 43 of 43 checks. One message-format problem needs your
decision (Q5 below). It also affects S1's wand.

**Done** (commits `b41063a`, `6c4cc08`, `43e0fcc` on `joint-s2-splat-companion`; merged staging at `34ea2ae`):
- **Move:** `git mv Bag3/Code/Experiments/MiniSplatCompanion Bag3/Code/SplatCompanions`.
- **Test first:** `tests/compboot.py` boots the real `main.py` on wandsim's fake radio and fake BLE
  Splats. It imports `tools/devtests/wandsim.py` and does not edit it. The baseline (12 checks)
  passed on unchanged code before any feature was added.
- **`lib/device_cfg.py`:** loads `/device.json`; a missing or corrupt file reads as `{}`. Writes
  go to a temp file that is renamed over the real one. `set_config` applies only when the stored
  `cls` matches the message `cls`. An empty string clears a field, and invalid values are skipped.
  `set_cls` replaces `cls` only.
- **Its `espnow_manager.py` copy:** adds `self.cls` and the `cls` receive rule, with `splat_join`
  exempt. `poll()` now returns `splat_join` and `set_config` (the latter only for this device's
  mac). It also adds a status-report size guard (Q5).
- **`main.py`:**
  - `STATUS_KIND = "splat_companion"`; `PULL_HUB` stays `"wand"` as you said; `v` = `0.2.0`.
  - Status fields `cls`, `nk`, `sh`, `co`, `r`, `v` go through `status_extra`.
  - `set_config` is handled in idle and in game, and sends one `status_report` after it applies.
  - Find Me shows the ID colour on the 3 pixels for 5 s and plays one Splat sound ("duck").
    Repeat copies are ignored. In a game, it relaunches the interrupted game from its start.
  - `splat_join`: only the companion holding Splat `s` acts. It takes the wand's `cls`. If `name`
    is installed it starts it, and a game already running under that name is left alone. If
    `name` is not installed it flashes red and emits an `error` line. A copy with the same
    `(cls, name)` within 2 s is ignored.
- **`mini_splat.py` (Q3):** saves the first Splat it finds to `/splat_mac.txt` and adds an
  `address()` accessor.
- **README:**
  - The file held two concatenated copies; I kept the newer one.
  - It now gives the new path and behaviour, lists every `lib/` difference, notes the pin race,
    and has "To confirm on hardware" (MAX17048, GPIO20 × 3, antenna).
- **Proof:**
  - `python3 Bag3/Code/SplatCompanions/tests/test_companion.py` prints "companion tests passed"
    with 43 ok and exit 0.
  - `py_compile` passes on every `.py` in the tree.
- **Checks covered:**
  - import order: prewarm → tree modules → `enow.init` → `device_cfg` / `mini_splat`;
  - `cls` cases: unassigned, claimed, other class, unlabelled;
  - `set_config`: refused on a mismatch or when unassigned; applied, cleared, invalid value
    skipped; one reply;
  - Find Me: idle, in game with relaunch, 3 copies giving one Find Me, another class dropped,
    another device ignored;
  - `splat_join`: other Splat ignored, 3 copies giving one start, the cls exemption, a running
    game not restarted, a game not installed, no name;
  - the pin file;
  - the lobby refusal;
  - report size.

**Not done:**
- **S1's `espnow_manager.py` changes:** not copied yet. I am waiting for you to send them. I did
  see S1's commit `e2aa0ae` (status timing) on its branch.
- **`CLASS_ONLY` broadcast tagging:** not added. It lives in `espnow_manager.broadcast()`, so I
  will take it from S1's diff.
- **`PULL_HUB`:** still `"wand"` until S3's `ROLE_FILES` entry is merged.

**Questions:**
- **Q5 (needs a decision, affects the wand too). `status_report` can exceed ESP-NOW's 250-byte
  limit.** On the device, the send would then raise and the device would silently not answer
  status. Measured with `json.dumps`, which uses the same `", "` / `": "` spacing as MicroPython:
  - 3 slots of 16-char slugs, every new field, typical `sh`/`co`: **291 bytes** (wand with
    `kind: "wand"`: 280);
  - 3 slots of 8-char slugs: 259;
  - 3 slots of 4-char slugs: 243;
  - the old fields alone: 188.
  The note's "under 240 with the longest `g`" cannot hold with all of the new fields.
  - Interim fix in my copy only: `broadcast_status_report` drops `r`, `co`, `sh`, `nk`, `role` in
    that order until the report fits 240. `cls` and `v` are always kept (the app's headings and
    "needs update" depend on them). Test: the worst case is sent at 235 bytes, with `r`, `co`
    and `sh` dropped.
  - Please decide the real rule in the message-format note. Options: this drop order for every
    device; compact JSON separators (if v1.28 `json.dumps` supports them); omitting `role` when
    it is `"player"`; shorter `g` entries. Then tell S1 and me.
- **Q6. Default ID colour palette.** The note says "one of 12 palette colours" but does not list
  them. I used `RED ORANGE YELLOW LIME GREEN TEAL CYAN BLUE INDIGO PURPLE MAGENTA PINK` (all
  `leds.py` names). S1's `finddevice.py` and S3's app must use the same list. Please fix it in
  the note.
- **Q7 (FYI).** The USB `identity` line still says `device: "splat_mini"`, and `hubtype.txt` is
  still `splat_mini`. I left both alone. Tell me if the Flasher (S3) needs `splat_companion` there.

**What the big goal of this session is:** Turn MiniSplatCompanion into the one-per-Splat companion in `Bag3/Code/SplatCompanions/`: it stores and runs games, joins a classroom through `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** Step 2, the move plus the features, proved by the 43-check off-device test.
**What has changed since the last reply:** The tree is moved, all step-2 features are in, the test harness and tests are added, the README is rewritten, and the status-size guard is added. All of it is pushed.
**What are the next steps:** Copy S1's `espnow_manager.py` changes when you send them (status timing, `CLASS_ONLY`). Apply your answers to Q5–Q7. Switch `PULL_HUB` once S3's entry is merged.

## Done
- Step 1: checked MiniSplatCompanion against plan §8 (6 of 7 checks met; no test). Answered by oversight.
- Step 2: move, test harness (baseline first), device_cfg, status fields, cls rule, Find Me,
  splat_join, Splat pin, README. 43 of 43 checks pass.
- S2.7 (S1's cls rule, CLASS_ONLY, set_config routing, timing), S2.12 (any leds shape), step-8
  test game `tests/games/splatping`. 60 of 60 checks pass.

## Open
- None.

## Decisions
- Oversight 2026-12-02: kind `splat_companion`; pull hub `splat_companion` (later); pin the first
  Splat found; hardware assumptions listed under "To confirm on hardware"; reports go in this file
  (no send_message).
- Mine: `splat_join` repeats keyed on `(cls, name)` for 2 s; a join to the game already running
  does not restart it; Find Me drops other messages while it shows, except `code_push`, which is
  kept.

## Lessons
- `wandboot.py` is wand-only. The companion harness must set `network.WLAN.mac` after `_purge()`
  and `exec`, or `get_own_mac()` reads the stub's default MAC.
- CPython's real `select` is already loaded, so the stub cannot shadow it. The harness gives
  `stdin_drain` a fake `select`.
- Controller sends in the harness advance virtual time, so they must run inside the stdout
  capture.
- Splat address for `splat_join`: `splat.address()`, which is `None` until a Splat is found.
- Controller `code_sender.py` `ROLE_FILES` serves only `wand`/`""` and `icon_display`.
