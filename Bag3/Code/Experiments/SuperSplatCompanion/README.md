# Super splat companion (Bag3 experiment)

**Status:** Bag3 experiment, paper evaluation only (2026-12-22). No firmware written, nothing run on
hardware. Not a decision to replace `SplatCompanions/`.

**Question:** can one device serve 10–12 Splats, in a classroom of about 30 wands, 4–6 icon displays
and one teacher controller (Dial preferred)? This note checks an outside brief ("Multi-BLE Central
Hub to ESP-NOW Robot Swarm") against our code, bench records and primary sources.

## Conclusion

1. **12 links on one chip is a build setting on the ESP32-C6, not a silicon limit.** Our 4 is stock
   MicroPython's `CONFIG_BT_NIMBLE_MAX_CONNECTIONS`. No source or bench here shows 12 Splats running.
2. **Preferred single box:** two XIAO C6, one for BLE (custom MicroPython build, cap raised) and one
   for ESP-NOW, over UART. This is the existing `Stations/SplatCompanion/` design with a higher cap.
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
- One-to-many was removed on 2026-12-02 because it confused users ("One device = four devices but
  actually 5"). That hub was a wand that led a lobby. A fixed box may read differently; untested.
- Keep each Splat visible as its own item with its own ID code. Today's code comes from the
  companion's address, so it would have to come from the Splat's.
- `splat_join` is keyed on the Splat address, so stickers can keep working.
- Games are blocking `play()` loops, so 12 separate companion games cannot run in one hub. Use one
  game file with `splats.count` = N. `SplatGroup` already has that shape; the `SPLATS_LOCAL = 1` rule,
  ChatBroadcast knowledge and Simulator would change.
- Gain: one device decides. The 2026-12-04 Splat Piano problems came partly from several companions
  each acting as leader. It is also one download and one status reply instead of 12.

## Proposed test order (stop at the first failure)

1. **Range.** One C6 logs RSSI and drops for Splats at real playground positions, with children or
   adults standing on them. Fail: go to B.
2. **Four Splats on one stock C6** with ESP-NOW traffic and the write queue. Proves the game shape and
   gives B its missing numbers.
3. **Raise the cap.** Build v1.28.0 with 13 connections on a BLE-only C6. Connect 6, 8, 10, 12; log heap
   per link, drops, and time to connect all. Soak 30 minutes.
4. **Add the ESP-NOW C6** and run a real game with wands.

Starting values for step 3:
- **Interval:** Espressif's rule is interval > ((longest packet x 2) + 150 us) x links, about 52 ms for 12
  at full 251-byte packets. Start at 60 ms. `connect_direct()` already accepts an interval.
- **Heap:** our notes give 2 to 6 KB per link, so 25 to 72 KB for 12, against about 143 KB free on a bare
  C6 with BLE up. It fits only if game code stays small.

## Open questions

- How far apart are the Splats in a real session, and where would the box sit?
- Is the box wall or USB powered?
- Do games need all 12 Splats together, or groups of 4?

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
