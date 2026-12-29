# Splat control bar: spec

**NOT VERIFIED ON HARDWARE.** The one design document for the bar (session: Splat Bar). Started from `9b3310b1`. The two-mode design was **approved by the user on 2026-12-24**, and the broker rules in section 3 were set the same day. *Est.* marks unmeasured numbers.

- **Built, tested off-device only** (`lib/`, `games/`, `wand/`, `tests/`): lights, knob, card reader, serial link, watchdog, a draft game, 4 Splats on one board, and the relay with its wand side.
- **Ready for you to run:** what to pack and in which order is in [bench/TRIP.md](bench/TRIP.md).
- **Not built:** 12 spots in the bar itself, both main programs, the bench script for the reset wire. **They wait for the 12-Splat result:** if it fails, the hardware changes.

**Wiring:** use only GPIO22/23 for I2C (the icon display's code tries GPIO16, the bar's UART). The driver board's Grove LED output is also GPIO23: leave it empty.

## 1. States and knob

| State | Lights | Turn | Press | Hold 2 s |
|---|---|---|---|---|
| Idle or game | Rings mirror Splats, dots show battery | Enter knob mode | Enter knob mode | Stop game, clear all |
| Knob mode | Pointer blinks white, picks steady white, real Splat blinks | Move pointer | Pick or unpick | Same |
| Menu (two presses in 0.4 s) | Knob's own light shows the action | Choose move, free, cancel, disconnect or reset | Do it to the picks, or the pointer | Same |
| Move (relay only) | One holder's Splats blink white | Next wand or group | Give it the picks | Same |
| Bar fault | All arms double-blink red, dots off | None | None | None |

- **Presses:** a pick shows at once and counts after 0.4 s, or on the next turn. A second press or a hold takes it back first.
- **Clear** stops lights and sound and keeps pairings. Only **disconnect** frees a spot. **Reset** reconnects to the same spot.
- **Knob mode ends** after 10 s unused. All timings, colors and pins are in `lib/bar_config.py`.
- **Colors mean the same as on the icon display** (user, 2026-12-29; this replaces purple for errors): purple = reading a card, yellow = a part is missing, red = failed. **Bar fault in red is not decided by the user:** a device firmware session chose it, because purple now means a card.
- **Reading a card:** one soft purple pulse of all 12 dots, once per tap.
- **Splat error:** its dot double-blinks yellow, after 5 failed tries. A low battery is steady yellow.
- **Didn't work:** a game crashed, or a card can't be read, isn't known or was taken away too soon (user, 2026-12-29). All arms pulse red twice (1.2 s), after the card's purple pulse. The dots go on as they were.
- **Dot priority:** card, pointer, error, pairing, battery.
- **Move needs no card:** pick Splats, turn to the wand or group, press. **Free** takes a Splat from its wand but keeps the pairing. The knob shows only wands that have Splats: a refused one can't be chosen.
- **Pairing** is open when no bar game runs and a spot is free; it may take a nearby companion's Splat. **Battery** dots stay off until a real reading exists.

## 2. Two modes

| | Bar game | Relay (the default) |
|---|---|---|
| For | Whole-class broadcast games, up to 12 Splats | Smaller games |
| When | A bar game was started | Any time no bar game runs |
| Runs on the bar | One `<slug>_bar.py` for all Splats ([GAMES.md](GAMES.md)) | No game: the bar passes on commands and presses |
| Wands | None, or any number, with roles | A wand or icon display asks for Splats |
| Who decides | The bar | The game on the device that asked |

- **No mode switch.** Starting a bar game frees every relay Splat first. A request during a bar game is refused with `game`. "Stop" or a 2 s hold ends either, and frees every relay Splat.
- **Network:** the bar is one device of kind `splat_bar`. It gets games from a Dial or Box like other devices.

**Bar games with wands.** A wand sends `bar_in` every 2 s with its role. If the role is wrong or missing, the bar answers with `bar_role`. The bar sends the game's state in `bar_game` at each change and every second. Wands send `bar_say`, numbered, and repeat it until `bar_game` shows its number. So a lost message or a restarted wand is corrected within about 2 s, and the bar knows the count.

## 3. Relay

