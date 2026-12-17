# Message format — joint plan (claim, status, Find Me, Splat join)

The only source for message fields and types in the joint plan
([../2026-12-01-joint-plan.md](../2026-12-01-joint-plan.md)). Changes go through the oversight
session. Every item here is **additive**: old firmware ignores unknown keys and types, and it keeps
working.

ESP-NOW messages are JSON dicts sent through `espnow_manager`. The 240-byte frame limit applies.

## Identifiers
| Name | Value | Where it comes from |
|---|---|---|
| `HOST_ID` | 4 lowercase hex digits | Existing: `code_link.HOST_ID = hexlify(machine.unique_id()[-2:])` on Dial, Box, Emulated Tag Dial and CrowPanel. Already in the controller's serial `identity` as `host_id`. |
| Device label | Kind letter + last 6 hex digits of the device address, e.g. `W-85F06C` | W wand, D icon display, S Splat companion, X unknown `kind` |
| ID colours | In this order, index 0–11: `RED ORANGE YELLOW LIME GREEN TEAL CYAN BLUE PURPLE MAGENTA PINK WHITE` (`leds.py` names; same list as the app's `ID_COLORS`) | Fixed 2026-12-02 |
| ID colour (default) | `ID colours[(b[-3] + b[-2] + (b[-1] >> 2)) % 12]` on the address bytes | The last byte alone is always a multiple of 4 and would give 3 colours |
| ID shapes | **Any** `SHAPE_*` name the device's own LED library defines (wand: `leds.py`; Icon Display: `shapes.py`), without `SHAPE_` (user decision 2026-12-02). The app offers every shape in `js/ledicons/shapes5.js`, which `sync_shapes5.py` generates from the wand's `leds.py`. A device that lacks the shape skips `sh` only and still applies the other fields. | Changed 2026-12-02 |
| Splat companion `kind` | `"splat_companion"` (app letter S) | Bag3/AGENTS.md identity name |
| Splat companion ID code | Three colours from the companion's address, in order, from 8 code colours `RED, YELLOW, GREEN, CYAN, BLUE, PURPLE, WHITE, PINK`: `v = (b[-3] << 16 | b[-2] << 8 | b[-1]) >> 2` (ESP32 MACs end in a multiple of 4, so the low 2 bits are always 0); `c1 = v % 8`, `c2 = (v // 8) % 8`, `c3 = (v // 64) % 8`; if `c2` equals `c1`, step `c2` to the next index; if `c3` equals `c2`, step `c3` to the next index. (Changed 2026-12-02 from per-byte over the 12 ID colours: a batch shares `b[-3]`, so light 1 was the same on every companion, and 12 colours merged at the companion's brightness. Changed 2026-12-03: `>> 2`, since light 1 could only be red, green or blue; WHITE and PINK added — known_issues/2026-12-03-companion-id-code-collisions.md.) Shown on the companion's 3 lights (light 1 = `c1`) and on its paired Splat in 3 segments. The app computes the same code from the address. | User decision 2026-12-03 |
| Splat companion pull hub | `"splat_companion"`, served by `ROLE_FILES["splat_companion"] = ("_splat", False)` in Dial and Box `code_sender.py` (not yet in the Emulated Tag Dial and CrowPanel copies) | Added 2026-12-02 (S2 Q1/Q2) |
| Firmware version `v` | Dotted `MAJOR.MINOR.PATCH` string. Firmware with this plan reports `0.2.0` or later (wand: bump `WAND_VERSION` to `0.2.0`; icon display and companion use their own constant on the same scheme). The app treats a missing `v` or one below `MIN_DEVICE_VERSION = "0.2.0"` as "Needs update". | Added 2026-12-02 |

## On-device settings: `/device.json`
```json
{"cls": "7a3f", "nk": "BLUE1", "sh": "STAR", "co": "BLUE"}
```
| Key | Meaning | Set by |
|---|---|---|
| `cls` | Claiming controller's `HOST_ID`; missing = unassigned | Claim tag only (and `splat_join` for a companion) |
| `nk` | Nickname: A–Z and 0–9, up to 8 characters | `set_config` |
| `sh` | ID shape: any `SHAPE_*` name the device's LED library has, without `SHAPE_` | `set_config` |
| `co` | ID colour: a `leds.py` colour name | `set_config` |

A missing or corrupt file reads as `{}` (unassigned, default ID). Writes use temp file + rename.
A new claim replaces `cls` only.

## NFC tag text
| Text | Meaning | Who reads it |
|---|---|---|
| `claim@<HOST_ID>` | Assign this device to that controller | Wand and Icon Display, idle loop |
| `splat-<12 hex>` | Splat sticker (unchanged format) | Wand: idle and in game, sends `splat_join` |

