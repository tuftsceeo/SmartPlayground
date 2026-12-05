---
title: Wand NFC init sometimes fails at boot with "Bad ACK"; the wand resets itself and recovers
date: 2026-12-04
status: open (low; recovers by design)
devices: [Wand (Bag3 Mock Wand, ESP32-C6)]
components: [Wand Module/main.py _boot stage 3, Wand Module/lib/pn532.py]
code:
  - Bag3/Code/Wand Module/main.py
  - Bag3/Code/Wand Module/lib/pn532.py
open:
  - cause unknown (PN532 not ready yet after a quick reset, or I2C noise)
  - not seen on a cold power-on; frequency in classroom use unknown
keywords: [NFC, PN532, Bad ACK, _read_ack, boot, reset, rst:0xc, SW_CPU, stage 3]
related:
  - Bag3/Code/tools/devtests/hw_bench/REPORT.md (H4)
  - Bag3/Code/tools/devtests/hw_bench/logs/h4_wand_101.txt, h4_wand_1101.txt
---

# Wand NFC "Bad ACK" at boot, 2026-12-04

## What the log shows
The local hardware agent's boot-loop test (H4) reset each of two wands 50 times in quick succession
(B4:3A:45:8A:97:58 and B4:3A:45:8A:8F:D8, both `de3404fe`). On each wand, one boot shows:

```
  [FAIL] NFC:
  File "wand_main.py", line 983, in _boot
  File "/lib/pn532.py", line 91, in _read_ack
RuntimeError: Bad ACK
rst:0xc (SW_CPU)
```

followed by a normal boot. Nobody watched the wands; nothing is known about LEDs or sound.

## Why it recovers
`main.py` `_boot` stage 3 treats an NFC init failure as fatal: it calls `machine.reset()` unless
`DEBUG_BOOT` is set. The next boot found the PN532 and completed.

## Not done
No fix attempted. A retry of `nfc.begin()` before resetting would avoid the extra reboot; confirm
with the user before working this (AGENTS.md).
