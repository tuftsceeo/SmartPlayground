# Splat control bar: spec

**NOT VERIFIED ON HARDWARE.** Started from `9b3310b1`. Built and tested off-device only: lights, knob, card reader, serial link, watchdog (`lib/`, `tests/`). **Section 2 waits for your OK.** *Est.* marks unmeasured numbers.

**Wiring:** use only GPIO22/23 for I2C (the icon display's code tries GPIO16, the bar's UART). The driver board's Grove LED output is also GPIO23: leave it empty.

## 1. States and knob

| State | Lights | Turn | Press | Hold 2 s |
|---|---|---|---|---|
| Idle or game | Rings mirror Splats, dots show battery | Enter knob mode | Enter knob mode | Stop game, clear all |
| Knob mode | Pointer blinks white, picks steady white, real Splat blinks | Move pointer | Pick or unpick | Same |
| Menu (two presses in 0.4 s) | Knob's own light shows the action | Choose match, cancel, disconnect or reset | Do it to the picks, or the pointer | Same |
| Match | Picks blink white, waiting for a card | Cancel | Cancel | Same |
| Bar fault | All dots double-blink purple | None | None | None |

- **Presses:** a pick shows at once and counts after 0.4 s, or on the next turn. A second press or a hold takes it back first.
- **Clear** stops lights and sound and keeps pairings. Only **disconnect** frees a spot. **Reset** reconnects to the same spot.
- **Knob mode ends** after 10 s unused. All timings, colors and pins are in `lib/bar_config.py`.
- **Dot priority:** pointer, error, pairing, battery. Purple comes after 5 failed tries, and 12 Splat errors blink out of step so they don't look like a bar fault.
- **Pairing** is open when idle with a free spot; it may take a nearby companion's Splat. **Battery** dots stay off until a real reading exists.

## 2. One-Splat games on every spot

| | a. 12 identities | **b. One device, a game copy per spot** | c. Games written for 12 |
|---|---|---|---|
| Today's one-Splat games | Every spot | Every spot | Spot 1 only |
| Memory, 12 copies of Splat Piano | As b, plus 12 identities | **25 KB**, or 12 KB sharing one compiled copy | One copy, about 6 KB |
| Has to change | Dial, Box and ChatBroadcast | Only the bar | ChatBroadcast's `SPLATS_LOCAL` check |
| Breaks | Every app that identifies a device by radio address: a board sends from one | Wand games that count companions by address see 1 | All existing games but on one spot |

**Recommendation: b, with one compiled copy per spot.** Sizes were measured on 32-bit MicroPython 1.28.0 on a PC, not on a C6.

- **How it runs:** a game loops forever, so 12 can't simply be called. The bar turns each `time.sleep_ms()` in `play()` into a pause and runs the next spot. All the one-Splat games checked sleep only there.
- **Why not share the code:** on stock MicroPython, shared copies also share global variables (tested), so a score kept in one would mix spots. Separate copies cost 13 KB more.
- **How many fit:** 12 copies of Splat Piano use 25 KB of about 175 KB free on a C6 wand, before the bar's own 28 KB. **Speed is the open question:** 12 loops on a C6 are unmeasured.
- **The bar must also** give each copy its own ID, pass one copy's broadcasts to the others (a radio can't hear itself; Splat Piano deals notes this way), and put the spot number in `unit`.
- **Won't work:** a game that sleeps in a helper function is refused with an error, and one that never sleeps blocks the bar.
- **Splat Piano over radio:** its note list passes the 250-byte limit at 9 Splats, in any option. Copies on the bar still get it, other devices don't.
- **Different games at once** will work. **Games for all 12** declare `SPLATS_LOCAL = 12` and run as one copy with `unit(0)` to `unit(11)`; ChatBroadcast's check must allow 12.

**Radio messages 12 identities would add:** status replies per scan (24 instead of 2), and 12 times the settings replies and code downloads (a Dial serves 6 at once). Game broadcasts multiply by 12 in b too.

## 3. Serial link

Boot text comes out on GPIO16 at every reset. MicroPython's `ESP32_GENERIC_C6` build also puts a prompt there, where a `0x03` byte can stop the program; the `SEEED_XIAO_ESP32C6` build does not [1]. **Use the Seeed build on both boards.** The link is UART1 at 921600 baud. Frame: `A5 5A`, type, sequence, length (max 128), data, CRC-16. Junk fails a check and is skipped.

