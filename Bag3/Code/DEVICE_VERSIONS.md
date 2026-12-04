# Bag3 device version log

Which commit each physical Bag3 device was last flashed with. One section per device type; one row
per device, keyed by MAC address.

## How to keep it

- After flashing a device, update its row, or add one. Don't add a second row for the same MAC.
- `Commit` is the commit the files were copied from. Note any local change on top of it in `Config`.
- `Boot log` and `Rainbow` record what the serial output showed, not what anyone saw on the device.
- A new device type gets its own `##` section.

## Wands

Source: `Wand Module/` on `origin/demo-12-2`, copied from `flash_bundle/flash_manifest.json`.

`lib/hubtype.py` `"wand"` block, by config:

| Config | `has_power_led` | `diffuser` | Hardware | Local change on the commit |
|---|---|---|---|---|
| old | `False` | `white` | no power LED (includes the "middle" model) | yes |
| new | `True` | `white` | has power LED | yes |
| repo | `True` | `black` | newest clear PETG wands (black diffuser, power LED); as committed | no |

Picking the config from how a wand is described:

- "petg", "clear", "transparent" or "black": **repo** config (black diffuser).
- White, no power LED ("old" or "middle"): **old** config.
- White, with power LED: **new** config.

| MAC | Commit | Config | Flashed | Boot log | Rainbow | Notes |
|---|---|---|---|---|---|---|
| `B4:3A:45:80:A1:C4` | `de3404fe` | old | 2026-12-03 | all OK | shown | Backed up before flashing: `wand_backups/2026-12-03_old_wand_B43A4580A1C4/` |
| `B4:3A:45:8A:96:94` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old |
| `B4:3A:45:80:A7:CC` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old |
| `B4:3A:45:8A:95:AC` | `de3404fe` | old | 2026-12-03 | all OK | not confirmed after config change | Flashed first with repo config, then switched to old |
| `B4:3A:45:8A:B2:24` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:8A:BB:84` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:80:AF:20` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:80:AB:20` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:8A:97:58` | `de3404fe` | old | 2026-12-03 | all OK | shown |  |
| `A0:85:E3:DF:C3:4C` | `de3404fe` | old | 2026-12-03 | all OK | shown | Old/new type not confirmed by the team |
| `B4:3A:45:8A:36:F4` | `de3404fe` | old | 2026-12-03 | not captured after config change | not confirmed | "Middle" model (new shape, no power LED). Earlier boot: NFC `ENODEV`. **Check NFC** |
| `A0:85:E3:DF:ED:84` | `de3404fe` | old | 2026-12-03 | light sensor `ENODEV` (brightness x1.00); NFC ready | shown | **Check light sensor** |
| `B4:3A:45:8A:9F:84` | `de3404fe` | old | 2026-12-03 | light sensor and NFC both `ENODEV` | not started (NFC init failed) | **Check I2C wiring/power** |
| `A0:F2:62:86:DF:E4` | `de3404fe` | new | 2026-12-03 | all OK | shown | Later described as an old wand on that port; **confirm whether it has a power LED** |
| `A0:F2:62:86:2E:A8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:81:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:D6:14` | `de3404fe` | new | 2026-12-03 | not confirmed (log has ROM lines only) | shown |  |
| `B4:3A:45:8A:8F:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `B4:3A:45:80:A6:D8` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:D1:14` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:85:70:A0` | `de3404fe` | new | 2026-12-03 | all OK | shown |  |
| `A0:F2:62:86:E5:80` | `de3404fe` | repo | 2026-12-03 | all OK | shown | Has the repo config (black diffuser): correct if it is a clear PETG wand, otherwise needs the new config. **Confirm** |

## E-ink remotes

M5Paper, `hubtype.txt` = `paper_remote`. Source: `TeacherTools/M5Paper Remote/` on
`origin/demo-12-2`, copied to `/flash` (`.py` files, `hubtype.txt`, `assets/*.png`). No local changes.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `5C:01:3B:0D:B9:9C` | `de3404fe` | 2026-12-03 | 6: `main.py` `config.py` `ui.py` `remote_games.py` `espnow_manager.py` `game_tags.py` | ESP-NOW active, no traceback in 30 s | |
| `5C:01:3B:0D:BE:94` | `de3404fe` | 2026-12-03 | 2: `config.py` `game_tags.py` | ESP-NOW active, no traceback in 30 s | |

## Broadcast Boxes

StickS3. Source: `TeacherTools/BroadcastBox/BBoxFirmware/` on `origin/demo-12-2`, the `BOX_FILES`
list in its `manifest.js`, copied to `/flash`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `14:C1:9F:D5:51:C0` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bbox_server.py` | Identity, heartbeats after reset | All 12 custom games removed 2026-12-03 |
| `14:C1:9F:D4:CD:64` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bbox_server.py` | Heartbeats for 25 s | All custom games removed 2026-12-03 (10 files) |

## Broadcast Dials

M5 Dial. Source: `TeacherTools/BroadcastDial/BDialFirmware/` on `origin/demo-12-2`, the
`DIAL_FILES` list in its `manifest.js`, copied to `/flash`.

| MAC | Commit | Flashed | Files changed | Boot log | Notes |
|---|---|---|---|---|---|
| `3C:DC:75:EE:50:94` | `de3404fe` | 2026-12-03 | 2: `fleet.py` `bdial_server.py` | Identity (PN532), 0 games, heartbeats for 25 s | All custom games removed first (storage was full, copy had failed). `/flash/tools/` still on device |
