# Icon display prototype 2 — wiring

> **Pins changed on the assembled board (user, 2026-12-03):** button on **D4 (GPIO22)**, NFC I2C on
> **D5 (GPIO23) / D6 (GPIO16)**, SDA/SCL order not yet confirmed. The pin tables below still show the
> first draft (button D1, I2C D4/D5). `lib/pins_v2.py` is current.

Draft, 2026-12-01. Not yet built or tested. This replaces the Seeed LED driver board with a
buck-boost converter and an SN74AHCT125N level shifter, and adds a push button.

**Compatibility:** The LED data pin (GPIO0), I2C pins (22/23) and onboard antenna all match the
current `icon_display` entry in `lib/hubtype.py`, so the existing firmware drives the panel
unchanged. The NFC reader and the button are the exceptions; see *Firmware gaps* below.

## Block diagram

```
 12 V BATTERY
  (+) ──[ FUSE 3–4 A slow ]──[ SWITCH ]──► VIN+ ┌──────────────────┐ VOUT+ ──► +5V BUS
  (−) ─────────────────────────────────────► VIN− │ BUCK-BOOST 5V/4A │ VOUT− ──► GND BUS
                                                  └──────────────────┘

 +5V BUS ──┬─────────────────────────────────────────────► MATRIX +5V   (18 AWG)
           │                       ┌─ 1000 µF ≥10 V ─┐     (at the matrix input)
           │                       +5V              GND
           ├──► 74AHCT125 pin 14 (VCC)  ── 0.1 µF ── pin 7 (GND)
           └──►|── 1N5819 Schottky ──► XIAO 5V pin
              anode            cathode

 GND BUS ──┬──► MATRIX GND (18 AWG)
           ├──► 74AHCT125 pin 7
           ├──► XIAO GND
           ├──► PN532 GND
           └──► BUTTON (one leg)

            XIAO ESP32-C6                     SN74AHCT125N (DIP-14)            16x16 WS2812B
        ┌──────────────────┐               ┌────────────────────┐
        │ D0  / GPIO0  ────┼──────────────►│ 2  1A        1Y  3 │──[330 Ω]──► DIN
        │                  │      GND ────►│ 1  1OE (low = on)  │
        │ D1  / GPIO1  ────┼──┐            │ 14 VCC  (+5V)      │
        │                  │  │            │ 7  GND             │
        │ D4  / GPIO22 SDA ┼──┼──┐         └────────────────────┘
        │ D5  / GPIO23 SCL ┼──┼──┼──┐
        │ 3V3 ─────────────┼──┼──┼──┼──┐
        │ GND              │  │  │  │  │
        │ 5V  ◄── diode    │  │  │  │  │         PN532 module (I2C: switch 1 ON, 2 OFF)
        └──────────────────┘  │  │  │  └────────► VCC
                              │  │  └───────────► SCL
                              │  └──────────────► SDA
                              │          GND ───► GND
                              │
                              └──[ PUSH BUTTON ]── GND   (internal pull-up)
```

## Connection table

| From | To | Wire | Notes |
|---|---|---|---|
| Battery + | Fuse → switch → buck-boost VIN+ | 18 AWG | Fuse within a few cm of the battery. |
| Battery − | Buck-boost VIN− | 18 AWG | |
| Buck-boost VOUT+ | +5V bus | 18 AWG | Set or confirm 5.0 V on a meter **before** connecting loads. |
| Buck-boost VOUT− | GND bus | 18 AWG | Single ground bus; every GND returns here. |
| +5V bus | Matrix +5V | 18 AWG | Use the matrix's power leads, not the thin data-connector wire. |
| GND bus | Matrix GND | 18 AWG | |
| 1000 µF electrolytic | Across matrix +5V / GND | — | At the matrix input. Observe polarity. |
| +5V bus | 1N5819 anode; cathode → XIAO 5V | 22 AWG | Blocks back-feed between USB VBUS and the 5V bus (see note). |
| XIAO GND | GND bus | 22 AWG | |
| +5V bus | 74AHCT125 pin 14 | 22 AWG | 0.1 µF ceramic from pin 14 to pin 7, close to the chip. |
| GND bus | 74AHCT125 pin 7 | 22 AWG | |
| XIAO D0 (GPIO0) | 74AHCT125 pin 2 (1A) | 22–24 AWG | `led_pin: 0` in `hubtype.py`. |
| GND | 74AHCT125 pin 1 (1OE) | — | Active low: tied to GND keeps channel 1 always on. |
| 74AHCT125 pin 3 (1Y) | 330 Ω → matrix DIN | 22–24 AWG | Resistor at the matrix end. Keep this run short. |
| GND | 74AHCT125 pins 5, 9, 12 (unused A inputs) | — | Do not leave CMOS inputs floating. |
| +5V | 74AHCT125 pins 4, 10, 13 (unused OE) | — | Disables the unused channels. |
| XIAO D4 (GPIO22) | PN532 SDA | 22–24 AWG | Same bus pins as the wand. |
| XIAO D5 (GPIO23) | PN532 SCL | 22–24 AWG | |
| XIAO 3V3 | PN532 VCC | 22–24 AWG | 3.3 V, so the module's bus pull-ups cannot pull SDA/SCL to 5 V. |
| GND | PN532 GND | 22–24 AWG | |
| XIAO D1 (GPIO1) | Button leg A | 22–24 AWG | Button leg B to GND. Internal `PULL_UP`; reads 0 when pressed. |

