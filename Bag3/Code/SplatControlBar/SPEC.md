# Splat control bar: spec

**NOT VERIFIED ON HARDWARE.** Started from `9b3310b1`. Built and tested off-device only: lights, knob, card reader, serial link, watchdog, and a draft game (`lib/`, `games/`, `tests/`). **Sections 2 and 3 are a proposal: the relay and the Bluetooth side wait for your OK.** *Est.* marks unmeasured numbers.

**Wiring:** use only GPIO22/23 for I2C (the icon display's code tries GPIO16, the bar's UART). The driver board's Grove LED output is also GPIO23: leave it empty.

## 1. States and knob

| State | Lights | Turn | Press | Hold 2 s |
|---|---|---|---|---|
| Idle or game | Rings mirror Splats, dots show battery | Enter knob mode | Enter knob mode | Stop game, clear all |
| Knob mode | Pointer blinks white, picks steady white, real Splat blinks | Move pointer | Pick or unpick | Same |
| Menu (two presses in 0.4 s) | Knob's own light shows the action | Choose move, free, cancel, disconnect or reset | Do it to the picks, or the pointer | Same |
| Move (relay only) | One holder's Splats blink white | Next wand or group | Give it the picks | Same |
| Bar fault | All dots double-blink purple | None | None | None |

- **Presses:** a pick shows at once and counts after 0.4 s, or on the next turn. A second press or a hold takes it back first.
- **Clear** stops lights and sound and keeps pairings. Only **disconnect** frees a spot. **Reset** reconnects to the same spot.
- **Knob mode ends** after 10 s unused. All timings, colors and pins are in `lib/bar_config.py`.
- **Dot priority:** pointer, error, pairing, battery. Purple comes after 5 failed tries, and 12 Splat errors blink out of step so they don't look like a bar fault.
- **Free** takes a Splat from its wand but keeps the pairing. **Move** and **free** need no cards. The knob code still has the old "match" by card.
- **Pairing** is open when no bar game runs and a spot is free; it may take a nearby companion's Splat. **Battery** dots stay off until a real reading exists.

## 2. Two modes

| | Bar game | Relay |
|---|---|---|
| When | A bar game was started | Any time no bar game runs |
| Runs on the bar | One `<slug>_bar.py` for all Splats ([GAMES.md](GAMES.md)) | No game: the bar passes on commands and presses |
| Wands | None, or any number, with roles | Wand game asks for Splats |
| Who decides | The bar | The wand game |

- **No mode switch.** Starting a bar game frees every relay Splat first. A request during a bar game is refused with `game`. "Stop" or a 2 s hold ends either, and frees every relay Splat.
- **Network:** the bar is one device of kind `splat_bar`. It gets games from a Dial or Box like other devices.

**Bar games with wands.** A wand sends `bar_in` every 2 s with its role. If the role is wrong or missing, the bar answers with `bar_role`. The bar sends the game's state in `bar_game` at each change and every second. Wands send `bar_say`. So a lost message or a restarted wand is corrected within about 2 s, and the bar knows the count.

## 3. Relay

Every message also carries the bar's address `b` and, once claimed, the class label `cls`. Max 240 bytes.

| Message | Direction | Carries | If lost |
|---|---|---|---|
| `bar_ask` | Wand to all | Request number, how many, group, game. No `b`: "which bars are here?" | Repeats every 0.3 s until answered; then every 5 s as a sign of life |
| `bar_here` | Bar to wand | Free Splats, and whether it already serves this group | Comes with the next ask |
| `bar_give` | Bar to wand or group | Assignment number and its spots, or a refusal (`full` with the free count, or `game`) | The same ask gets the same answer |
| `bar_cmd` | Wand to bar | Assignment, sequence number, up to 8 actions: Splat 0, 1, 2... of the assignment and a name, such as `turnred` | Acknowledged by the radio; tried 3 times, then the game is told |
| `bar_state` | Bar to wand or group | Press count of each Splat, which are down, which are connected | Sent at each change, again after 40 and 120 ms, and every second |
| `bar_free` | Both | Assignment, and why | A command to a freed assignment gets it again |

