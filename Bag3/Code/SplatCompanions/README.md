# SplatCompanions (Splat companion, formerly Experiments/MiniSplatCompanion)

One companion board per Splat (joint plan §8, `docs_and_design/2026-12-01-joint-plan.md`):
a one-to-one gateway between **one Splat** (BLE) and the playground (ESP-NOW), on one
XIAO ESP32-C6 with a battery and 3 NeoPixels. It behaves like a very small wand: it pulls
games from the Broadcast Box/Dial, runs them with the Wand's game contract, and hands each
game the Splat as its `splats` argument. It joins a classroom when a claimed wand taps the
Splat's sticker (`splat_join`), and a teacher's controller can start, find and configure it.

**Status: Not verified on hardware: do not merge until it is.** **Beta. 8 companions were updated on 2026-12-04 (`DEVICE_VERSIONS.md`). Changes since then
are tested off-device only (`tests/`).**

## What it is (and isn't)

- **Selective fork of `Wand Module/`, not a trim of it.** `main.py` is new and slim; `lib/`
  is byte copies of Wand libs (below). `Wand Module/` and this tree are independent —
  divergence is expected, and a change to one is not applied to the other.
- **Not** `Stations/SplatCompanion/` (the historical 4-Splat station with an ESP-NOW modem
  board) and **not** the Bag2 Splat Companion.
- Beta: a prototype, not fielded in classrooms.

## Files

