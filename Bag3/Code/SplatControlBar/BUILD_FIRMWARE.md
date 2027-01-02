# Custom firmware for the bar's Bluetooth board

**The built file held 12 devices on one C6 for an hour on 2027-01-01** (branch `claude/splat-12-devices`, `bench/twelve/2027-01-01-report.md`). Not tried in the bar itself. Only the second XIAO ESP32-C6 (Bluetooth to the Splats) needs this, and only for more than 4 Splats. The main board runs stock MicroPython.

## Which firmware

| Mode | Firmware | `SPLAT_LIMIT` in `lib/bar_config.py`, on both boards |
|---|---|---|
| **12 Splats** | This build | `12` (the default) |
| 4 Splats, the fallback | Stock MicroPython v1.28.0, board `SEEED_XIAO_ESP32C6` | `4` |

Don't use `ESP32_GENERIC_C6` on either board: it puts a prompt on the pins of the serial link.

**The built file is `firmware/splat_bar_bt_12link_v1.28.0.bin`,** so you only need the build steps to change something. To test it on a spare C6, with a backup first: [bench/LINK_LIMIT.md](bench/LINK_LIMIT.md).

- **SHA-256:** `c59e5ba7b14f5be133dbe951dafc618557ec97e5b0cefc0b79072a43d4db9b98`
- **Made from:** MicroPython v1.28.0 (`e0e9fbb1`), ESP-IDF v5.5.1 (`fcae3288`), 2026-12-25. 1931520 bytes, written at address 0.
- **It calls itself** `v1.28.0-dirty`, because of the `mdns` change at the end of this file.

The build is the stock Seeed board plus four settings, in `firmware/SPLAT_BAR_BT/sdkconfig.splat12`:

| Setting | Stock | Here |
|---|---|---|
| `CONFIG_BT_NIMBLE_MAX_CONNECTIONS` | 4 | 12 |
| `CONFIG_BT_NIMBLE_GATT_MAX_PROCS` | 4 | 12 |
| `CONFIG_BT_LE_CONN_RESERVED_MEMORY_COUNT` | 2 | 12 |
| `CONFIG_BT_NIMBLE_MSYS_1_BLOCK_COUNT` | 24 | 50 |

The first is the limit itself. The other three are precautions.

## Build

On macOS or Linux, with git, cmake, ninja and Python 3 installed. Use a folder whose path has no spaces.

1. Get ESP-IDF v5.5.1, the version MicroPython v1.28.0 recommends:

   ```bash
   mkdir -p ~/splatbar && cd ~/splatbar
   git clone -b v5.5.1 --depth 1 --recursive --shallow-submodules https://github.com/espressif/esp-idf.git
   ./esp-idf/install.sh esp32c6
   ```

2. Get MicroPython v1.28.0 and build its cross compiler:

   ```bash
   git clone -b v1.28.0 --depth 1 https://github.com/micropython/micropython.git
   make -C micropython/mpy-cross
   ```

3. Build. Change `REPO` to where this repository is:

   ```bash
   REPO=~/SmartPlayground
   source esp-idf/export.sh
   cd micropython/ports/esp32
   make BOARD=SPLAT_BAR_BT BOARD_DIR="$REPO/Bag3/Code/SplatControlBar/firmware/SPLAT_BAR_BT" submodules
   make BOARD=SPLAT_BAR_BT BOARD_DIR="$REPO/Bag3/Code/SplatControlBar/firmware/SPLAT_BAR_BT"
   ```

4. Check that the settings took: 12, 12, 12 and 50. If you built before, delete `build-SPLAT_BAR_BT` first, or the old values stay:

   ```bash
   grep -E "BT_NIMBLE_MAX_CONNECTIONS|GATT_MAX_PROCS|CONN_RESERVED|MSYS_1_BLOCK_COUNT" build-SPLAT_BAR_BT/sdkconfig
   ```

The result is `build-SPLAT_BAR_BT/firmware.bin`.

## Install (later, on your go-ahead)

Follow `HARDWARE_PROTOCOL.md` and `docs_and_design/tests_and_notes/2026-12-16-flashing-procedure.md` first. **Do this before closing the case:** if a board does not enter its bootloader by itself, you need its BOOT button.

1. **Keep the reset wire quiet.** A running main board resets the second one about 12 s after the serial link goes silent, then every 30 s, in the middle of your work too. Any one of these is enough:
   - unplug the main board, if the two don't share power,
   - or take the D1 wire off,
   - or stop the main board's program for good: `python3 bench/two_boards.py --main PORT1 --bt PORT2 --remove` takes it off both boards.

   Ctrl-C alone isn't enough: a reset or a power cut starts the program again.
2. Plug in the second XIAO. Find its port with `ls /dev/cu.usbmodem*`.
3. In the shell from step 3 above, with `PORT` set to that port. This erases every file on the board:

   ```bash
   esptool.py --chip esp32c6 --port $PORT erase_flash
   esptool.py --chip esp32c6 --port $PORT write_flash 0x0 build-SPLAT_BAR_BT/firmware.bin
   ```

4. If it can't connect: hold BOOT, tap RESET, release BOOT, then repeat step 3.
5. Tap RESET, then check the name. It must say `Splat bar BT 12-link`:

   ```bash
   python3 -m mpremote connect $PORT resume exec "import os; print(os.uname().machine)"
   ```

6. Copy the bar's files again, the main board's last, and record the board in `DEVICE_VERSIONS.md`.

**Back to stock:** repeat steps 1 to 3 with the v1.28.0 file for `SEEED_XIAO_ESP32C6` from micropython.org, and set `SPLAT_LIMIT = 4`.

## What was tested

- **Built:** the `make` commands of step 3 ran to the end on Linux on 2026-12-25, step 4 showed all four values, and esptool found the checksum and hash of the image valid.
- **Built differently there:** ESP-IDF's installer could not reach Espressif's servers, so its Python packages came from PyPI and the `mdns` 1.1.0 component from Espressif's GitHub.
- **Not tested:** `install.sh` and `export.sh` as written, and macOS. A board was flashed for the run of 2027-01-01; whether with these exact steps is not recorded.