- **Press and release are one message.** The wand compares counts, so a lost press arrives late instead of never, and a repeat never counts twice.
- **By sender:** the bar looks up the sender's address, and drops commands with an old sequence or assignment number.
- **Restarts:** Splats stay reserved for **60 s** after the last message. A wand that asks again for the same game and number gets the same ones. One that asks for a different game loses its old ones. After a bar restart, wands get `gone` and ask again.
- **More than one bar:** a wand waits 0.3 s and picks the bar that already serves its group, or else the strongest signal. It ignores other bars from then on. If two bars gave Splats to one group at the same moment, the one with the lower address keeps it. Other classes' bars don't hear labeled messages.
- **More wands than the peer limit. Verified: 20 peers, and the broadcast address uses one** [5]. That limits who a device sends to, not who it hears. So wands send straight to the bar (one peer each), and the bar answers by broadcast with the wand's address or group in it. No limit on wands, and one message reaches a whole group. The price: the radio doesn't confirm answers, hence the repeats.

**Problems with the defaults**

1. **A restarted wand doesn't return to its game by itself.** It gets its Splats back when the child starts the game again. Until then, or for 60 s, nobody else can use them.
2. **"Newest" means the last to arrive at the bar.** Wands share no clock. Two wands changing the same Splat at once will flicker between their colors.
3. **Every wand in a group gets every press.** If each one counts it, the score is multiplied: the game needs one deciding wand, by today's `src` rule.
4. **Splats run out fast.** 12 wands asking for 4 each: 3 get them, 9 are refused. Games should ask for few, or by group. A request is all or nothing.
5. **A group needs a name.** Proposed: the team or role card the child taps, such as `red`, within one game and class.
6. **After the knob frees or moves a Splat,** the wand must not ask for it again by itself, or it undoes your choice.
7. **Delay:** radio, serial link and up to 50 ms spacing per Splat. *Est.* under 0.1 s each way, not measured.

## 4. Serial link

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

## 5. Knob and reader on one I2C bus

Both run at 100 kHz, untested together. The bar starts a card search, then asks "ready?" once per loop. While a card is read, the knob and lights run between its pages.

## 6. Bluetooth limit

**Stock MicroPython v1.28.0 stops at 4** [1], and so does our driver. Its ESP-IDF allows **up to 70 on the C6**, and Espressif's example log shows 14 [3]. **Two modes, set by `SPLAT_LIMIT`:** 4 on stock firmware (the default, for testing the rest first) and 12 on custom firmware. The custom build compiles; it has not run on a board. Steps: [BUILD_FIRMWARE.md](BUILD_FIRMWARE.md). Beyond 4, the driver also needs a higher cap and a way to find Splats while others are connected.

**What could make 12 impossible:** radio time (button checks alone are 80 writes a second), reconnects that starve live links, or the Splats' own timing limits. We have never run more than 4. Memory looks fine: about 26 KB (*est.*) of 144 KB free. **Fallback:** limit the bar to what the bench test holds, or add a third C6 on main's D8/D9 for 6 + 6 on custom firmware.

## 7. Memory on the main C6

**It should fit**, with Bluetooth on the other board. On a C6 wand (`Experiments/SplatHostBench/README.md`), the largest free block is 77.8 KB before ESP-NOW starts and 42.0 KB after. Compiling the largest game needs about 40 KB in one block, so keep bar games under 20 KB. **Brightness:** one function writes the LEDs and caps them at 25%, about 1.4 A at full white (*est.*). A setting above 40% is cut to 40%.

## 8. Ring order

```
 knob  [ 1]->[ 2]->[ 3]->[ 4]->[ 5]->[ 6]--+   tap      Data enters at 1.
       [ 7]<-[ 8]<-[ 9]<-[10]<-[11]<-[12]<-+   target   Numbers are spots.
```

A U needs one jumper, at the tap end. Seen from above: **mirrored when you solder from below**. Feed 5 V at both ends.

**Sources:** [1] MicroPython v1.28.0 `ports/esp32`: `boards/sdkconfig.ble`, both boards' `mpconfigboard.h`, `uart.h`, `uart.c`. [2] `sparkfun/Qwiic_Twist` firmware. [3] ESP-IDF v5.5.1: NimBLE `Kconfig.in`, `ble_multi_conn_cent` README, C6 GPIO guide. [4] Seeed `OPL_Kicad_Library`: `XIAO-ESP32-C6-SMD`, pad 17. [5] ESP-IDF v5.5.1 `esp_now.h`: `ESP_NOW_MAX_TOTAL_PEER_NUM` 20; MicroPython v1.28.0 `espnow` docs.
