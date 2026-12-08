# Splat companion firmware update, 2026-12-03/04

8 Splat companions (XIAO ESP32-C6, MicroPython v1.28.0) updated to demo-12-2 at `55ffff64`
(`Bag3/Code/SplatCompanions/`): `main.py`, `jumpin.py`, `stubs.py`, `mini_splat.py` to `/`,
`lib/*.py` to `/lib/`, in one `mpremote ... resume` call after a reset. `hubtype.txt`,
`/device.json` and `/games/` not touched. Hashes checked on device for `/main.py`
(`93bc699d…`), `/mini_splat.py` (`3ee864dd…`) and `/lib/splat_api.py` (`a326f068…`). Boot logs
(~22 s after reset, `tools/serial_monitor.py`) in `logs/companion-update-<last 6 MAC digits>.log`.

Ports are those of the final run; boards moved between ports during the session. "Splat
connected" is from the 22 s log only: Splats are not assigned and go to the first companion
that finds them.

| Companion address | Port | Hashes OK | Boot OK | Splat connected | Errors | ID code (computed) |
|---|---|---|---|---|---|---|
| B4:3A:45:80:AA:10 | usbmodem101 | yes | yes | no | none | BLUE, RED, GREEN |
| B4:3A:45:80:33:A4 | usbmodem1101 | yes | yes | no | none | YELLOW, PURPLE, CYAN |
| B4:3A:45:80:CC:1C | usbmodem3101 | yes | yes | no | none | PINK, RED, BLUE |
| B4:3A:45:80:C0:20 | usbmodem101 | yes | yes | yes (AB:42:00:00:7C:34) | none | RED, YELLOW, RED |
| 98:A3:16:8F:E6:28 | usbmodem1101 | yes | yes | no | none | GREEN, YELLOW, WHITE |
| B4:3A:45:86:1C:8C | usbmodem3101 | yes | yes | no | none | CYAN, BLUE, PURPLE |
| E4:B3:23:AD:96:5C | usbmodem101 | yes | yes | no | none | PINK, GREEN, WHITE |
| 98:A3:16:8F:E6:D4 | usbmodem1101 | yes | yes | no | none | PURPLE, WHITE, PINK |

Errors = no Traceback, MemoryError or "error" line in the log. Boot OK = identity line and
heartbeats logged.

Notes:
- The first 6 boards were first updated to `9d7ce95a` (3 had Splats connected in those logs);
  `55ffff64` (ID-code colours) was then pushed and all were redone. Logs are from the final run.
- Low battery in the log: 80:CC:1C 1.8 %, 8F:E6:28 0.7 %, AD:96:5C 7.2 %.
- 80:CC:1C lists `splatmap` among its games; the others list `jumpin`, `splat_piano`.
- User reported the ID lights look dim/washed out after `55ffff64`; the commit sets them dimmer
  by design (peak pixel ~7 of 255). Not changed here.
- `mpremote fs cp` skips files already identical on the device ("Up to date").
