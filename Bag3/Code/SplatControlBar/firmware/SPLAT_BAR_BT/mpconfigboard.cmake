# Seeed XIAO ESP32C6 board of MicroPython v1.28.0, plus sdkconfig.splat12.
# The first four paths are relative to micropython/ports/esp32.
set(IDF_TARGET esp32c6)

set(SDKCONFIG_DEFAULTS
    boards/sdkconfig.base
    boards/sdkconfig.riscv
    boards/sdkconfig.c6
    boards/sdkconfig.ble
    ${MICROPY_BOARD_DIR}/sdkconfig.splat12
)
