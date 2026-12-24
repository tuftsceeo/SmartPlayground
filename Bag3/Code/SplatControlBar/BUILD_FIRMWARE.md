# Custom firmware for the bar's Bluetooth board

**NOT VERIFIED ON HARDWARE. Nothing here has been flashed.** Only the second XIAO ESP32-C6 (Bluetooth to the Splats) needs this, and only for more than 4 Splats. The main board runs stock MicroPython.

## Which firmware

| Mode | Firmware | `SPLAT_LIMIT` in `lib/bar_config.py`, on both boards |
|---|---|---|
| **4 Splats, start here** | Stock MicroPython v1.28.0, board `SEEED_XIAO_ESP32C6` | `4` (the default) |
| 12 Splats | This build | `12` |

Don't use `ESP32_GENERIC_C6` on either board: it puts a prompt on the pins of the serial link.

The build is the stock Seeed board plus two settings, in `firmware/SPLAT_BAR_BT/sdkconfig.splat12`: `CONFIG_BT_NIMBLE_MAX_CONNECTIONS=12` and `CONFIG_BT_NIMBLE_GATT_MAX_PROCS=12`. Both are 4 in stock MicroPython.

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

4. Check that both settings took. Each line must end in 12:

   ```bash
   grep -E "NIMBLE_MAX_CONNECTIONS|GATT_MAX_PROCS" build-SPLAT_BAR_BT/sdkconfig
   ```

The result is `build-SPLAT_BAR_BT/firmware.bin`.

## Install (later, on your go-ahead)

Follow `HARDWARE_PROTOCOL.md` and `docs_and_design/tests_and_notes/2026-12-16-flashing-procedure.md` first. **Do this before closing the case:** if a board does not enter its bootloader by itself, you need its BOOT button.

1. Plug in only the second XIAO. Find its port with `ls /dev/cu.usbmodem*`.
2. In the shell from step 3 above, with `PORT` set to that port. This erases every file on the board:

   ```bash
   esptool.py --chip esp32c6 --port $PORT erase_flash
   esptool.py --chip esp32c6 --port $PORT write_flash 0x0 build-SPLAT_BAR_BT/firmware.bin
   ```

3. If it can't connect: hold BOOT, tap RESET, release BOOT, then repeat step 2.
4. Tap RESET, then check the name. It must say `Splat bar BT 12-link`:

   ```bash
   python3 -m mpremote connect $PORT resume exec "import os; print(os.uname().machine)"
   ```

5. Copy the bar's files again and record the board in `DEVICE_VERSIONS.md`.

**Back to stock:** repeat step 2 with the v1.28.0 file for `SEEED_XIAO_ESP32C6` from micropython.org, and set `SPLAT_LIMIT = 4`.

## What was tested

- **Built:** the `make` commands of step 3 ran to the end on Linux on 2026-12-24, and step 4 showed 12 for both settings. The firmware file is 1.9 MB.
- **Built differently there:** ESP-IDF's installer could not reach Espressif's servers, so its Python packages came from PyPI and the `mdns` 1.1.0 component from Espressif's GitHub.
- **Not tested:** `install.sh` and `export.sh` as written, macOS, every install step, and whether the C6 holds 12 Splats.