| Message | Direction | If lost |
|---|---|---|
| HELLO: boot number, version, Splat limit | Both | Repeats until answered |
| SPOTS: 12 saved addresses | To Bluetooth | Resent until acknowledged |
| CMD: spot, action | To Bluetooth | Resent after 40 ms, duplicates ignored; newest color wins |
| EVENT: spot, press or release, count | To main | Resent until acknowledged |
| STATE: link, button, count, LEDs of one spot | To main, each spot every 250 ms | The next one corrects it |

**Bluetooth board restarts:** new boot number, dots go blue, main resends SPOTS and colors. **Main restarts:** the Bluetooth board keeps its Splats and stops notes; main rebuilds from STATE. The game ends. **Silent for 1 s:** bar fault until HELLO returns.

**Crash recovery.** Each board has its own hardware watchdog (8 s), and any program error also restarts it. The Bluetooth board drops its Splats before a planned restart. After a hang it can't, so Splats may stay "connected" for minutes.

**Reset wire: yes, solder it.** Main D1 (GPIO1) to the second XIAO's **EN** pad restarts that board even when its watchdog isn't running yet.

- **Pad:** on the back, USB end up, second row of round pads, right-hand one (the D0 side). GND is beside it: a solder bridge holds the board in reset. Check first: EN reads near 0 ohm to GND only while the reset button is held [4].
- **Safe at boot:** GPIO1 is not a boot-mode, USB or console pin [3]. A stray pulse could only restart the second board, and the link recovers from that. Not confirmed: what GPIO1 does in the first moments of power-up.
- **Rule for the code:** open-drain, low for 10 ms, never driven high. Used after 10 s of silence. It doesn't free stuck Splats.

## 4. Knob and reader on one I2C bus

Both run at 100 kHz, untested together. The bar starts a card search, then asks "ready?" once per loop. While a card is read, the knob and lights run between its pages.

## 5. Bluetooth limit

**Stock MicroPython v1.28.0 stops at 4** [1], and so does our driver. Its ESP-IDF allows **up to 70 on the C6**, and Espressif's example log shows 14 [3]. **Two modes, set by `SPLAT_LIMIT`:** 4 on stock firmware (the default, for testing the rest first) and 12 on custom firmware. The custom build compiles; it has not run on a board. Steps: [BUILD_FIRMWARE.md](BUILD_FIRMWARE.md). Beyond 4, the driver also needs a higher cap and a way to find Splats while others are connected.

**What could make 12 impossible:** radio time (button checks alone are 80 writes a second), reconnects that starve live links, or the Splats' own timing limits. We have never run more than 4. Memory looks fine: about 26 KB (*est.*) of 144 KB free. **Fallback:** limit the bar to what the bench test holds, or add a third C6 on main's D8/D9 for 6 + 6 on custom firmware.

## 6. Memory on the main C6

**It should fit**, with Bluetooth on the other board. On a C6 wand (`Experiments/SplatHostBench/README.md`), the largest free block is 77.8 KB before ESP-NOW starts and 42.0 KB after. Compiling the largest game needs about 40 KB in one block, so keep bar games under 20 KB. **Brightness:** one function writes the LEDs and caps them at 25%, about 1.4 A at full white (*est.*). A setting above 40% is cut to 40%.

## 7. Ring order

```
 knob  [ 1]->[ 2]->[ 3]->[ 4]->[ 5]->[ 6]--+   tap      Data enters at 1.
       [ 7]<-[ 8]<-[ 9]<-[10]<-[11]<-[12]<-+   target   Numbers are spots.
```

A U needs one jumper, at the tap end. Seen from above: **mirrored when you solder from below**. Feed 5 V at both ends.

**Sources:** [1] MicroPython v1.28.0 `ports/esp32`: `boards/sdkconfig.ble`, both boards' `mpconfigboard.h`, `uart.h`, `uart.c`. [2] `sparkfun/Qwiic_Twist` firmware. [3] ESP-IDF v5.5.1: NimBLE `Kconfig.in`, `ble_multi_conn_cent` README, C6 GPIO guide. [4] Seeed `OPL_Kicad_Library`: `XIAO-ESP32-C6-SMD`, pad 17.
