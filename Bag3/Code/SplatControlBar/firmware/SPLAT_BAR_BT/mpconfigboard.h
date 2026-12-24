// Same pins as boards/SEEED_XIAO_ESP32C6. No UART REPL: GPIO16/17 carry the link.
// os.uname() shows this name, which tells a custom board from a stock one.
#define MICROPY_HW_BOARD_NAME               "Splat bar BT 12-link"
#define MICROPY_HW_MCU_NAME                 "ESP32C6"

#define MICROPY_HW_I2C0_SCL  (23)
#define MICROPY_HW_I2C0_SDA  (22)

#define MICROPY_HW_SPI1_MOSI (18)
#define MICROPY_HW_SPI1_MISO (20)
#define MICROPY_HW_SPI1_SCK  (19)