**The bar is a broker** (user, 2026-12-24). The whole bar is assigned, never single Splats, so there are **no Splat tags**. A wand or icon display asks for, say, 4 Splats. If 4 are free, the bar assigns them and passes messages between them and that wand or group. If not, it says so, and the game that asked is told. Below, "wand" also means an icon display that asks.

**Coded and simulated:** `lib/bar_relay.py` (bar) and `wand/splat_bar.py` (wand, a draft that is on no wand). JSON, at most 240 bytes; the longest seen is 225. `cls` is the class label. Addresses are 12 hex digits, and the sender's own is not repeated in the text.

| Message | Direction | Fields | If lost |
|---|---|---|---|
| `bar_ask` | Wand to all, then to one bar | `r` random request number, `n` how many, `game`, `g` group, `a` its share number or 0, `b` the bar. No `b`: "which bars are here?" | Repeats about every 0.35 s until answered, then every 5 s as a sign of life. Gives up after 6 s |
| `bar_here` | Bar to wand | `to`, `r`, `f` free Splats, `has` 1 if it already serves this wand or group | Comes with the next ask |
| `bar_give` | Bar to wand | `to`, `r`, `m` place in `w`, and `a q sp n d c` as below. Or a refusal: `no` = `full` or `game`, and `f` | The same ask gets the same answer |
| `bar_cmd` | Wand to bar | `r`, `q` 1-255, `do`: `[name, Splats, option]`, such as `["turnred","02"]` for Splats 0 and 2. Option: a part of the lights, or `hold` | One at a time, repeated every 0.1 s until `w` shows its `q` |
| `bar_state` | Bar to a wand or group | `a` share, `q` its own number, `sp` spot of each Splat (`0` = taken away), `n` presses so far, `d` down, `c` connected, `w` last `q` of each wand, `k` group key | Sent at each change, again after 40 and 120 ms, and every second |
| `bar_free` | Both | `to`, `r` or `a` (a whole share), `why`: `knob stop game old bye gone` | The bar remembers ended requests: a late copy gets it again |

- **Press and release are one message.** The wand compares counts, so a lost press arrives late instead of never, and a repeat never counts twice. The first counts a wand hears are its starting point.
- **By sender:** the bar looks up the sender's address and request number, and drops old command numbers and any name that is not a color, sound or note.
- **Groups** are named by the team tag the children tap, such as `red`, within one game and class: 40 wands at most. The first wand's number of Splats counts. The bar frees them when the last wand leaves or goes silent.
- **Restarts:** Splats stay reserved for **60 s** after the last message (`RELAY_HOLD_MS`). A wand that asks again for the same game and number gets the same ones: dark if it is alone, unchanged in a group. One that asks for something else loses its old ones. After a bar restart wands get `gone`, ask again, and send their colors again.
- **Knob:** a moved Splat leaves a hole, so the others keep their numbers. It starts dark at its new owner. Moving or freeing the last one ends the share, and the wand does not ask again by itself.
- **More than one bar:** a wand waits 0.3 s and picks the bar that already serves it, or else the strongest signal, even if that one is full. If two bars serve one group, everybody moves to the one with the lower address. Other classes' bars don't hear labeled messages.
- **More wands than the peer limit. Verified: 20 peers, and the broadcast address uses one** [5]. That limits who a device sends to, not who it hears. So wands send straight to the bar (one peer each), and the bar only broadcasts. One message reaches a whole group. The price: the radio doesn't confirm answers, hence the repeats.

**What the simulation shows** (`tests/test_relay.py`, 60 runs with different random losses, all passed). The loss rates are made up, and far worse than a room should be.

| Case | Result |
|---|---|
| 30% lost, 15% twice, 20% up to 150 ms late | About 550 presses, each exactly once and in order; every Splat ends in the last color sent |
| 60% lost, 30% twice, 30% late | Same, but in 17 of 60 runs a wand gave up after 6 s and had to start again |
| 25 wands in one group | Each hears every press. 38 messages a second, 7% of the air time (*est.*) |
| 25 wands asking for 1 Splat each | 12 get one, 13 are told `full` |
| Bar restart; group split over two bars | Everybody has Splats again. No child does anything |

**Open, for the user: the bar's messages can block the Dial's Start.** A wand on its idle screen reads about 2 messages a second and drops the rest. Bug Review's model (`REVIEW.md` D1, not measured): with one group pressing every 5 s, Start takes 3 s; with 3 groups pressing every second, 43% of Starts are lost. The cure is new firmware on **every** wand near a bar, which skips bar messages that are not for it. Fewer repeats alone don't solve it.