## Reserved key `cls` (classroom label)
- Any dict message may carry `"cls": HOST_ID`.
- **Receive rule (new firmware, in `espnow_manager.poll()`):** drop the message when it has
  `cls`, the device has a stored `cls`, and the two differ. Otherwise deliver as today.
- Unassigned devices and old firmware accept everything.
- Games must not use `cls` as their own key; add it to the reserved list in
  `ChatBroadcast/knowledge/platform.md`.

## Messages
### Controller → device
| Type | Fields | Send | Device behaviour (new firmware) |
|---|---|---|---|
| `status_poll` | unchanged; no `cls` | broadcast ×3 | Reply once per scan window (fixes below). Never interrupts a game. |
| `find_device` | `mac`, `cls` | broadcast ×3 (existing) | If for me and passes the `cls` rule: show ID for 5 s, beep, then **relaunch the interrupted game from its start**. Repeat copies while showing are ignored. |
| `code_push` | existing + `cls` (none for an `unlabelled` device) | unicast (existing) | Existing pull, subject to the `cls` rule |
| `set_config` | `mac`, `cls`, any of `nk` `sh` `co` (empty string clears) | unicast, acked | Apply only if the stored `cls` equals the message `cls`. Then reply with one `status_report`. |
| `start_game` | `name`, `cls` | unicast to each chosen device | Existing start path, subject to the `cls` rule |

### Device → controller
| Type | Fields | Notes |
|---|---|---|
| `status_report` | existing `battery`, `rssi`, `kind`, `role`, `g` + new `cls`, `nk`, `sh`, `co`, `r` (running slug or absent), `v` (firmware version string) | Omit empty fields to save bytes. Keep under 240 bytes with the longest `g`. |

Size rule (added 2026-12-02, from S1's measurement: all fields at maximum reached 289 bytes):
- `status_report` is encoded with compact separators (`separators=(",", ":")`).
- `role` is omitted when it is `"player"`.
- If the frame is still over 240 bytes, drop optional fields in this order: `r`, `sh`, `co`, `nk`, then `role`.
  `cls`, `v`, `kind`, `battery` and `g` are always sent.
- The app treats a missing `role`, `r`, `sh`, `co` or `nk` as unset.
- Devices validate `set_config` values: `nk` A–Z0–9 up to 8 characters; `sh` and `co` must be known names.

Reply-timing fixes in `_schedule_status_reply`:
1. A pending reply is kept, not restarted, when another poll arrives.
2. Slot = `((b[-1] >> 2) ^ b[-2]) % N_SLOTS`, plus 0–150 ms random jitter.

### Wand → companion
| Type | Fields | Send | Companion behaviour |
|---|---|---|---|
| `splat_join` | `s` (Splat address, `AA:BB:..`), `name` (running slug or `null`), `cls` (the wand's, or absent) | broadcast ×3 | Only the companion holding Splat `s` acts. It sets its `cls` to the message's `cls` (if present). If `name` is set: start it if installed, otherwise show an error flash. Repeats are ignored for 2 s. |

`splat_join` is exempt from the `cls` receive rule: it is how a companion gets its classroom.

## Game files
| Constant | Effect on new firmware | Old firmware |
|---|---|---|
| `CLASS_ONLY = True` | While the game runs, `broadcast()` adds the device's `cls` to the game's dict messages | Ignored: room-wide |
| `SPLAT_HOST`, `SPLATS_MIN`, `PLAYERS_MIN`, `SPLATS_LOCAL` | Refused with the load-failure display (lobby and Splat host removed) | Unchanged |

## App ↔ controller serial commands (new or changed)
| Command | Fields | Controller action |
|---|---|---|
| `fleet.scan` | unchanged | Forwards the new `status_report` keys |
| `fleet.find` | `mac` | Adds `cls: HOST_ID` |
| `fleet.distribute` | optional `unlabelled`: MACs in `macs` claimed by another controller (added 2026-12-17) | Adds `cls: HOST_ID` to each `code_push` except those, which go without `cls` so the device keeps them. ChatBroadcast fills it only after the teacher confirms a warning. The CrowPanel never adds `cls` and ignores the field. |
| `fleet.set` | `mac`, any of `nk` `sh` `co` | Sends `set_config` with `cls: HOST_ID` |
| `fleet.start` | `slug`, `macs` | Sends `start_game` with `cls: HOST_ID` to each |
| `fleet.stop` | `macs` | Sends `stop` with `cls: HOST_ID` to each; old firmware ignores `cls` and stops |

The app compares each device's `cls` with the controller's `host_id` (from `identity`) to place it
under **Mine**, **Not assigned** or **Other controller**.
