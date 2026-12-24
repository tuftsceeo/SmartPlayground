# Splat control bar: spec

**NOT VERIFIED ON HARDWARE.** Started from `9b3310b1`; nothing is built. *Est.* marks my own unmeasured numbers.

**Wiring conflict:** your wiring stands, but the icon display's I2C code can't be reused as is. It tries SDA on GPIO16 first, the bar's UART TX. The bar uses only 22/23. The driver board's Grove LED output is also GPIO23 (the bar's SCL): leave it empty.

## 1. States and knob

| State | Lights | Turn | Press | Hold 2 s |
|---|---|---|---|---|
| Idle or game | Rings mirror Splats, dots show battery | Enter knob mode | Enter knob mode | Stop game, clear all |
| Knob mode | Pointer blinks white, picks steady white, real Splat blinks | Move pointer | Pick or unpick | Same |
| Menu (two presses in 0.4 s) | Knob's own light shows the action | Disconnect, reset, match, cancel | Do it to the picks, or the pointer | Same |
| Match | Picks blink white | Cancel | Cancel | Same |
| Bar fault | All dots double-blink purple | None | None | None |

Knob mode, menu and match end after 10 s unused. Dot priority: pointer, error, pairing, battery.

| Missing or contradictory | Proposal (each is one setting) |
|---|---|
| "Clear" vs. a lost Splat keeping its spot | Clear lights and sound, keep spots; only *disconnect* frees one |
| "Reset" and "match" are undefined | Reset: reconnect to the same spot. Match: pick Splats, then tap a game card or wand sticker |
| Splats can't run different games at once | The game gets only the matched Splats |
| Error hides blue while reconnecting | Purple only after 5 failed tries |
| 12 Splat errors look like a bar fault | A fault blinks all 12 in step, empty spots too |
| Pointing overwrites a Splat's game lights | Restore them afterwards |
| When is pairing open? | When idle with a free spot (next spot blue). It may take a nearby companion's Splat |
| 2 LEDs per Splat arm, 1 per arm on the ring | Show the brighter |
| The driver ignores battery replies | Dots stay off until a bench test shows one |

## 2. How wands, hubs and games see it

**Recommendation: one device with 12 Splats.** Apps identify a device by its radio address, and the bar has one; 12 companions would need invented identities. It keeps the kind `splat_companion`, so code sending and scans still work, and answers `splat_join` for any of its Splats. What breaks:

- **Existing one-Splat games** play on spot 1 only: each runs its own endless loop on `splats.unit(0)`. Twelve copies would need 12 threads, about 60 KB of stacks (*est.*), which won't fit. Bar games must declare `SPLATS_LOCAL = 12`.
- **ChatBroadcast** refuses to send Splat files unless `SPLATS_LOCAL` is 1, so bar games go on over USB until that changes. Current companions refuse them too.
- **Wand games** that count companions by address see one; they must read `unit` (0 to 11).
- **Class and ID code** are per device, so all 12 Splats share them.

## 3. Serial link

**UART0 overlap: confirmed.** Boot text comes out on GPIO16 at every reset. MicroPython's `ESP32_GENERIC_C6` build also puts a prompt on UART0, where a `0x03` byte can stop the program; the `SEEED_XIAO_ESP32C6` build does not [1]. **Use the Seeed build on both boards** and open the link as UART1, 921600 baud.

Frame: `A5 5A`, type, sequence, length (max 128), data, CRC-16. Junk fails a check and the receiver looks for the next `A5 5A`.

| Message | Direction | If lost |
|---|---|---|
| HELLO: boot number, version, Splat limit | Both | Repeats until answered |
| SPOTS: 12 saved addresses | To Bluetooth | Resent until acknowledged |
| CMD: spot, action | To Bluetooth | Resent after 40 ms, duplicates ignored; newest color wins |
| EVENT: spot, press or release, count | To main | Resent until acknowledged |
| STATE: link, button, count, LEDs per spot | To main, every 250 ms | The next one corrects it |

- **Bluetooth board restarts:** new boot number, dots go blue, main resends SPOTS and colors.
- **Main restarts:** the Bluetooth board keeps its Splats and stops notes; main rebuilds from STATE. The game ends.
- **Silent for 1 s:** bar fault until HELLO returns.
- **Crash:** log, disconnect Splats, reset; a watchdog catches hangs. **Weak point:** after a hard hang, Splats can stay "connected" for minutes and may need a power cycle.

## 4. Knob and reader on one I2C bus

**Both should work at 100 kHz**, untested together. Our PN532 code runs at that speed, and the Twist supports up to 400 kHz [2].

The current reader call blocks up to 500 ms when there is no card. The bar will start a search, then ask "ready?" once per loop (under 1 ms, *est.*). A real card still takes 0.1 to 0.3 s (*est.*), with lights redrawn between pages. The Twist counts turns itself, so none are lost, but two quick presses may read as one.

## 5. Bluetooth limit

**Confirmed: stock MicroPython v1.28.0 stops at 4** [1], and so does our driver. Its ESP-IDF (5.5.1) allows **up to 70 on the C6**, and Espressif's example log shows 14 outgoing links [3].

**To get 12:** build custom firmware with `CONFIG_BT_NIMBLE_MAX_CONNECTIONS` and `CONFIG_BT_NIMBLE_GATT_MAX_PROCS` at 12 or more (both 4 today). The driver also needs a higher cap and a way to find Splats while others are connected.

**What could make 12 impossible:** radio time (button checks alone are 80 writes a second), reconnects (MicroPython listens nonstop while connecting, which can starve live links), or the Splats' own timing limits. We have never run more than 4. Memory looks fine: 4 links used 8.5 KB on a C6 bench, so 12 need about 26 KB (*est.*) of 144 KB free.

**Fallback:** (1) limit the bar to what the bench test holds; (2) add a third C6 on main's D8/D9 for 6 + 6, still on custom firmware. Two stock boards give only 8.

## 6. Memory on the main C6

**It should fit, because Bluetooth is on the other board.** Measured on a C6 wand unless marked:

| Item | Size |
|---|---|
| Largest free block before, then after, ESP-NOW starts | 77.8 KB, then 42.0 KB |
| Same with Bluetooth on that board (outside report) | About 22 KB |
| Single block needed to compile the largest game | About 40 KB |
| 96 LEDs, mirror and dots (*est.*); serial buffer | Under 3 KB; 4 KB |

Large games are tight, so keep bar games under 20 KB. **Brightness:** one function writes the LEDs and applies the cap; games never get the LED pin. 25% white is about 1.4 A (*est.*).

## 7. Ring order

```
 knob  [ 1]->[ 2]->[ 3]->[ 4]->[ 5]->[ 6]--+   tap      Data enters at 1.
       [ 7]<-[ 8]<-[ 9]<-[10]<-[11]<-[12]<-+   target   Numbers are spots.
```

A U keeps data wires short, with one jumper at the tap end. This is the view from above: **mirrored when you solder from below**. One table holds order, first LED and direction. Feed 5 V at both ends.

**Sources:** [1] MicroPython v1.28.0 `ports/esp32`: `boards/sdkconfig.ble`, both boards' `mpconfigboard.h`, `uart.h`, `uart.c`. [2] `sparkfun/Qwiic_Twist` firmware. [3] ESP-IDF v5.5.1: NimBLE `Kconfig.in`, `ble_multi_conn_cent` README. Ours: `docs_and_design/2026-10-06-ble-espnow-concurrency-research.md`, `Experiments/SplatHostBench/README.md`.
