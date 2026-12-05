# Icon display v2

Second hardware build of the Broadcast icon display, developed in parallel with v1
(`Stations/IconDisplay/`). It replaces v1's Seeed LED driver board with a 12 V → 5 V
buck-boost and an SN74AHCT125N level shifter, and adds a push button. The goal is to stay
compatible with v1 in behaviour: same 16×16 WS2812B panel, data on GPIO0, onboard antenna.
The button and NFC pins differ from v1 (below).

Pins (`lib/pins_v2.py`): LED data D0 (GPIO0), button D4 (GPIO22), NFC I2C on D5 (GPIO23) and
D6 (GPIO16). Which of D5/D6 is SDA is not confirmed yet. These differ from v1.

Wiring: `wiring_prototype2.md` (first draft, pins out of date) and the Design canvas "Icon Display Prototype 2 Wiring"
(https://claude.ai/artifact/DcBxK9YfAsrgWuvFPAY8uM, private to its owner).

## Status

Bench tests only. None of the v1 behaviour (radio, game loading, icon store, NFC) is
ported yet.

## Bench tests

Run each from the computer with `mpremote run`. It executes from RAM and copies nothing,
so whatever is on the board's flash stays as it was. Follow `Bag3/Code/HARDWARE_PROTOCOL.md`
for port handling.

```bash
python3 -m mpremote connect <PORT> run test_one_led.py
python3 -m mpremote connect <PORT> run test_corners.py
python3 -m mpremote connect <PORT> run test_button.py
python3 -m mpremote connect <PORT> mount . run test_nfc.py
```

`test_nfc.py` imports from `lib/`, so it needs `mount .` (run from this folder).

All four run at level 24/255 (about 9%) and leave the panel off when they finish or are
interrupted. None uses the radio, so the v1 rule that the radio must allocate first
does not apply to them; it will apply once v1 code is ported.

| Test | Lights | Proves |
|---|---|---|
| `test_one_led.py` | Index 0, then index 255, each red/green/blue/white | The D0 → 74AHCT125 → 330 Ω → DIN path, and data reaching the end of the panel |
| `test_corners.py` | One pixel per corner using v1's mapping | Whether v1's `MIRROR_X` / `FLIP_Y` settings fit this panel's mounting |
| `test_button.py` | Pixel 0 blue while the button is held | Button on D4 reads 1 at rest, 0 pressed |
| `test_nfc.py` | Pixel 0 green while a card is held | Which reader is fitted, which of D5/D6 is SDA, card UIDs |

### If nothing lights

1. **Measure** 5.0 V between the matrix +5V and GND leads.
2. **Measure** 5 V on 74AHCT125 pin 14, relative to pin 7.
3. **Check** that pin 1 (1OE) is tied to GND; if it floats, the output can be off.
4. **Check** that the wire goes to the panel's DIN end, not DOUT (follow the arrows on the strip).
5. **Check** that the XIAO ground and the panel ground are joined.

### If colours are wrong

A colour mismatch (red showing as green) means the panel's byte order is not GRB. The
`neopixel` module assumes GRB, which is what v1's panel uses.

## NFC: either reader

`lib/nfc_detect.py` scans the bus and starts a PN532 at 0x24 (as on the wands) or a WS1850S at
0x28 (as on v1, the Box and the Dial). Both answer the four calls `nfc_reader.py` makes.
`lib/pn532.py` is a copy of `Wand Module/lib/pn532.py`; `lib/ws1850s.py` and `lib/nfc_ws1850s.py`
are copies of v1's. They are hand-kept duplicates: fixing one copy fixes only that copy.

## Communication model

v1 on `joint-hw-run` already speaks the joint plan's messages
(`docs_and_design/2026-12-joint/message-format.md`: `/device.json`, `cls`, `claim@`, `set_config`,
Find Me). v2 must adopt them when v1's behaviour is ported; the bench tests use no radio.
