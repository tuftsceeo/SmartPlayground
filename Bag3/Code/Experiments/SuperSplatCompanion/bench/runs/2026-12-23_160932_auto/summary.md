# Unattended Splat bench run

Bag3 experiment: super splat companion bench.

**7 of 7 parts good**, 27 minutes, written 2026-12-23 16:37.

| Part | Result | Tries |
|---|---|---|
| check_colours | ok | 1 |
| check_notes | ok | 1 |
| look | ok | 1 |
| colours | ok | 1 |
| notes | ok | 1 |
| presses | ok | 1 |
| colours_15ms | ok | 1 |

- **Boards:** `{"stick": {"machine": "M5STACK StickS3 with ESP32-S3-PICO-1", "period": 1073741824, "grove_on": true, "micropython": "1.27.0", "build": "v1.27.0-dirty on 2026-11-17", "tool": "stick_sense", "mic_api": ["begin", "end", "record", "isRecording"], "grove_api": true}, "sensor": {"scl": 10, "sda": 9, "tried": [{"addr": ["0x29"], "scl": 10, "count": 1, "sda": 9}], "led_switch": "chip", "id": "0x44", "found": true}, "c6": {"period": 1073741824, "tool": "c6_tester", "machine": "Seeed XIAO ESP32C6 with ESP32C6", "micropython": "1.28.0"}}`

---

## Part: check_colours (ok)

Calibration passed with sensor gain 2.

---

## Part: check_notes (ok)

Calibration passed with note volume 255.

---

## Part: look (ok)

## Services and characteristics

```
service 1-6 UUID(0xfff0)
 characteristic 3 UUID(0xfff4) notify
 characteristic 6 UUID(0xfff3) write-no-response,write
 attribute 2 UUID(0x2803)
 attribute 3 UUID(0xfff4)
 attribute 4 UUID(0x2902)
 attribute 5 UUID(0x2803)
 attribute 6 UUID(0xfff3)
service 7-9 UUID(0xffe0)
 characteristic 9 UUID(0xffe3) read,write
 value 9 cefb5706442c93b60dd02682ada8c1d32fa0bcf4 b'\xce\xfbW\x06D,\x93\xb6\r\xd0&\x82\xad\xa8\xc1\xd3/\xa0\xbc\xf4'
 attribute 8 UUID(0x2803)
 attribute 9 UUID(0xffe3)
```

## Replies to commands we already use

| Command | Bytes | Write | Replies |
|---|---|---|---|
| readSwitches | `0500` | sent | 050000 (handle 3, -655 ms); 050000 (handle 3, 143 ms) |
| readSwitches | `0500` | sent | 050000 (handle 3, 133 ms) |
| readSwitches | `0500` | sent | 050000 (handle 3, 123 ms) |
| keepAlive | `0100` | sent | none |
| keepAlive | `0100` | sent | none |
| setVolume 255 | `0110ff` | sent | none |
| setLEDs green | `0150ff3f00ff00` | sent | none |
| allLEDsOff | `0300` | sent | none |
| noteOn C | `00400104ff10` | sent | none |
| noteOff C | `01400104ff10` | sent | none |

---

## Part: colours (ok)

# Splat colour pairs

Bag3 experiment: super splat companion bench.

**Controls:** 100 % at the start and the end. The run counts.

- **Writes without response:** shortest gap with no misses: **20 ms**.
- **Smoke run:** only 71 pairs per setting. Too few to choose a spacing from.

| Response | Gap (ms) | Real gap, min / median / max | Pairs scored | Second skipped | Neither | Miss rate | True rate is under (95 %) | Unclear | Refused by our stack | Left out |
|---|---|---|---|---|---|---|---|---|---|---|
| no | 20 | 20.1 / 20.1 / 20.8 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 30 | 30.1 / 30.1 / 30.7 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 40 | 40.1 / 40.1 / 40.1 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 50 | 50.1 / 50.1 / 50.6 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 75 | 75.1 / 75.1 / 75.1 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 100 | 100.1 / 100.1 / 100.1 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |
| no | 150 | 150.1 / 150.1 / 150.1 | 71 of 71 | 0 | 0 | 0.0 % | 4.1 % | 0 | 0 | 0 |

- **Left out:** the Splat was not dark or quiet before the pair, or our second write was more than 3 ms off its gap.
- Settings: sensor gain 2, seed 542036.
- Radio interval: MicroPython's default, 30-50 ms.
- Link events during this part: none.
- Sensor stream since the Stick started: 0 audio gaps, 0 damaged lines.