**Problems with the defaults**

1. **A restarted wand doesn't return to its game by itself.** It gets its Splats back when the child starts the game again. Until then, or for 60 s, nobody else can use them.
2. **"Newest" means the last to arrive at the bar.** Wands share no clock. Two wands changing the same Splat at once will flicker between their colors.
3. **Every wand in a group gets every press.** If each one counts it, the score is multiplied: the game needs one deciding wand, by today's `src` rule.
4. **Splats run out fast.** 12 wands asking for 4 each: 3 get them, 9 are refused. Games should ask for few, or by group. A request is all or nothing.
5. **Presses on different Splats can swap order** when a message was lost: each Splat's own order is always right.
6. **Delay:** radio, serial link and up to 50 ms spacing per Splat. *Est.* under 0.1 s each way, not measured.

## 4. Serial link

Boot text comes out on GPIO16 at every reset. MicroPython's `ESP32_GENERIC_C6` build also puts a prompt there, where a `0x03` byte can stop the program; the `SEEED_XIAO_ESP32C6` build does not [1]. **Use the Seeed build on both boards.** The link is UART1 at 921600 baud. Frame: `A5 5A`, type, sequence, length (max 128), data, CRC-16. Junk fails a check and is skipped.

| Message | Direction | If lost |
|---|---|---|
| HELLO: boot number, version, Splat limit | Both | Repeats until answered |
| SPOTS: 12 saved addresses | To Bluetooth | Resent until acknowledged |
| CMD: spot, action | To Bluetooth | Resent after 40 ms, duplicates ignored; newest color wins |
| EVENT: spot, press or release, count | To main | Resent until acknowledged |
| STATE: link, button, count, LEDs of one spot | To main, each spot every 250 ms | The next one corrects it |

**Bluetooth board restarts:** new boot number, dots go blue, main resends SPOTS and colors. **Main restarts:** the Bluetooth board keeps its Splats and stops notes; main rebuilds from STATE. The game ends. **Silent for 3 s:** bar fault until HELLO returns. HELLO goes out every 250 ms whatever else is sent: a board that is down comes back only by a HELLO.

**Crash recovery.** Each board has its own hardware watchdog (8 s), and any program error also restarts it. The Bluetooth board drops its Splats before a planned restart. After a hang it can't, so Splats may stay "connected" for minutes.

**Reset wire: yes, solder it.** Main D1 (GPIO1) to the second XIAO's **EN** pad restarts that board even when its watchdog isn't running yet.

- **Pad:** on the back, USB end up, second row of round pads, right-hand one (the D0 side). GND is beside it: a solder bridge holds the board in reset. Check first: EN reads near 0 ohm to GND only while the reset button is held [4].
- **Safe at boot:** GPIO1 is not a boot-mode, USB or console pin [3]. A stray pulse could only restart the second board, and the link recovers from that. Not confirmed: what GPIO1 does in the first moments of power-up.
- **Rule for the code:** open-drain, low for 10 ms, never driven high. Used after 10 s with the link **down**, not 10 s of silence: a half-broken link still carries messages. It doesn't free stuck Splats.

## 5. Knob and reader on one I2C bus

**Switch bounce is not measured, and the Twist does not filter it.** The code ignores changes for 30 ms after an edge. An edge the Twist misses can still cause one false 2 s hold, which stops the game: measure this before relying on the hold.

Both run at 100 kHz, untested together: [bench/WIRES.md](bench/WIRES.md) tests it. The bar starts a card search, then asks "ready?" once per loop. While a card is read, the knob and lights run between its pages.

## 6. Splats

**Coming and going** (`lib/bar_splats.py`). A sleeping Splat sends nothing, so the bar only connects to a Splat it heard within the last second. One that is asleep or away holds nobody up.

- **Searching goes on during play** while a Splat is missing, or while pairing is open and a spot is free. With any Splat connected it listens 30% of the time, otherwise all the time (`SEARCH_LIGHT`, `SEARCH_FULL`).
- **Own spot:** a spot keeps its Splat's address until you disconnect it. Missing Splats go before new ones.
- **One connect at a time,** 2 s at most, then the others' turn. The stack can't search during a connect [6].
- **Not measured:** all Splats share 24 send buffers. One that leaves range during a light show could fill them for about 2.6 s, so others miss colors (`REVIEW.md` Part 1).
- **Unknown until the bench run:** whether searching slows the connected Splats, and how fast real ones return.

