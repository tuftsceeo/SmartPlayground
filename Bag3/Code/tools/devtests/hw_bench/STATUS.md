# Local hardware agent status

Updated: 2026-12-04 04:02

Devices (ports from the user): wands on /dev/cu.usbmodem101 and /dev/cu.usbmodem1101 (one old, one new),
Broadcast Dial on /dev/cu.usbmodem3101. MACs: 101 = B4:3A:45:8A:97:58, 1101 = B4:3A:45:8A:8F:D8, 3101 = Dial 3C:DC:75:EE:50:94. The user did not name a spare wand: H5 runs
only if a wand's MAC is B4:3A:45:8A:9F:84 (the spare in the shared plan), otherwise it is skipped.

In progress: none. **Done.** See REPORT.md.

| Task | State |
|---|---|
| H1 baseline | done (NOTES.md) |
| H2 radio memory | done (NOTES.md) |
| H3 ESP-NOW loss/delay | done: 0.61% / 0.71% lost over 75 min (NOTES.md) |
| H4 boot loop | done: Dial 20/20, wands 50/50 and 49/50 (one NFC Bad ACK self-reboot each; see REPORT.md) |
| H5 Find Me on spare | skipped: no spare wand connected (MACs B4:3A:45:8A:97:58, B4:3A:45:8A:8F:D8) |
| End check | done: all devices hash-identical to H1, running firmware |
