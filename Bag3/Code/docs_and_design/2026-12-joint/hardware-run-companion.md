# Hardware run: Splat companion section (joint plan, phase 4)

For the user's final hardware run on staging `joint-claim-splat`. The companion firmware is in
`Bag3/Code/SplatCompanions/` (see its README). Everything below was proved off-device only
(`tests/test_companion.py`); none of it has run on a board yet.

Read `Bag3/Code/HARDWARE_PROTOCOL.md` before plugging in. "Companion" below means the XIAO
ESP32-C6 board with 3 lights that sits with one Splat.

## Before you start (questions for you)

- [ ] **MicroPython on the companion:** is MicroPython **v1.28.0** already on the board? The
  Flasher copies files only, and Splat Bluetooth needs v1.28.0, not v1.29
  (`known_issues/2026-11-12-splat-host-v129-firmware.md`).
- [ ] **Splats nearby:** can you keep every other Splat switched off or out of range while the
  companion first boots? The companion keeps the **first** Splat it finds.
- [ ] **Wands:** is each wand flashed from staging with the claim tag and `splat_join` (S1 work),
  and claimed to a controller?
- [ ] **Test game for step 8:** copy `Bag3/Code/SplatCompanions/tests/games/splatping.py` and
  `splatping_splat.py` into controller A's `/games` (with `mpremote`, following
  `HARDWARE_PROTOCOL.md`), then restart controller A. Both files are needed: the controller lists
  a game only if it has the plain `splatping.py`, and serves `splatping_splat.py` to the
  companion. ChatBroadcast does not generate `splat` files until S4's phase.

## The 3 lights (always, idle and in games)

The 3 lights show the companion's **ID code**: 3 colours worked out from its address
(`message-format.md`, row "Splat companion ID code"). The app shows the same code. Games never
use these lights; they use the Splat's.

| State | Lights |
|---|---|
| Splat not paired | The code, steady |
| Splat paired | The code, breathing slowly (about 3 s) |
| Battery 10 % or lower | All 3 blink red three times every 10 s, over the code |

Once paired, the Splat shows the same code, steady, in 3 segments of its LEDs while no game
runs. Which LEDs form each segment is not confirmed (see "Splat LED layout" below).

## Steps

1. **Flash.** Open the Flasher, choose the advanced ref `joint-claim-splat`, pick
   **Splat Companion**, and flash the board over USB.
   - **You should see:** the upload finishes and the board restarts. The lights go white, then
     show the code, steady (no Splat yet).
   - [ ] Done. Notes:

2. **First Splat is saved.** Switch on one Splat near the companion and wait up to a minute.
   - **You should see:** the lights flash blue twice, then the code starts breathing. The
     Splat shows the same 3 colours, steady. The companion has saved that Splat to `/splat_mac.txt`.
   - **Check:** power-cycle the companion. It should reconnect to the same Splat.
   - [ ] Done. Notes:

3. **Device list: Not assigned.** In ChatBroadcast, scan the devices from either controller.
   - **You should see:** a row labelled **S-** plus the last 6 digits of the companion's address,
     under **Not assigned**.
   - [ ] Done. Notes:

4. **Joins a classroom from a wand tap.** Tap a claimed wand (controller A) on the Splat's
   `splat-…` sticker while the wand is idle. Rescan from controller A.
   - **You should see:** the companion's row moves to **Mine** on controller A. On controller B
     it appears under **Other controller**.
   - [ ] Done. Notes:

5. **Find Me.** Start a game on the companion first (step 7 shows how), then press Find Me on
   its row from controller A.
   - **You should see:** the game stops. The 3 lights flash the companion's ID code brightly for
     about 5 s, and the Splat shows the code and plays the cat sound once. The same game then starts again from its
     beginning.
   - **Check:** Find Me from controller B is not offered, or does nothing.
   - [ ] Done. Notes:

6. **Edit (set_config).** In the row's edit pop-up on controller A, set a nickname, a shape and
   a colour, then save.
   - **You should see:** the row shows the nickname. The shape and colour are stored and
     reported, but they do not change the companion's lights: those always show the ID code.
   - [ ] Done. Notes:

7. **Controller start.** From controller A, start an installed game on the companion (for
   example `jumpin`, which is built in).
   - **You should see:** the game runs. In `jumpin`, pressing the Splat gives a random colour
     and the cat sound. A rescan shows the game as running on the row.
   - [ ] Done. Notes:

8. **Download a `_splat` game.** In ChatBroadcast, open controller A's game library, press
   **Distribute** on `splatping`, and pick the companion's row under **Mine**.
   - **You should see:** the lights turn dim blue and fill cyan while it downloads, flash green
     twice, then `splatping` starts: the Splat glows blue and the 3 lights go back to the code.
     Pressing the Splat plays the cat sound and flashes the Splat white. A rescan lists
     `splatping` as installed and running.
   - **If it fails:** the lights flash red three times. Note the time.
   - [ ] Done. Notes:

9. **Wand taps the sticker mid-game.** Start a game on a claimed wand (installed on both the wand
   and the companion). Tap the wand on the Splat's sticker during the game.
   - **You should see:** the companion starts the same game, and the wand's game carries on.
     Tapping again within 2 s does nothing more. If the game is **not** installed on the
     companion, its lights flash red three times instead.
   - [ ] Done. Notes:

## Splat LED layout (questions for you)

The Splat's 3 code segments were LED indexes 0-4, 5-9 and 10-13 (pie slices). After `splatmap`
on hardware (2026-12-02) they are left / middle / right bands of about equal area (the user's marked photo): 0-3 + 13, 4-6 + 11-12, 7-10 (`SEGMENTS` in
`SplatCompanions/mini_splat.py`).

- [ ] **Run `splatmap`.** Copy `SplatCompanions/tests/games/splatmap.py` and `splatmap_splat.py`
  into controller A's `/games`, restart it, and Distribute `splatmap` to the companion (as in
  step 8). It lights each LED index alone in white for 1.5 s, printing `splatmap: LED <i>` on
  the companion's USB log, then the 3 segments in red, green and blue for 5 s, and repeats.
  Stop it from the controller.
- [ ] **Write down** where each index sits, and whether the red/green/blue segments look like
  3 clear parts. If not, say which indexes each segment should hold. Notes:

## To confirm on hardware (questions for you)

These come from the Bag2 board and the Wand. Nobody has confirmed them for this board.

- [ ] **Battery gauge:** is there a MAX17048 at I2C address **0x36** on pins 22 (SDA) and 23
  (SCL)? If boot prints `[WARN] Battery`, the board has no gauge there. The companion then
  reports no battery level.
- [ ] **Lights:** are there **3 NeoPixels on GPIO20**?
- [ ] **Antenna:** is a u.FL antenna fitted? The firmware uses the **onboard** antenna
  (GPIO14 = 0). If a u.FL antenna is fitted, follow "Antenna range test" in the README before
  changing it.
- [ ] **Range:** does Find Me reach the companion from across the room while a game runs? The
  shared radio carries Bluetooth to the Splat and ESP-NOW to the controllers.
