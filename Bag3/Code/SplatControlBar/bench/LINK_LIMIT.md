# Splat Bar bench: how many Splats one C6 holds

**NOT VERIFIED ON HARDWARE.** The firmware compiles and the scripts pass in simulation (`tests/test_limit.py`). Nobody has flashed or run either.

**Question:** does one C6 hold 12 Splats at once, on our custom firmware? If not, the bar needs more Bluetooth boards (last section).

## You need

- **One spare XIAO C6,** for example a spare wand. Its flash gets erased, so step 1 saves it first.
- **Boards that act as Splats:** any ESP32-C6 or S3 with MicroPython and a USB cable, up to 4 pretend Splats each. Nothing is saved on them; a reset brings their own program back. Not the M5 devices (their firmware differs).
- **Real Splats, if you have some,** asleep: on, and left alone for 5 minutes.
- A Mac with `python3 -m pip install mpremote esptool`. Quit Thonny. Switch other Splats, companions and hubs off.

| To reach | Boards that act as Splats | Real Splats |
|---|---|---|
| 5 | 1 | 1 |
| 8 | 2 (or 1) | 0 (or 4) |
| 12 | 3 (or 2) | 0 (or 4) |

## Do

Put `PORT` on the spare C6's port, alone on USB. Follow `HARDWARE_PROTOCOL.md` and the flashing procedure first.

1. **Save the spare C6.** The file must be 4194304 bytes:

   ```bash
   python3 -m mpremote connect list
   python3 -m esptool --chip esp32c6 --port $PORT read_flash 0 0x400000 spare_backup.bin
   ls -l spare_backup.bin
   ```

2. **Check the firmware file and install it.** The first command must print `OK`; the second erases the board:

   ```bash
   cd Bag3/Code/SplatControlBar/firmware && shasum -a 256 -c *.sha256
   python3 -m esptool --chip esp32c6 --port $PORT erase_flash
   python3 -m esptool --chip esp32c6 --port $PORT write_flash 0x0 splat_bar_bt_12link_v1.28.0.bin
   ```

3. **Plug in the other boards and run.** About 6 minutes. With real Splats, add `--real 4` and tap one each time it asks:

   ```bash
   cd ../bench && python3 -m mpremote connect list
   python3 link_limit.py --port $PORT --pretend PORT1 PORT2 PORT3
   ```

   A wand with a u.FL antenna fitted also needs `--external-antenna`.
4. **Put the spare C6 back as it was:**

   ```bash
   python3 -m esptool --chip esp32c6 --port $PORT write_flash 0x0 spare_backup.bin
   ```

**With real Splats, add `--carry` as well** (next section). It takes 3 minutes more.

**Optional control:** with stock MicroPython v1.28.0 on the spare C6 instead, `--target 5` must stop at 4 with error 12 (ENOMEM). That shows the bench sees the limit.

## Pass marks

It adds one Splat at a time, stops at the first failure and names it. At **5, 8 and 12** it holds them for 60 s. The marks are my choice, at the top of `link_limit.py`:

- **None drops out,** joining included.
- **No press message missing.** Pretend Splats press themselves at random and count their messages.
- **Slowest press message to game: 150 ms.**
- **Question to answer:** at most 60 ms slower than with 4 Splats, never over 400 ms.
- **At least 20 KB of Bluetooth memory free,** slowest loop 50 ms.
- **At the end** one leaves, and a Splat is back on its spot within 10 s without disturbing the others.

**If it fails,** run it once more with `--interval 75`. A longer connection interval gives each link more radio time, and costs up to 45 ms per message.

Results: `bench/runs/<date>_<time>_limit/`: `summary.md`, `results.json`, `raw.txt`, and one file per pretend board.

**What pretend Splats don't show:** how a real Splat's radio copes, range, and a real Splat's own limits. A pass with pretend ones is a yes for the C6, not yet for 12 real Splats.

## Light show: does one Splat out of range disturb the others?

**Works with 2 real Splats, on stock firmware too, without flashing:** a C6 with stock MicroPython v1.28.0 and no `main.py`.

```bash
python3 link_limit.py --port $PORT --real 2 --carry        # about 5 minutes; --real 4 is better
```

1. **Tap** each Splat when asked. The test then holds them for a minute and lets one go and come back.
2. **Pick up** the one that turns white, and press Enter. All Splats now change color together, 5 times a second.
3. **Carry** it out of the room until the script says stop. Don't switch it off. Watch the others, or have someone watch.
4. **Bring** it back, and say whether the others kept changing together.

**Pass:** none of the others drops out, every color goes out to them, and none stays on one color for more than 500 ms.

**Why it may fail:** the stack goes on accepting commands for a Splat that has just gone, for about 2.6 s, and all Splats share its send buffers. In simulation 24 buffers (stock) run full and the others miss colors; 50 (our firmware) do not. That rests on an assumed way of sharing, so only this test tells. If it fails, the bar must stop sending to a Splat that has gone quiet; I would build that into the bar's own files.

The summary shows, for each part of the walk, the colors that never went out, the writes the stack refused, and the longest time on one color.

## What the source code says

Read in ESP-IDF v5.5.1 and MicroPython v1.28.0, not tried:

| Possible limit | Finding |
|---|---|
| Links in the Bluetooth stack | Stock MicroPython sets 4. The C6 allows 1 to 70. Ours: 12 |
| Links in the closed radio library | Takes its number from the same setting. **No second setting to raise** |
| MicroPython itself | No limit of its own found |
| Memory | About 1 KB per link. Ours reserves all 12 at start; the default reserves 2 |
| Message buffers | Ours 50, stock 24. Espressif uses 50 for 35 links |
| **Radio time: the likeliest limit** | MicroPython asks for one exchange per link every 30 to 50 ms. Espressif advises more than 52 ms for 12 links with full-size packets. Splat messages are far shorter, so it may fit |

Espressif's example log shows 14 links on a C6, with a scheduling function that MicroPython does not call.

**Why an earlier attempt may have failed** (guesses): the setting has to be in the board's own `sdkconfig` file, after `sdkconfig.ble`, or the 4 there wins; an old build folder keeps the old value; and our own driver also stops at 4.

## If 12 fails

| Way | Holds | Added parts | Wiring | Code |
|---|---|---|---|---|
| 1 Bluetooth C6, custom (today's plan) | 12 | None | As in `SPEC.md` | As designed |
| **2 Bluetooth C6, custom,** if one holds 6 or more | 6 + 6 | 1 XIAO C6 | Second serial link on main's D8/D9, reset wire on D10 | Small: main runs two links and maps each spot to a board. Only one board pairs at a time |
| 3 Bluetooth C6, stock, if custom firmware is no use | 4 + 4 + 4 | 2 XIAO C6 | Main has only 2 serial ports on its edge pins, so the third board hangs behind the second | More: the second board also passes messages on |

**My pick if 12 fails but 6 holds: two boards on custom firmware.** The relay, games, lights and knob stay the same in all three. Not checked: room in the case, power for a third or fourth XIAO, how several radios side by side disturb each other, and prices.

**An ESP32-C5 instead?** It would need a new board and gains nothing in this setting: ESP-IDF v5.5.1 allows the same 1 to 70. MicroPython v1.28.0 has a generic C5 build, so v1.29 is not required. I saw no Seeed XIAO C5 board file in v1.28.0. Not tried.