| Path | What |
|---|---|
| `main.py` | Boot (radio prewarm, ESP-NOW, MAX17048, Splat), idle loop, game launch, ESP-NOW code pull, status pixels, JSON `identity`/`heartbeat`/`game_*`/`pull`/`error` lines |
| `mini_splat.py` | `MiniSplat` (one `SplatHub`/`SplatGroup`, optional pinned MAC; shows the ID code on the Splat in `SEGMENTS`) and `GameSplats` (the `splats` game argument; same shape as the Wand's) |
| `stubs.py` | `NullNfc`, `NullBuzzer`, `NullAccel` handed to games in place of missing hardware, and `NullLeds` in place of the 3 status lights |
| `jumpin.py` | Test game, `SPLATS_LOCAL = 1`. One Splat: random color + cat sound on press; a light spins while it waits |
| `splat_piano.py` | Built-in Splat Piano: each Splat plays its own note while pressed (`note(hold=True)`, `note_off()` on release) |
| `hubtype.txt` / `lib/hubtype.py` | `splat_mini`: 3 LEDs on GPIO20, I2C 22/23 at 400 kHz. `splat_capsule`: M5Stack Capsule, 1 LED (see "Capsule companion"). Own file, not a copy |
| `capsule_boot.py` | Capsule only, deployed as `/boot.py`: drives the power hold (G46) high |
| `lib/device_cfg.py` | `/device.json` (`cls`, `nk`, `sh`, `co`): load, temp-file + rename save, `set_config` checks. This tree's own copy (plan §2) |
| `tests/` | Off-device test: `compboot.py` (harness over `tools/devtests/wandsim.py`), `test_companion.py` and `test_queue.py`. Not deployed |
| `tests/games/` | `splatping_splat.py` + `splatping.py`: hardware-run test game (step 8), copied to a controller's `/games` and pulled by the companion. `splatsoak_splat.py` + `splatsoak.py`: phase 6 load test (colour every 1 s, sound every 20 s, flash and note per press, a stats line a minute; the wand file sends a numbered message every 2 s). `splatmap_splat.py` + `splatmap.py`: bench test of the Splat's LED layout (each index, then the 3 `SEGMENTS`). `splat_piano.py`: bench note test (held note per press), stored on a companion as `/games/splat_piano.py` and started with the Box's `fleet.start splat_piano`. Not deployed |
| `lib/*.py` | Byte copies from `Wand Module/lib/` (except as noted) |

`lib/` copies: `espnow_manager`, `espnow_code`, `game_store`, `game_slots`, `splat_hub`,
`splat_link`, `splat_api` and `ble_splat` (see below), `max17048`, `memprobe`, `stdin_drain`, `leds`,
`brightness`, `signals`, `battery`, `nfc_reader`, `pn532`.

- **`lib/espnow_manager.py` is not a byte copy.** It is the Wand's copy on staging
  (2026-12-02) with exactly two differences (`diff` the two files to check):
  - `EXTERNAL_ANTENNA = False`: onboard antenna; `main.py`'s prewarm sets GPIO14 = 0.
  - `poll()` returns `splat_join` (the Wand sends it, the companion acts on it).
  Everything else, including the `cls` rule, `CLASS_ONLY` labelling, `set_config` routing,
  status-reply timing and the `STATUS_MAX` size rule, is the Wand's code. `main.py` sets
  `class_only` from the game's `CLASS_ONLY` as the Wand's does.
- **`lib/splat_api.py` is not a byte copy.** The Wand's copy is only the source of the action
  names for `ChatBroadcast/tools/sync_splat_actions.py` (change names there and copy them here);
  its note values are old. This copy differs in:
  - **`note(name)`** plays a short note on every call: it stops the previous one, sends `noteOn`,
    and `poll()` stops it `NOTE_MS` (400 ms) after it was sent.
  - **`note(name, hold=True)`** sounds for as long as the Splat is pressed, with no time limit, or
    until `note_off()` or the next note. `poll()` stops it when the button is up, even if the game
    missed the release. `ask_button` asks for the button every 150 ms and the Splat replies
    `05 00 <state>` (a change sends `03 00 <state>`), which also corrects a lost change message.
    If no button message
    arrives for `HOLD_QUIET_MS` (2 s), or the link drops, the note stops too. Called while the
    Splat is not pressed (for example on a wand's message), it is a short note.
  - **`note_off()`** stops the note only: the lights and `waiting()` go on. The stop is never lost
    (see "Commands and button events").
  - **`sound()`** stops a playing note first.
  - **`color("turnoff")`** turns the lights off and ends `waiting()`.
  - **A link lost while the Splat is pressed** gives the game a `"release"` at once.
  - **`waiting(color="turnblue")`**: one lit LED steps around the inner ring every `SPIN_MS`
    (400 ms), two LED writes a step, from `poll()`; any `color`/`sound`/`note`/`play` stops
    it. Games call it so a Splat is never dark while it waits for a press (user 2026-12-03).
- **`lib/ble_splat.py`** is this tree's own BLE driver for one Splat. `_write_command` refuses 02 00
  and 04 00, which mute a Splat (`known_issues/2026-12-03-splat-soundoff-alltasksoff-mute.md`).
- The Simulator's companion vendors `lib/splat_api.py` (`Simulator/tools/sync_sources.py`).
- `nfc_reader.py` / `pn532.py` are carried only because `game_store.py` imports from
  `nfc_reader`. `memprobe.py` and `signals.py` are copied but nothing in `main.py` calls them.

## Behaviour

- **Boot:** prewarm ESP-NOW (onboard antenna), then BLE, **before any other import**; then
  `ESPNowManager.init()`, MAX17048 (optional), then the Splat link. BLE-first fails with
  `WiFi Out of Memory` (see `known_issues/2026-11-12-splat-host-v129-firmware.md`).
- **Splat link, no permanent pairing (user 2026-12-03):** every boot starts unpaired; nothing
  is saved. The companion takes the first Splat it sees advertising by name, first come first
  served, after a random wait of 0–`CONNECT_JITTER_MS` (1500 ms) before each attempt so
  companions switched on together do not all try one Splat at once (`mini_splat.py`). A failed
  or timed-out attempt (up to `splat_link.CONNECT_TIMEOUT_MS`, 20 s) or a dropped link forgets
  the Splat and searches again, so a battery swap needs nothing. A connected Splat stops
  advertising (`splat_hub.close_all` notes it), so a second companion does not find it; one
  that found it before it connected fails its attempt and searches again. Discovery scanning
  is paused while a game runs (it starved ESP-NOW on the C6), so a link dropped in a game
  retries its own Splat by address until the game ends, then searches. Older builds saved
  `/splat_mac.txt`; it is deleted at boot and never read.
- **Pairing settle:** `PAIR_SETTLE_MS` (5 s) after a connect, if the link held, the
  companion shows its ID code on the Splat (`glow()`); a drop before then sends nothing.
- **Brightness:** `FIXED_BRIGHTNESS = 0.1` (was 0.5: far too bright, user 2026-12-02) is set as `brightness.MULTIPLIER` in `_boot()` after the
  radio, where the wand calibrates from its OPT3002 (the companion has no light sensor). The
  `leds.Leds` wrapper scales every pixel write by it.
- **ID code (the 3 lights, always):** 3 colours from the companion's address
  (`message-format.md`, row "Splat companion ID code"; `_id_code_names` in `main.py`, address `>> 2` first; 8 colours `ID_CODE_COLORS` with their own `ID_RGB` values set for the 0.1 level, not leds.py's), light 1 =
  c1.  Splat not paired: steady at 0.60; paired: breathes
  0.45–0.60 in a 3 s sine (as Bag2's `leds.breathe`, time-based), redrawn at most every 40 ms.
  The 0.1 scalar applies on top (the boot white flash too, pre-scaled since it is lit before the radio). No radio indication (the radio is always on). Battery ≤ 10 %:
  all 3 blink red three times every 10 s over the code. Games get `stubs.NullLeds`, never these
  lights; the code keeps running during a game from the game's own `enow.poll()` (the
  `_StartGameCapture` wrapper calls `_status_tick`). Short event flashes still use them: code
  pull progress, pull ok/fail, game refused, Splat connected, an idle Splat press, `battery`.
- **ID code on the Splat:** shown steady (one LED write per segment, no breathing over BLE) in
  3 left / middle / right bands, `mini_splat.SEGMENTS` = LEDs 0–3, 4 + 6 + 12, 8–10 (chosen
  on hardware 2026-12-03 so neighbouring colours don't blend), in the Splat's calibrated `splat_api.COLOR_RGB`
  colours (`ID_RGB` is for the 3 lights only), 5 s after connect, after a game and in
  Find Me. A game owns the Splat while it runs. Layout from `tests/games/splatmap` on hardware
  (2026-12-02): indexes run clockwise from the lower-left arm, inner/outer per arm.
- **Idle:** answers ESP-NOW `stop`, `start_game` (by name), `battery`, `code_push`,
  `set_config`, `find_device`, `splat_join`. A Splat press at idle flashes white.
- **Settings (`/device.json`):** `cls` (controller `HOST_ID`), nickname, shape, colour. `sh`
  and `co` are stored and reported but change nothing on the companion (the ID code is fixed
  by the address). `cls`
  is set only by `splat_join` (the companion has no NFC, so no claim tag). `set_config` is
  applied only when its `cls` equals the stored one. `co` must be one of the 12 shared
  `device_cfg.ID_COLORS`; `sh` may be any `SHAPE_<name>` in this tree's `lib/leds.py`. An
  invalid field is skipped and the rest applied; the companion then sends one `status_report`.
- **Status report:** `kind = "splat_companion"`, plus `cls`, `nk`, `sh`, `co`, `r` (running
  slug), `v` (`MINI_VERSION`) beside `battery`, `rssi`, `role`, `g`.
- **Find Me (`find_device`):** flashes the ID code brightly (full colour under the 0.1 scalar)
  on the 3 lights for 5 s, shows it on the Splat and plays the cat sound. Repeat copies are ignored while it shows. In a game, the
  Splat plays the cat sound and the game goes on.
- **`splat_join`:** only the companion holding Splat `s` acts. It takes the wand's `cls`
  (if present); if `name` is installed it starts it (a game already running under that name
  is left alone); if not installed it flashes red and emits an `error` line. A copy with the
  same `cls` and `name` within 2 s is ignored.
- **Code pull:** a Dial/Box `code_push` triggers `espnow_code.receive()`, then the game
  launches. There is no NFC, so no `getcode` card. The pull path is the Wand's.
- **Games:** wand contract `play(nfc, leds, buz, accel, i2c, enow, batt, net)`, tolerating
  6/7-arg games. `nfc`, `leds`, `buz`, `accel` are stubs. `SPLATS_LOCAL = 1` games get the Splat in
  the 8th argument. They start even with no Splat connected; one can join later.
- **Not supported:** lobby/host games (`SPLAT_HOST`, `SPLATS_MIN`, `PLAYERS_MIN`) and
  `SPLATS_LOCAL = 2`. They are refused with an `error` line, not run.

## Commands and button events (`lib/splat_link.py`)

- **Queue:** `color()`, `sound()`, `note()` and `play()` return at once. True means queued, False that
  the Splat is not linked or the queue is full (`QUEUE_MAX`, 16). `poll()` sends the commands in
  order, one per call and `WRITE_PACE_MS` (50 ms) apart, so a game that sleeps holds them up.
- **50 ms** is a cautious value. On the bench (one Splat, 2026-12-23) the second of two colours was
  never missed at 20 to 150 ms. The sensor did not see the first in 46 of 71 pairs at 20 ms and 4 of
  71 at 50 ms; that may be the sensor's speed.
- **Backlog:** with more than `LED_BACKLOG` (4) LED commands waiting, the oldest that a later one
  overwrites completely is skipped. Sounds and notes are never skipped.
- **Refused by the BLE stack:** tried again after 10 ms, 3 times, then given up. A note's stop is
  never given up while the link is up, and goes first after a reconnect.
- **Button questions** wait behind other commands for at most `LOW_WAIT_MS`, so the button is asked at
  least every 500 ms. A held note depends on the answers.
- **Button events:** every press and release is reported in order, one per `poll()`. A full list drops
  the oldest press together with its release.
- **Between games** the runtime calls `clear()` (forget what waits, stop the note, lights out) and
  `flush()` (send it now: a code pull does not poll).
- **Counters:** `SplatLink.stats` per Splat: presses, events delivered and dropped, commands sent,
  retried, replaced, failed or refused as full, longest queue and longest wait.

## Capsule companion (M5Stack Capsule, ESP32-S3)

Backup companion: the same firmware with `hubtype.txt` = `splat_capsule`. Everything above
applies (ESP-NOW, Splat link, games, Find Me, `splat_join`, `NullLeds` for games, status kind
`splat_companion`, letter S); only these differ:

- **One LED:** shows the ID code colours in turn, c1 → c2 → c3 → dark, `CYCLE_MS` = 700 ms
  each, at the same levels as the XIAO's 3 lights (steady 0.60 unpaired, breathing 0.45–0.60
  paired, x `FIXED_BRIGHTNESS`). The dark slot marks where c1 starts, so the code reads in
  order and two rotated codes (R Y G, Y G R) look different. Find Me flashes c1, c2, c3 in
  turn (250 ms on, 250 ms off, no dark slot).
- **No battery level:** no fuel gauge, so `has_battery` is False, `batt` is `None`, status
  `battery` is `null`, a `battery` request flashes amber, and the low-battery blinks never
  run (the rule is the XIAO's: 3 red blinks on the one LED every 10 s at ≤ 10 %).
- **Power hold:** `capsule_boot.py` (as `/boot.py`) drives G46 high before `main.py`, or the
  board turns off on battery when the button is released. It is the one allocation ahead of
  the radio (AGENTS.md allows it in `boot.py`). Never deploy it to a XIAO.
- **Prewarm pins:** `main.py`'s prewarm still drives GPIO3 and GPIO14 low (the XIAO's RF
  switch; left unchanged so the XIAO path is identical). On the Capsule G3 is a free header
  pin (`known_issues/2026-10-28-capsule-pn5180.md` used it for PN5180 NSS) and G14 is
  believed to be the microSD clock. Harmless with nothing on the header; check if anything is
  wired there. `espnow_manager._configure_antenna()` already skips non-C6 chips.
- **Firmware:** MicroPython **v1.28.0** `ESP32_GENERIC_S3` (v1.29 breaks the Splat BLE link,
  `known_issues/2026-11-12-splat-host-v129-firmware.md`; the S3 build is not yet tried).

### Capsule pins (to confirm on the device)

Docs sites were not reachable from the session that wrote this (2026-12-03); sources are
listed so they can be checked before deploy.

| Function | Pin | Used | Source |
|---|---|---|---|
| RGB LED (WS2812, 1) | G21 | yes, `led_pin` | StampS3/StampS3A module LED (M5Stack Stamp docs, M5Unified); **least certain: confirm it lights and is visible through the shell** |
| Power hold | G46, high = stay on | yes, `capsule_boot.py` | docs.m5stack.com M5Capsule page (HOLD G46, set high at init; low cuts battery power) |
| Button (WAKE) | G42 | no | M5Unified BtnA for M5Capsule; the docs name the WAKE button, GPIO not seen |
| Battery voltage | G6 ADC, ÷2 divider | no (`has_battery` False) | M5Unified Power_Class for M5Capsule; not confirmed |
| Internal I2C (BMI270, BM8563) | SDA G8, SCL G10 | games' `i2c` argument only | M5Unified M5Capsule internal I2C; not confirmed |
| Buzzer | G2 | no | `known_issues/2026-10-28-capsule-pn5180.md` (bench) |
| Free header pins | G1, G3, G7, G9, G43, G44 | no | same note (PN5180 wiring) |

Checks for the local agent: the LED lights at all (if not, find the LED pin in the Capsule
schematic and set `led_pin`); `FIXED_BRIGHTNESS` = 0.1 was tuned on the XIAO's NeoPixels and
may be too dim or bright here; on battery alone the board stays on after the button is
released.

### Files to copy to a Capsule

Read `Bag3/Code/HARDWARE_PROTOCOL.md` first. To the root: `main.py`, `jumpin.py`, `stubs.py`,
`mini_splat.py`, `capsule_boot.py` **as `boot.py`**, and a `hubtype.txt` containing
`splat_capsule` (not the repo's `hubtype.txt`, which says `splat_mini`). `lib/` to `/lib`.
Not `tests/`.

## Pull hub and status kind

- **Status kind:** `STATUS_KIND = "splat_companion"`; ChatBroadcast shows it as S.
- **Pull hub:** `PULL_HUB = "splat_companion"`. The Box/Dial `code_sender.py` `ROLE_FILES`
  entry `"splat_companion": ("_splat", False)` serves the game's own `<slug>_splat.py` (no
  icons); the companion stores it as `/games/<slug>.py`.
- `hubtype.txt` and the USB `identity` line still say `splat_mini`.
- ChatBroadcast's direct-USB push probably refuses it (hub ≠ `wand`). Not tried.

## To confirm on hardware

Not confirmed by the user; defaults taken from the Bag2 board and the Wand:

- **Battery = MAX17048 on I2C 22/23.** You expected an ADC divider; the Bag2 board used a
  MAX17048, so that is what this reads. If the board has a divider instead, boot prints
  `[WARN] Battery` and the device runs with no battery reporting (`status_poll` gives `None`).
- **NeoPixels on GPIO20, 3 of them.**
- **Onboard antenna** (GPIO14 = 0). Unconfirmed: Bag2's `espnow_manager.py` selects external
  (GPIO3 = 0, GPIO14 = 1) for its Splat Companion, but that does not show a u.FL antenna is
  fitted. Whether this enclosure carries one is not known; see "Antenna range test".

## Known issues that apply (cited, not worked)

- `known_issues/2026-11-12-splat-host-v129-firmware.md` — Splat BLE needs MicroPython
  **v1.28.0**, not v1.29.
- `known_issues/2026-11-17-splat-host-push-dropped.md` — pushes to a Splat-hosting device can
  be dropped. This tree does not try to fix it.
- `known_issues/2026-10-23-distribute-code.md` — pull/`status_poll` behaviour.
- `known_issues/2026-11-17-wand-ctrlc-stdin-full.md` — why `stdin_drain` is called every loop.

## Open risks (unverified)

- A discovery scan runs at high duty cycle while no Splat is found; on the C6 that can starve
  ESP-NOW (the Wand hit this). Nothing throttles it here before the first connect.
- One radio shares BLE and ESP-NOW. The coex bench held 1–2 Splats with broadcast loss of
  roughly 2–15 %; this is a 1-Splat build, untested here.
- `code_push` arriving mid-game ends the game and pulls; not exercised.

## Antenna range test

Run at bring-up, only if a u.FL antenna is physically fitted to the board.

1. **Inspect** the board for a u.FL connector and antenna. If none is fitted, keep the default
   and skip this test.
2. **Record** ESP-NOW reception at a fixed distance and orientation with `EXTERNAL_ANTENNA = False`
   (`lib/espnow_manager.py`).
3. **Set** `EXTERNAL_ANTENNA = True`, redeploy, and repeat at the same distance and orientation.
4. **Keep** the setting with the better reception and note it here.

## Off-device test

`python3 Bag3/Code/SplatCompanions/tests/test_queue.py` checks the command queue and button events.

`python3 Bag3/Code/SplatCompanions/tests/test_companion.py` boots the real `main.py` on a
fake radio and fake Splat and checks boot order, status fields and size, the `cls` rule,
`set_config`, `CLASS_ONLY`, Find Me (idle and in game), `splat_join`, pairing (no pin, stale pin file removed, 5 s settle, drop, battery swap, two companions and one Splat), a lobby
refusal, and `code_push` pulls served by the Dial's real `code_sender.py` (`_splat` file),
including the `tests/games/splatping` files, and the `splatsoak` load test (colour and sound
timing, press replies, a Splat relink, missed wand messages, stop), the ID code (formula
examples, steady/breathing, low-battery blinks idle and in game, Splat segments), the
`NullLeds` games get, and `splatmap`. `boot(hubtype="splat_capsule")` runs the same
`main.py` as a Capsule: config, no battery, the one-LED c1 → c2 → c3 → dark cycle (paired and
unpaired), the forced low-battery blinks, Find Me and a game.

## Deploy

Read `Bag3/Code/HARDWARE_PROTOCOL.md` first. Use `mpremote ... resume` for every call.
Needs MicroPython **v1.28.0** for the C6. Copy `main.py`, `jumpin.py`, `stubs.py`,
`mini_splat.py`, `hubtype.txt` to the root and `lib/` to `/lib` (not `tests/`). `main.py` runs on boot
(no `boot.py`); a 2 s Ctrl-C window opens at boot, and `stdin_drain` keeps Ctrl-C
working in the main loop.

## Calibrated colours: wand, Splat, companion

Set by eye 2026-12-03 from photos, with the wand treated as correct (its values were not changed).
Wand: `Wand Module/lib/leds.py` code values, before light-sensor scaling. Splat: `splat_api.COLOR_RGB`.
Companion: `main.py` `ID_RGB`, shown as the peak pixel (stored value x 0.6 x 0.1); ID colours only.

| Colour | Wand | Splat | Companion peak |
|---|---|---|---|
| red | 130, 0, 0 | 255, 0, 0 | 7, 0, 0 |
| orange | 120, 40, 0 | 255, 66, 0 | |
| amber | 120, 80, 0 | 255, 140, 0 | |
| yellow | 110, 120, 0 | 255, 230, 0 | 7, 5, 0 |
| lime | 50, 210, 0 | 150, 255, 0 | |
| green | 0, 230, 0 | 0, 255, 0 | 0, 7, 0 |
| teal | 0, 180, 100 | 0, 255, 110 | |
| cyan | 0, 180, 240 | 0, 255, 200 | 0, 7, 6 |
| blue | 0, 20, 255 | 0, 5, 255 | 0, 0, 8 |
| purple | 50, 0, 250 | 110, 0, 255 | 5, 0, 8 |
| magenta | 120, 0, 160 | 255, 0, 170 | |
| pink | 200, 80, 120 | 255, 49, 85 | 8, 1, 3 |
| white | 140, 150, 150 | 232, 255, 197 | 7, 8, 6 |

Amber, lime and teal were accepted as "ok" without fine tuning. When the Splat shows a companion's
ID code, `SPLAT_ID_RGB` overrides red (255, 0, 24) and purple (50, 0, 255).