## Pin map (XIAO ESP32-C6)

| XIAO pad | GPIO | Use |
|---|---|---|
| D0 | 0 | LED data → 74AHCT125 1A |
| D1 | 1 | Push button (to GND) |
| D4 | 22 | I2C SDA (PN532) |
| D5 | 23 | I2C SCL (PN532) |
| — | 3, 14 | RF switch, onboard antenna. Firmware only: GPIO3 = 0, GPIO14 = 0. No wiring. |
| D2, D3, D6–D10 | 2, 21, 16, 17, 19, 20, 18 | Free |

**Do not** put LED data on D5/GPIO23. The old driver board's Grove output used it, but here it
is SCL.

## Why each part is there

- **SN74AHCT125N:** WS2812B wants a data high of about 0.7 × VDD (3.5 V at 5 V); the XIAO
  outputs 3.3 V. AHCT inputs are TTL-level (a 3.3 V high reads as high) and the output swings
  to 5 V. VCC must be 4.5–5.5 V.
- **330 Ω on DIN:** It damps ringing on the data edge and protects the first pixel's input.
- **1000 µF at the matrix:** It absorbs the inrush when many pixels switch on at once.
- **Schottky diode to the XIAO 5V pin:** That pad is wired to USB VBUS. Without the diode, a
  laptop plugged in for `mpremote` and the converter drive the same net. The diode drops about
  0.3 V, and the XIAO's onboard 3.3 V regulator still has room.
- **Fuse:** A 12 V battery can deliver far more current than any wire here can carry.

## Power budget

- **The panel can draw more than 4 A.** A WS2812B pixel draws about 60 mA at full white, so a
  full-white panel draws about 15 A. 4 A covers about 66 px of full white at 100%, or about
  133 px at the firmware's `MAX_INTENSITY = 0.50`.
- **The firmware's dimming matters even more here.** The current idle/alert level is 0.15. The
  old driver board's tests (README, *Findings so far*) were on different hardware, so redo the
  row-ramp test on this supply before raising any intensity.
- **Draw on the 12 V side:** 5 V × 4 A ≈ 20 W, which is about 2 A at 12 V and about 2.3 A
  at 10 V near end of charge. A 3 A slow-blow fuse leaves margin; use 4 A if it nuisance-trips.
- **Long-run options:** Inject 5 V at the far end of the matrix as well, if it will run bright
  for long periods.

## Firmware gaps (not changed)

1. **NFC reader.** The current display firmware drives a **WS1850S at 0x28**
   (`lib/ws1850s.py` + `lib/nfc_ws1850s.py`) and has no PN532 driver. The wands use a
   **PN532 at 0x24** (`Wand Module/lib/pn532.py`). Either module wires identically (3.3 V,
   SDA 22, SCL 23). Pick one:
   - **Fit a WS1850S module:** no firmware change.
   - **Fit a PN532:** `hubtype.py` `nfc_addr` → `0x24`, plus a PN532 path in `main.py`. A copy of
     `pn532.py` in this tree would be another hand-kept duplicate.
2. **Button.** `icon_display` has `has_button: False` and no `button_pin`. It needs
   `button_pin: 1` and code that reads it.

## Bring-up order

1. **Set** the buck-boost to 5.0 V with no load attached.
2. **Wire** the 5 V/GND bus, the 74AHCT125 and the matrix. Leave the XIAO on USB only.
3. **Check** that pin 3 of the 74AHCT125 swings to about 5 V while the panel shows content.
4. **Fit** the diode and the 5V-pin feed, then run from the battery with USB unplugged.
5. **Add** the NFC module, then run an I2C scan for 0x24 (PN532) or 0x28 (WS1850S).
6. **Follow** `Bag3/Code/HARDWARE_PROTOCOL.md` for every USB/mpremote step.

## Sources

- [XIAO ESP32-C6 getting started (Seeed wiki)](https://wiki.seeedstudio.com/xiao_esp32c6_getting_started) — pin map, 5V = VBUS
- [XIAO ESP32-C6 schematic](https://cdn.robotshop.com/media/S/See/RB-See-1171/pdf/seeedstudio-xiao-esp32c6-3pcs-schematics.pdf)
- [SN74AHCT125 datasheet (TI)](https://ti.com/document-viewer/SN74AHCT125/datasheet/GUID-5373C7A1-1005-40E6-83D0-1CD0FF9290EB) — pinout, active-low OE
- [74AHCT125 (Diodes Inc.)](https://www.diodes.com/part/view/74AHCT125) — 4.5–5.5 V supply
- [PN532 Manual V3 (Elechouse)](https://www.scribd.com/document/405874303/PN532-Manual-V3) — I2C switch setting
- [PN532 datasheet (NXP)](https://nxp.com/docs/en/nxp/data-sheets/PN532_C1.pdf)
