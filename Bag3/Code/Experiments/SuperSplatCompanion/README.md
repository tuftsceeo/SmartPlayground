# Super splat companion (Bag3 experiment)

**Status:** Bag3 experiment, paper evaluation only (2026-12-22). No firmware written, nothing run on
hardware. Not a decision to replace `SplatCompanions/`.

**Question:** can one device serve 10–12 Splats, in a classroom of about 30 wands, 4–6 icon displays
and one teacher controller (Dial preferred)? This note checks an outside brief ("Multi-BLE Central
Hub to ESP-NOW Robot Swarm") against our code, bench records and primary sources.

## Conclusion

1. **12 links on one chip is a build setting on the ESP32-C6, not a silicon limit.** Our 4 is stock
   MicroPython's `CONFIG_BT_NIMBLE_MAX_CONNECTIONS`. No source or bench here shows 12 Splats running.
2. **Preferred single box (revised 2026-12-22):** an ESP32-S3 with PSRAM for ESP-NOW and games, and a
   XIAO C6 for BLE only (cap raised), over UART. See "Which two chips".
3. **Fallback:** three boxes of 4 Splats, each one stock C6 doing BLE and ESP-NOW. No UART, no custom
   build, and each box can sit near its Splats.
4. **Three things matter more than the chip:** range to all 12 Splats, a driver that blocks at 8 or
   more Splats, and the November finding that one-to-many confused users.

## Where the brief does not match our system

| Brief | Our system | Evidence |
|---|---|---|
| "High throughput" | Commands are 2–9 bytes; well under 1 KB/s per hub. The constraint is timing. | `docs_and_design/2026-10-06-ble-espnow-concurrency-research.md` §1.3 |
| 2 links maximum with ESP-NOW on a C6 | 4 of 4 with ESP-NOW up on MicroPython v1.28.0. 2 of 4 is the v1.29.0 result. | `known_issues/2026-11-12-splat-host-v129-firmware.md` |
| 12 "control devices", ownership open | Stock Splat toys: fixed firmware, BLE peripherals that need a connection. Rules out advertising-only and "move them to ESP-NOW". | `Stations/SplatCompanion/Companion/README.md` |
| ESP-NOW peers are "robots" | Mostly wands, already short of heap. Hub choice does not change that. | `known_issues/2026-09-30-known-issues.md` |
| Radio-isolation test still to do | Done: a two-board station, plus one-chip benches on S3 (4 Splats) and C6 (2 Splats). | `Stations/SplatCompanion/`, `docs_and_design/2026-10-07-coex-benchc6/RESULTS.md` |

## Chip limits checked

| Chip | BLE links | MicroPython | Verdict for 12 |
|---|---|---|---|
| ESP32-C6 | 70 (NimBLE) | Yes; cap 4 in stock builds | Yes, with a custom build |
| ESP32-C5 | 70 | XIAO board definition first in v1.29.0; 8 MB PSRAM | Yes, with a custom build. Next choice if the C6 runs out of heap. v1.29 is the release with our Splat regression, so retest |
| ESP32-S3 | 9 | Yes | No: controller maximum is 10 activities, scan included. Needs two |
| ESP32-S31 | 70 | Not a supported target on master (2026-12-15) | Not now |
| ESP32-P4 | That of its radio chip | Yes, stock cap 4 | No gain: no radio, and ESP-Hosted has no ESP-NOW |
| nRF52840 | 20 | nRF port sets `central_role_count = 1` | C firmware only. Fallback if Espressif's stack fails at 12 |
| Pi Zero 2 W | No official figure found | n/a | No: unverified limit, plus Linux and SD card upkeep |

All single ESP32s share one RF path between BLE and ESP-NOW. The C5 is no exception.

## Options

| Option | For | Against |
|---|---|---|
| **A. C6 BLE + C6 ESP-NOW, UART** | One box; radios do not time-share; station and modem code already ran with 4 Splats | Custom build; 12 links unproven; one failure loses every Splat |
| **B. Three stock C6, 4 Splats each** | Stock v1.28.0; `SplatHub` already takes 4; best range; partial failure only | Three boxes; games spanning boxes need coordination; ESP-NOW quality at 4 links on a C6 not measured |
| **C. One C6, 12 links + ESP-NOW** | Cheapest | Time-shared radio. S3 bench: broadcast receive fell 98 / 93 / 85 % at 1 / 2 / 4 Splats |
| **D. Two S3, 6 + 6** | PSRAM | Custom build and two boards, no gain over A |
| **E. Three stock C6 + a C6 for ESP-NOW** (brief) | Stock firmware | Four boards and three UART links; B does it with three and none |
| **F. nRF52840 or ESP-IDF C++ bridge + C6** | Strongest stack control | Second toolchain. Hold until A fails |
| **G. Today's one companion per Splat** | Works now; users understand it | 12 boards to charge, update and find |

The Dial cannot host the Splats: about 2.2 KB of main DRAM was free after boot
(`DEVICE_VERSIONS.md`, Broadcast Dials).

## Risks that do not depend on the chip

**Range and shared failure.**
- One box must reach every Splat, past children standing on them. Never measured (gap R1–R3 in
  `known_issues/2026-11-13-game-system-gaps.md` covers radio range).
- The Splat maker's guide is quoted in a search result as allowing at most 6 Splats per device. The
  page itself could not be opened from this session.
- A hub reset can leave its Splats connected and not advertising for minutes
  (`SplatHub.close_all`). With one hub that is all 12.

**The driver blocks.** `_write_command` sleeps up to 50 ms between commands to one Splat, and
`SplatGroup.poll()` visits Splats in turn. `tools/loopsim.py` runs that code on a virtual clock:

| Splats | Idle: writes/s | `waiting()`: longest loop | Colour + sound on all |
|---|---|---|---|
| 1 | 7 | 51 ms | 50 ms |
| 4 | 27 | 351 ms | 200 ms |
| 8 | 53 | 801 ms, every loop | 400 ms |
| 12 | 80 | 1201 ms, every loop | 600 ms |

At 8 or more, `waiting()` never catches up, so presses and ESP-NOW wait about a second. The fix is a
per-Splat write queue drained by time. A faster chip does not help, because the time is spent in `sleep`.

**People and games.**
- One-to-many (1-to-4) was removed on 2026-12-02 because it confused users ("One device = four devices but
  actually 5"). That hub was a wand that led a lobby. A fixed box may read differently; untested.
- Keep each Splat visible as its own item with its own ID code. Today's code comes from the
  companion's address, so it would have to come from the Splat's.
- `splat_join` is keyed on the Splat address, so stickers can keep working.
- Games are blocking `play()` loops, so 12 separate companion games cannot run in one hub. See
  "Transparent layer" for the direction that follows from this.

## Transparent layer (direction from the user, 2026-12-22)

1-to-2 and 1-to-4 were confusing; 1-to-1 is clear. The hope is that one-to-all disappears from view: a
game just has Splats. The hub may also need to serve two or more games at once. The worst Splat problem
today is missed presses, and colours or sounds skipped in rapid sequences.

**Shape that fits:**
- **Relay, not game host.** The hub runs no wand game. It forwards presses and carries out commands.
  This replaces the "one game file on the hub" idea in the first version of this note.
- **Each Splat belongs to one game session at a time.** Presses go only to that session, and commands
  from any other are refused. The key must be a session ID: two groups can play the same game, and
  `cls` separates classrooms only.
- **Joining stays a sticker tap.** `splat_join` already names the Splat and the running game.
- **Presses and commands are acknowledged and numbered,** so a repeat is harmless and a loss is resent.
  Broadcast receive lost 2-15 % on our benches; acknowledged unicast lost none.
- **ESP-NOW allows 20 peers.** With about 30 wands the hub must swap peers or send to one leader wand
  per game.

- **The hub replaces the one-to-one and one-to-two companions** (user, 2026-12-22).
- **Splat-only games run on the hub.** A separate BLE chip keeps the timing, so a wand host is not needed
  for performance. It would only save hub code: launching games and pulling their files. Limit: a game is
  one blocking `play()` loop, so the hub hosts one at a time and a second needs a wand host. Relaying for
  other games has to run inside the hosted game's `poll()` calls.

**Open:** which wand decides in a group game.

### Missed presses and skipped outputs: mostly our driver, so far

`tools/tapsim.py` feeds taps through the real driver with a perfect radio, so every loss is ours.
"Queued" is a prototype inside the script: a per-Splat queue drained by time, and every edge reported.
Its Splat Piano rows also leave out the game's own 150 ms and 30 ms sleeps.

| Splats | Game reaction | Today, 120 ms taps about every 1.1 s | Today, 60 ms taps about every 0.4 s | Queued, both |
|---|---|---|---|---|
| 1 | colour + sound | 0 % lost | 0 % | 0 % |
| 1 | Splat Piano timing | 0 % | 24 % | 0 % |
| 4 | Splat Piano timing | 38 % | 74 % | 0 % |
| 12 | colour + sound | 3 % | 68 % | 0 % |
| 12 | Splat Piano timing | 72 % | 91 % | 0 % |

Causes in the code (`SplatCompanions/lib/`):
- `SplatAPI.poll()` returns only the last edge (`events[-1]`). A tap that starts and ends between two
  polls is reported as a release, so the press is lost.
- Paced writes sleep, which makes those gaps long. Splat Piano adds its own 150 and 30 ms sleeps.
- Two writes 50 ms apart at our end can still reach the Splat together, because the radio sends at
  connection events. Not measured.
- `_write_command` returns False when the stack refuses a write, and the command is not retried.

The queue does not raise the Splat's own limit. At 50 ms spacing one Splat takes about 20 commands a
second: colour + sound needs 2, one Splat Piano press about 5. The queue keeps commands in order and drops a
colour only in a real backlog; see `DRIVER_FIX_PLAN.md`. The `Experiments/SplatWriteAck` runs saw Splats
misbehave with every write acknowledged, so the toy may also skip commands. That run was also affected
by the shared `unique_id` bug, so it does not settle the question.

### What processor this needs

- **Load:** at most about 240 commands/s out for 12 Splats, plus presses, plus ESP-NOW from 30 wands.
  Small messages, tight timing.
- **Two chips, one radio each,** matter more than clock speed. One radio cannot listen on both sides.

### Which two chips

| Hub + BLE chip | Against two C6 |
|---|---|
| **S3 + C6** (preferred) | Same BLE. PSRAM for games and sessions on the hub side. No custom build on the S3. The S3 cannot be the BLE side: 9 links at most |
| **C5 + C6** | Also PSRAM and 240 MHz, but the XIAO C5 needs MicroPython v1.29.0, untested with our ESP-NOW code |
| **C6 + C5 as BLE** | Same 70-link limit. In MicroPython it means v1.29.0, which has our Splat regression. Reasonable only in ESP-IDF |

The C5's 5 GHz WiFi does not help: the C6 wands are 2.4 GHz only.

### BLE chip: which language

| | ESP-IDF | Custom MicroPython | Arduino (NimBLE-Arduino) |
|---|---|---|---|
| 12 links | Yes, a setting; its example covers up to 70 | Yes, rebuild with the cap raised | No: its docs give a maximum of 9 |
| Spreads links evenly in time | Yes (`ble_gap_common_factor_set`) | Not exposed | Not checked |
| Pauses | No garbage collector | Collector and interpreter lock can delay sends and presses | No garbage collector |
| Team cost | New toolchain | Current tools and driver | New toolchain |

Benefit of ESP-IDF here: likely steadier timing at 8 to 12 links. **Not measured**, and it does not fix the
missed presses above. So: MicroPython first, behind a small UART protocol. Move to ESP-IDF if step 3
shows late sends, dropped links or a heap shortage. The S3 stays in MicroPython either way.

## Proposed test order (stop at the first failure)

0. **Splat command limit, one Splat,** then old driver against new. See "Automated bench".
1. **Range.** One C6 logs RSSI and drops for Splats at real playground positions, with children or
   adults standing on them. Fail: go to B.
2. **Four Splats on one stock C6** with ESP-NOW traffic and the write queue. Proves the game shape and
   gives B its missing numbers.
3. **Raise the cap.** Build v1.28.0 with 13 connections on a BLE-only C6. Connect 6, 8, 10, 12; log heap
   per link, drops, and time to connect all. Soak 30 minutes.
4. **Add the ESP-NOW chip** and run a real game with wands.

Starting values for step 3:
- **Interval:** Espressif's rule is interval > ((longest packet x 2) + 150 us) x links, about 52 ms for 12
  at full 251-byte packets. Start at 60 ms. `connect_direct()` already accepts an interval.
- **Heap:** our notes give 2 to 6 KB per link, so 25 to 72 KB for 12, against about 143 KB free on a bare
  C6 with BLE up. Games run on the other chip.

## Automated bench (proposed, not built)

A laptop script drives the hub over USB, sensors watch the Splat, and the script scores each command.

| Question | Stimulus | Measured by | Extra parts |
|---|---|---|---|
| Colours skipped? | Two colours, a set gap apart, then a wait. A skipped second colour leaves the first showing | Colour sensor over the Splat, in a dark box | Colour sensor |
| Sounds skipped? | Two notes of different pitch, same gaps | Laptop microphone; script finds each pitch | None |
| Presses lost in our code? | Fake button changes fed to the driver on the hub, radio live | Driver counters against the known count | None |
| Presses lost in the Splat or radio? | Servo or solenoid taps, with a contact switch as the truth | Same counters | Tapper, switch |

- **Start without the colour sensor:** a wand's light sensor can tell lit from dark. It averages over
  100 ms, which is fine because the pair test reads the settled result.
- **Sweep:** gaps of 20, 30, 40, 50, 75, 100 and 150 ms, in random order, writes with and without
  acknowledgement, on at least 2 Splats. 300 pairs per setting: 0 misses then means under about 1 %.
- **Check itself:** each run starts and ends with 500 ms gaps. If those do not score 100 %, the run is void.
- **Output:** one line per command (time, gap, sent, seen), a summary table, and the shortest gap with no
  misses. That number replaces the 50 ms guess.
- **Later:** the same script reruns after each driver change and at 4, 8 and 12 Splats.

## What a Splat sends back, and commands we may be missing (proposed, not run)

**Replies known today:**
- **Delivery receipt:** the Splat's Bluetooth layer acknowledges a write sent "with response". Our driver
  does not ask for it. `Experiments/SplatWriteAck` did, and every write was acknowledged. It proves
  arrival, not that the colour or sound happened.
- **Switch state:** presses, and answers to `readSwitches` (median 16-112 ms on our benches, timed to the next
  notification of any kind).
- **No "I did it" message found.** The driver ignores any reply it does not recognise unless verbose, and no
  committed log shows one, so this has never been properly checked.

**Pattern in our command list (inferred):** commands are two bytes, and the second byte's first digit
matches the number of data bytes: `01 10` volume takes 1, `00 20` sound 2, `00 40` note 4, `01 50` LEDs 5,
`01 60` sequence 6, `01 70` flash 7. `identifySplat` is `00 10` but we send no data byte, so ours may be
incomplete. The numbering also has gaps (`02 20`, `03 20`, `00 50`, `00 60`, `00 70`, `07 00` up).

**Steps, safest first:**
1. **Ask the maker** for the command list. No public one was found in a search on 2026-12-22.
2. **Look only.** List every service and characteristic, read the readable ones, and log every reply to
   commands we already use. Our driver uses only `fff3` and `fff4` of service `fff0`.
3. **Try the known but untested commands:** `flashLEDs`, `playLEDSequence`, `readBattery`, `identifySplat`
   with a data byte, `playRecordedSound`. One flash or sequence command could replace many colour writes.
4. **Record the maker's app** with Android's Bluetooth log while using each feature. Real commands, no guessing.
5. **Guess the gaps last,** on one spare Splat, one command at a time, a health check after each.
   Risk: a wrong command could mute, reset, erase or disable it. Needs the user's go-ahead.

**Possible receipt without new commands:** send `readSwitches` straight after a command. A reply would show
the Splat was still processing commands after it. It would not prove the colour changed.

## Open questions

- How far apart are the Splats in a real session, and where would the box sit?
- Is the box wall or USB powered?
- How many games at once, and does any one game need all 12 Splats?

## Sources

- Connection limits: [ESP-IDF multi-connection guide](https://github.com/espressif/esp-idf/blob/master/docs/en/api-guides/ble/ble-multiconnection-guide.rst),
  [S3/C3 controller Kconfig](https://github.com/espressif/esp-idf/blob/master/components/bt/controller/esp32c3/Kconfig.in) (`BT_CTRL_BLE_MAX_ACT` range 1–10)
- Interval rule: [ESP-IDF central example](https://github.com/espressif/esp-idf/tree/master/examples/bluetooth/nimble/ble_multi_conn/ble_multi_conn_cent)
- MicroPython: [sdkconfig.ble](https://github.com/micropython/micropython/blob/master/ports/esp32/boards/sdkconfig.ble),
  [esp32 README](https://github.com/micropython/micropython/blob/master/ports/esp32/README.md),
  [nRF ble_drv.c](https://github.com/micropython/micropython/blob/master/ports/nrf/drivers/bluetooth/ble_drv.c)
- ESP-NOW on ESP-Hosted, still open: [esp-hosted-mcu #19](https://github.com/espressif/esp-hosted-mcu/issues/19)
- nRF 20 links: [CONFIG_BT_MAX_CONN](https://developer.nordicsemi.com/nRF_Connect_SDK/doc/v1.7-branch/kconfig/CONFIG_BT_MAX_CONN.html) (search extract)
- Six Splats per device: [Unruly Math guide](https://app.unrulysplats.com/unruly-resources/resources/supplemental-materials/getting-started-unruly-math.pdf) (search extract, not opened)