**What tests with real Splats showed.** Branch `claude/super-splat-bench-results`, 2026-12-24, driver `9b3310b1`, 4 connected, 2 pressed.

| Finding | Evidence |
|---|---|
| 0 of 129 presses that reached the driver were lost (12 slow, 117 at own pace) | `15326696`, `runs/2026-12-24_164706_press/summary.md`, counted by hand: the tool's own count says 1 lost and 3 extra, a known fault of the tool |
| Message to game: median 14-15 ms, slowest 78 ms | Same |
| About 3 to 6 light, fast taps probably never registered on the Splat. No driver can recover those | Same: right twice in a row 6 times, or double presses. No video |
| Splats sometimes skip an announcement: 3 times here. Asking found one whole press, so **keep asking** | Same |
| A sleeping Splat stops advertising, and a tap wakes it with no power cycle | `128c839f`, known issue `2026-12-04-splat-pairing-and-sleep`. **Seen once,** 4 Splats |

| Old driver with the old Splat Piano: 595 of 800 made-up 60 ms taps lost. New driver: 0 of 800 | `5c556912`, commit message and `runs/2026-12-24_161114_ab/summary.md` |

**Which chip:** stay with the C6. Splat Control Planner's advice: an S3 only if much bigger games are wanted.

**Rules for all bar code:** never send soundOff (`02 00`) or allTasksOff (`04 00`), which mute a Splat. No sleeping in the main loop. Never keep only the latest press.

**The limit**

**Stock MicroPython v1.28.0 stops at 4** [1], and so does our driver. Its ESP-IDF allows **up to 70 on the C6**, and Espressif's example log shows 14 [3]. **Two modes, set by `SPLAT_LIMIT`:** 4 on stock firmware (the default, for testing the rest first) and 12 on custom firmware. The custom build is in `firmware/`; it has not run on a board. Steps: [BUILD_FIRMWARE.md](BUILD_FIRMWARE.md).

**Biggest unknown: more than 4 on one C6.** What could make 12 impossible: radio time (button checks alone are 80 writes a second), reconnects that starve live links, or the Splats' own timing limits. We have never run more than 4. Memory looks fine: about 26 KB (*est.*) of 144 KB free. **Test before anything else is built:** [bench/LINK_LIMIT.md](bench/LINK_LIMIT.md), with what the source says about each limit and the fallbacks (first choice: a second Bluetooth C6, 6 + 6).

## 7. Memory on the main C6

**It should fit**, with Bluetooth on the other board. On a C6 wand (`Experiments/SplatHostBench/README.md`), the largest free block is 77.8 KB before ESP-NOW starts and 42.0 KB after. Compiling the largest game needs about 40 KB in one block, so keep bar games under 20 KB. **Brightness:** one function writes the LEDs and caps them at 25%, about 1.4 A at full white (*est.*). A setting above 40% is cut to 40%.

## 8. Ring order

```
 knob  [ 1]->[ 2]->[ 3]->[ 4]->[ 5]->[ 6]--+   tap      Data enters at 1.
       [ 7]<-[ 8]<-[ 9]<-[10]<-[11]<-[12]<-+   target   Numbers are spots.
```

A U needs one jumper, at the tap end. Seen from above: **mirrored when you solder from below**. Feed 5 V at both ends.

**Sources:** [1] MicroPython v1.28.0 `ports/esp32`: `boards/sdkconfig.ble`, both boards' `mpconfigboard.h`, `uart.h`, `uart.c`. [2] `sparkfun/Qwiic_Twist` firmware. [3] ESP-IDF v5.5.1: NimBLE `Kconfig.in`, `ble_multi_conn_cent` README, C6 GPIO guide. [4] Seeed `OPL_Kicad_Library`: `XIAO-ESP32-C6-SMD`, pad 17. [5] ESP-IDF v5.5.1 `esp_now.h`: `ESP_NOW_MAX_TOTAL_PEER_NUM` 20; MicroPython v1.28.0 `espnow` docs. [6] MicroPython v1.28.0 `extmod/nimble/modbluetooth_nimble.c`; NimBLE `ble_gap.c`.
