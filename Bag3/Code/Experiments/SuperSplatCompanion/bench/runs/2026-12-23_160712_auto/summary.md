# Unattended Splat bench run

Bag3 experiment: super splat companion bench.

**0 of 2 parts good**, 1 minutes, written 2026-12-23 16:08.

| Part | Result | Tries |
|---|---|---|
| check_colours | FAILED | 2 |
| check_notes | FAILED | 2 |

- **Boards:** `{"stick": {"machine": "M5STACK StickS3 with ESP32-S3-PICO-1", "period": 1073741824, "grove_on": true, "micropython": "1.27.0", "build": "v1.27.0-dirty on 2026-11-17", "tool": "stick_sense", "mic_api": ["begin", "end", "record", "isRecording"], "grove_api": true}, "sensor": {"scl": 10, "sda": 9, "tried": [{"addr": ["0x29"], "scl": 10, "count": 1, "sda": 9}], "led_switch": "chip", "id": "0x44", "found": true}, "c6": {"period": 1073741824, "tool": "c6_tester", "machine": "Seeed XIAO ESP32C6 with ESP32C6", "micropython": "1.28.0"}}`

---

## Part: check_colours (FAILED)

BenchError: The colour sensor does not see the Splat.

---

## Part: check_notes (FAILED)

BenchError: Calibration failed: note_c is not loud enough over the room (61.0 against 71.1).