---

## Part: notes (ok)

# Splat note pairs

Bag3 experiment: super splat companion bench.

**Controls:** 100 % at the start and the end. The run counts.

- **Writes without response:** shortest gap with no misses: **50 ms**.
  - Caution: a longer gap did miss. Every gap from 150 ms up was clean.
- **Smoke run:** only 62 pairs per setting. Too few to choose a spacing from.

| Response | Gap (ms) | Real gap, min / median / max | Pairs scored | Second skipped | Neither | Miss rate | True rate is under (95 %) | Unclear | Refused by our stack | Left out |
|---|---|---|---|---|---|---|---|---|---|---|
| no | 20 | 20.1 / 20.1 / 20.6 | 61 of 62 | 0 | 0 | 0.0 % | 4.8 % | 1 | 0 | 0 |
| no | 30 | 30.1 / 30.1 / 30.1 | 59 of 62 | 0 | 0 | 0.0 % | 5.0 % | 3 | 0 | 0 |
| no | 40 | 40.1 / 40.1 / 40.5 | 61 of 62 | 0 | 0 | 0.0 % | 4.8 % | 1 | 0 | 0 |
| no | 50 | 50.1 / 50.1 / 50.1 | 62 of 62 | 0 | 0 | 0.0 % | 4.7 % | 0 | 0 | 0 |
| no | 75 | 75.1 / 75.1 / 75.1 | 61 of 62 | 0 | 0 | 0.0 % | 4.8 % | 1 | 0 | 0 |
| no | 100 | 100.1 / 100.1 / 100.1 | 61 of 62 | 0 | 0 | 0.0 % | 4.8 % | 1 | 0 | 0 |
| no | 150 | 150.1 / 150.1 / 150.1 | 62 of 62 | 0 | 0 | 0.0 % | 4.7 % | 0 | 0 | 0 |

- **Left out:** the Splat was not dark or quiet before the pair, or our second write was more than 3 ms off its gap.
- Settings: note volume 255, seed 542036.
- Radio interval: MicroPython's default, 30-50 ms.
- Link events during this part: none.
- Sensor stream since the Stick started: 0 audio gaps, 0 damaged lines.

---

## Part: presses (ok)

Made-up button changes fed to the shipped driver, unmodified, with the radio live. The real button was ignored.

| Game reaction | Tap (ms) | Average rest (ms) | Taps sent | Presses the game saw | Lost | Longest loop (ms) | Writes refused |
|---|---|---|---|---|---|---|---|
| none | 60 | 300 | 40 | 40 | 0 % | 9 | 0 |
| colour | 60 | 300 | 40 | 40 | 0 % | 99 | 0 |
| piano | 60 | 300 | 40 | 26 | 35 % | 325 | 0 |
| none | 120 | 1000 | 40 | 40 | 0 % | 9 | 0 |
| colour | 120 | 1000 | 40 | 40 | 0 % | 104 | 0 |
| piano | 120 | 1000 | 40 | 40 | 0 % | 325 | 0 |

---

## Part: colours_15ms (ok)

# Splat colour pairs

Bag3 experiment: super splat companion bench.

**Controls:** 100 % at the start and the end. The run counts.

- **Writes without response:** shortest gap with no misses: **20 ms**.
- **Smoke run:** only 43 pairs per setting. Too few to choose a spacing from.

| Response | Gap (ms) | Real gap, min / median / max | Pairs scored | Second skipped | Neither | Miss rate | True rate is under (95 %) | Unclear | Refused by our stack | Left out |
|---|---|---|---|---|---|---|---|---|---|---|
| no | 20 | 20.1 / 20.1 / 20.2 | 43 of 43 | 0 | 0 | 0.0 % | 6.7 % | 0 | 0 | 0 |
| no | 30 | 30.1 / 30.1 / 30.1 | 43 of 43 | 0 | 0 | 0.0 % | 6.7 % | 0 | 0 | 0 |
| no | 40 | 40.1 / 40.1 / 40.1 | 43 of 43 | 0 | 0 | 0.0 % | 6.7 % | 0 | 0 | 0 |

- **Left out:** the Splat was not dark or quiet before the pair, or our second write was more than 3 ms off its gap.
- Settings: sensor gain 2, seed 542036.
- Radio interval: 15 ms asked.
- Link events during this part: none.
- Sensor stream since the Stick started: 0 audio gaps, 0 damaged lines.
