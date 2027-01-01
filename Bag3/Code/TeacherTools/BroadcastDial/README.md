# Broadcast Dial firmware (M5 Dial 2 / StampS3A, UIFlow2 MicroPython)

Sibling of `Bag3/Code/TeacherTools/BroadcastBox/BBoxFirmware/`. Same product — write NFC
cards for a game, then serve that game's code to wands over ESP-NOW,
talking to ChatBroadcast over USB serial — on better hardware: a 240×240
round touch LCD, rotary encoder, button, and a built-in NFC reader.

The Dial keeps the Box's mode machine, wire contract, card-safety rules and
serial protocol byte-for-byte. Only the board, the input model and the
screen layer differ. ChatBroadcast accepts both devices from one app.

**Phase 0 (hardware gate) is mostly closed.** `dial_board.py`'s I2C pins
are filled in and the reader is confirmed live (`probe_dial.py` H2/H3:
WS1850S-class chip at `0x28`, `VersionReg` reads `0x15`, over the hardware
`machine.I2C` peripheral — SoftI2C ACKs a bare scan but times out on a real
register read on this bus). Still open: H6/H7. Software pass is P1/P4/P5 of
`.cursor/plans/dial.plan.md`.

## Filesystem

Write all device files to **`/flash`**, not `/`.

## Hardware

| Item | Value | Notes |
|---|---|---|
| Board | M5 Dial 2 (StampS3A) | UIFlow2 MicroPython; assume Dial family bring-up via `M5.begin()` + `m5ui.init()` (H1) |
| Display | LVGL / `m5ui`, 240×240 round | Home, list and status pages built at boot; the keyboard page on first use. Pages are re-textured and swapped with `screen_load()` |
| NFC | WS1850S @ I2C `0x28`, external Grove unit preferred | `dial_board.py`'s `make_reader()` auto-detects: it tries an external Grove RFID2 unit on Port A first (`sda=13 scl=15`, confirmed live 2026-09-22 via `probe_dial.py` stage 4 and a real card test) and falls back to the built-in reader (`sda=11 scl=12`, shares the bus with touch @ `0x38` and RTC @ `0x51`) when nothing acks on Port A. Both are hardware `machine.I2C` (confirmed H2/H3). The built-in reader's read/write was markedly less reliable than the Box's external Grove RFID2 unit despite identical code (`card_writer.py`/`ws1850s.py` are PEER copies, same poll timeouts) -- antenna detuning from sharing the enclosure with the LCD, touch controller, RTC, encoder and speaker, not software, confirmed by wiring the external unit and re-testing |
| NFC (Port A options) | PN532 `0x24`, WS1850S `0x28`, or MIKROE NFC Tag 2 Click (NT3H2111) `0x55` | `nfc_detect.py` scans Port A once at boot and prints `# nfc: <kind>`; identity reports `nfc_kind` (`pn532` / `ws1850s` / `click` / `internal`). PN532 goes through `pn532_writer.py` (NfcWriter's method names over `pn532.py`). With the Click, Read uses the built-in reader, and a tag "write" instead loads that card into the Click (`tag_emulator.py`): the screen shows Tap Wand, a wand reads it off the Dial, a press closes (write-all: next tag), and the Click keeps the card until the knob moves off that menu position. On the game and tag lists the Click otherwise follows the highlighted game's getcode card. No RF field, so the radio stays up. PN532 and Click paths not yet run on a Dial. |
| Encoder | `hardware.Rotary` | CW/CCW → `NEXT`/`PREV`. Lists over 10 items and the keyboard move once the knob has been still 300 ms; shorter lists move per detent |
| Button | `M5.BtnA` (encoder press) | Short click → `ACT`; hold 1 s → `EXIT` (back); a grey rim ring fills while held |
| Touch | LVGL callbacks | Enqueue intents only; server drains from its own loop |
| USB | native CDC | Port drops on every reset; `mpremote` resets the board |

The screens are the NFC Station's (`Bag3/Code/TeacherTools/NFC Station/`):
`station.py` (mode machine) and `station_ui.py` (painter), copied here.
Colours come from `Live_Page/.design_system/Sept 2026/tokens/`.

## Radio memory order — nothing new ahead of `prewarm()`

The radio needs one large **contiguous** block of IDF DRAM and takes it early;
nothing later in boot can un-fragment the heap enough to find it again.
`gc.mem_free()` does not measure this: the failure is fragmentation, not
exhaustion.

`run()` calls `code_link.prewarm()` (ESP-NOW and STA up, then down) right after
`M5.begin()`, before the UI and reader are built. `code_link.py` is imported at
`bdial_server.py` module scope, so anything added to it is allocated before
`prewarm()`. `code_sender.py` is imported inside `CodeLink.radio_on()`, after the
radio is up.

With the UI built before the radio, transfers fail: each send blocks 2 s and
raises `ESP_ERR_ESPNOW_NO_MEM`, with about 8.5 KB of internal heap free
(`docs_and_design/2026-10-20-espnow-serving/RESULTS.md`).

Rules:

1. No new module-scope content in `code_link.py`.
2. Diagnostics go in a separate module imported after the radio is up.
3. `prewarm()` stays directly after `M5.begin()`.

Full note: [`docs_and_design/2026-09-23-ap-memory-order.md`](../docs_and_design/2026-09-23-ap-memory-order.md)

## Screens and radio

At most one of {radio, NFC RF field} is energized at any instant.

| Screen | Shows | Click | Hold | Radio |
|---|---|---|---|---|
| Home | ring: Read / Tags / Text | open | — | serves |
| Tags | dot ring: loaded games, then Utility Tags ("No Game" title when none loaded) | open group | Home | serves |
| Group | All, Code, Play, the game's tags (Utility: `stop`, `battery`, `claim` — written as `claim@<host_id>`) | write the tag (All: each in turn) | Tags | serves |
| Read | each card's text | copy it to the next card | Home | off |
| Scan / write-all / result | target, Hold Card, result ring | — | back | off while the field is on |
| Text | ring keyboard; word bank = loaded games' tags, then `/flash/words.json` | type | discard prompt / Home | serves |

The radio serves whenever the reader field is off, with or without a game
loaded (S4, 2026-11-14; a request for a missing game is refused).
`station.py` calls `radio_off()` before the field comes up, and
`bdial_server._serve()` turns the radio back on (`CodeLink.radio_on()`) once
the field is off. A failed start is retried after `SHARE_RETRY_MS`.

Code tags are written as `getcode:<slug>@<id>`. A card that already carries
the target is reported, not rewritten. Success returns to the screen the
scan came from; failure re-arms the same scan.

Sounds: clicks, turns and scans are silent; a finished read or write beeps
twice at 4800 Hz, a failure three times at 3600 Hz.

## Serving over ESP-NOW

`code_link.CodeLink` serves; `code_sender.CodeSender` (a PEER copy of
`EspnowModem/host/code_sender.py`) runs the protocol; `NativeManager` drives
`espnow` directly (no C6 antenna pins). The wand drives the transfer:

| Direction | Message |
|---|---|
| wand → broadcast | `{"type":"code_req","id":r,"slug":s,"hub":h[,"host":id]}` |
| Dial → wand | `{"type":"code_offer","id":r,"name":n,"size":N,"sha":hex,"chunks":K,"chunk":245}`; `size` 0 is a refusal (`why`) |
| display → Dial | `{"type":"code_req","id":r,"slug":s,"hub":h,"file":<icon>}` (one icon) or `{...,"list_from":k}` (next page of icon names) |
| Dial → display | `{"type":"code_icons","id":r,"from":k,"n":total,"icons":[...]}` |
| wand → Dial | `{"type":"code_get","id":r,"from":i,"n":w}` (window of at most 16) |
| Dial → wand | raw frames `CX` + id(1) + seq(2) + up to 245 B |
| wand → Dial | `{"type":"code_done","id":r,"ok":b[,"why":...]}` |

A `code_req` with `host` set to another Dial's `HOST_ID` is ignored. Up to
`MAX_SESSIONS` (6) wands are served at once; more get a `busy` offer and
retry. A session idle for `SESSION_IDLE_MS` (15 s) is dropped and reported as
a failed pull. Files are `/flash/games/<slug>.py`; an empty slug means
`/flash/active.txt`.

Roles served (`code_sender.ROLE_FILES`): `wand` (and an empty `hub`) gets
`/flash/games/<slug>.py`; `icon_display` gets `<slug>_icon.py`, offered as
`<slug>.py`. The `icon_display` offer also carries `icons_n` (how many files
are in `/flash/games/<slug>_icons/`, `.py` only, at most 64) and `icons`, the
names that fit one 250 B ESP-NOW frame. The display asks for the rest with
`list_from`, answered by `code_icons`, then sends one `code_req` with `file`
per icon; the sender offers it under that name. A `file` request needs an
explicit slug and a role with icons; names containing `/` or `..`, or not
ending in `.py`, are refused with `why` `"no such icon"`. Icon transfers are
counted in `icons_served` / `icons_failed` and do not touch `last_result` or
`stats_log`.

`CodeLink.poll(on_event, should_abort)` handles one radio message per call.
`on_event` fires `'serving'` when a wand is offered a file and `'ok'`/`'fail'`
when it finishes; the finished transfer is in `last_result`, recorded to
`stats_log`, and emitted as a `pull` serial event.

Verification: `tools/devtests/test_dial_code_link.py` (CPython, the real wand
receiver over a fake radio) and `EspnowModem/tests/test_code_xfer.py`.

## Card text / wire contract

Identical to the Box. See `BroadcastBox/BBoxFirmware/README.md`. Plain NDEF
text; Classic writes never touch sector trailers; NTAG writes start at page
4 and stop after 36 pages; `stop_crypto1()` before every re-select.

| Item | Value |
|---|---|
| getcode card | `getcode:<slug>@<id>` (`<id>` = `code_link.HOST_ID`) |
| ESP-NOW channel | 1 (STA default, not connected) |
| Frame chunk | 245 B |

## Files

| File | Role |
|---|---|
| `main.py` | Boot entry; prints a `fatal` JSON rather than a bare traceback |
| `bdial_server.py` | Serial dispatch (`device=broadcast_dial`), games on flash, ESP-NOW serving; host for `station.py` |
| `station.py` | Screens' mode machine — copy of the NFC Station's, Dial changes listed in its docstring |
| `station_ui.py` | Round-screen painter — copy of the NFC Station's (keyboard built on first use, Dial beeps) |
| `station_fonts.py`, `text_entry.py`, `kb_rings.json`, `kb_letters.bin` | Copies from the NFC Station (fonts, keyboard state machine, keyboard ring image) |
| `dial_input.py` | Encoder + button + touch → `NEXT`/`PREV`/`ACT`/`EXIT`; identical to the NFC Station's copy |
| `dial_board.py` | Screen size, speaker volume, I2C pins, `make_reader()` |
| `code_link.py` | `CodeLink`, `NativeManager`, `prewarm()`, `HOST_ID`; see "Serving over ESP-NOW" |
| `fleet.py` | Status scan, find-device and staggered `code_push` distribution; imported on the first `fleet.*` command |
| `send_mode.py` | Backup send after a restart; see "Backup send" |
| `code_sender.py` | ESP-NOW sender — **PEER of `EspnowModem/host/code_sender.py`** (defines `mac_str_to_bytes()` itself) |
| `card_writer.py` | NDEF text read/write — **PEER of Box** |
| `ws1850s.py` | WS1850S driver — **PEER of Box** (H2 PASS: 0x28, VersionReg 0x15) |
| `json_link.py`, `reset_log.py`, `stats_log.py` | **PEER of Box** |
| `manifest.js` | `DIAL_FILES` / `loadDialFiles()` for ChatBroadcast; lists modules as `mpy/<name>.mpy` |
| `mpy/` | Generated `.mpy` of every module (`tools/build_mpy.py`); what the Dial runs |
| `boot.py` | M5Stack vendor UIFlow2 boot-option stub |
| `tools/probe_dial.py` | Bench probe: Phase 0 hardware discovery, not part of `DIAL_FILES` |
| `tools/test_dial_station.py` | Host tests (no hardware): menus, radio on/off per screen, writes, read/copy, text |

Copied peers differ from the Box originals only by a leading `# PEER: …`
header. `opcodes.py` / `nfc_reader.py` are not carried over; `pn532.py` is a copy from `Stations/SplatCompanion/Companion/lib/` for the PN532 option.

## Serial protocol

Same commands and events as the Box, with these differences:

- `ssid` is always `null` in `armed`, `mode` and the `arm` reply.
- `arm` and `disarm` are accepted and change nothing; `armed` reports whether the radio is on.
- `games.list` `pulls` is the number of successful wand pulls of that game since boot.
- Each finished transfer sends
  `{"type":"pull","slug":s,"role":r,"wand":"<mac>","ok":b,"ms":n,"why":w}`;
  `slug` and `role` are the served game's slug and the requester's `hub`
  (`wand` or `icon_display`). An idle-dropped session has `slug`, `wand` and
  `ms` null and `why` `"idle"`.

Identity payload:

```json
{"type":"identity","device":"broadcast_dial","version":"0.1.0","w":240,"h":240,"nfc":true|false,"host_id":"004c","upload":1,"features":["start_stop","replace_map","no_wand_games","resend_clean"]}
```

Fleet commands (`cls` is this Dial's `host_id`; need the radio up, i.e. no card being read or
written, else `error` `not_serving`):

- `fleet.scan`: broadcasts `status_poll` and, over 6 s, sends
  `{"type":"status_report","mac","kind","battery","rssi"}` per reply, then
  `{"type":"status_done","n"}`. `kind` is the device's `HUB_TYPE`. Wands and
  icon displays with `lib/game_slots.py` also send `"role"` (`player`,
  `splat_host`, `icon_display`) and `"g"`: their custom games, oldest first,
  as `[[slug, mode], ...]` (mode `s` solo, `h` Splat host game, `l` plain
  lobby, `o` ordinary, `x` will not load); the Dial passes both through.
  Newer devices also send `cls` (claiming controller's `host_id`), `nk`, `sh`,
  `co` (nickname, shape, colour), `r` (running game) and `v` (firmware
  version); the Dial passes them through when present
  (`docs_and_design/2026-12-joint/message-format.md`).
- `fleet.find {mac}`: broadcasts `find_device` `{mac, cls}` for that MAC.
- `fleet.set {mac, nk?, sh?, co?}`: unicasts `set_config` `{mac, cls, ...}`
  (empty string clears a field). Replies `ok` with `acked`; the device's one
  `status_report` answer is passed through even outside a scan.
- `fleet.start {slug, macs}`: unicasts `start_game` `{name, cls}` to each MAC.
- `fleet.stop {macs}`: unicasts `stop` `{cls}` to each MAC; the running game exits.
  Replies `ok` with `total` and `acked` (the MACs that acked).
- `fleet.distribute {slug, macs[, replace]}`: unicasts
  `{"type":"code_push","mac","slug","host","cls"[,"replace"]}` to one MAC every 2.5 s, at most
  3 unfinished at once. The device runs its getcode pull and launches the
  game. Each device sends `{"type":"dist_progress","done","total","mac","ok","why"}`
  (`ok` null and `why` `"pushed"` when sent; then true/false from its
  `pull`, `no_ack`, or `timeout` after 30 s), then `{"type":"dist_done"}`.
  The Dial shows a teal ring and "N of M updated" until 3 s after the end.
  `replace` is one game name for every device, or `{mac: game}` so each
  device gets its own (ChatBroadcast sends the game in the slot the teacher
  picked). A device holding three custom games drops `replace` if it has it,
  else its oldest, after the new game arrives.
- `fleet.cancel`: fails every unfinished device with `why` `"cancelled"`.
  Leaving the menus (scan, write, Read, keyboard) cancels with `"radio_off"`.

### Backup send (`send_mode.py`)

A send normally runs in the normal program, with no restart. The Dial restarts into send mode only
when `Fleet.room()` finds too little memory just before a send, or the radio refuses
(`ESP_ERR_ESPNOW_NO_MEM`) during one.

- **Before the restart:** the Dial writes what is left to `/flash/send.job`, then `/flash/send.flag`,
  and sends `{"type":"dist_restart","done","total","why"}` and `bye`. `main.py` removes the flag
  before anything else and ignores it after a power-on, so a crash or a pulled cable leads back to normal.
- **In send mode:** the radio comes up first. Only devices that lack part of the game are sent to. Each gets one
  try, then the usual `dist_progress` and `dist_done`. The first `identify` after the restart is answered
  with `"send_mode": 1` added, then with every result so far. `fleet.scan`, `find`, `start`, `stop`,
  `distribute`, `cancel`, `file.*` and `games.rescan` work; other commands get the error `sending`.
- **Back to normal:** 3 s after the last result (30 s if no app has asked `identify`), or after 3 minutes
  without a command if the app started something else there. Never during a send.
- In both modes an icon display counts as done only when it has all its icons. If it stops asking for 12 s,
  `why` is `"icons missing"`.

**Liveness is `heartbeat`, nothing else.** Never gate the link on `identity`.

## Deploy

Pass `resume` on every `mpremote` call against this board or the first
`fs`/`exec` de-enumerates the USB CDC port (see
`Bag3/Code/HARDWARE_PROTOCOL.md`). Batch work into one invocation, then a
plain `reset` (no `resume`) to bring the new code up.

**Modules go precompiled.** The Dial installs `mpy/<name>.mpy`, never the
module `.py` files: on MicroPython 1.27 compiling `.py` at boot costs the radio
the memory its first ESP-NOW send needs (`ESP_ERR_ESPNOW_NO_MEM`; MEMDIAG V3 on
branch `hw-send-hang-1205`). MicroPython imports `foo.py` ahead of `foo.mpy`,
so a module `.py` left on `/flash` silently undoes this; every install path
below except the app installers (see their note) deletes them. `boot.py`, `main.py` and the keyboard data stay as they are.

After editing any module `.py`, rebuild and commit its `.mpy`
(`pip install mpy-cross==1.28.0.post2` once):

```bash
python3 Bag3/Code/tools/build_mpy.py --device dial          # rebuild
python3 Bag3/Code/tools/build_mpy.py --device dial --check  # exit 1 if stale
```

```bash
ls /dev/cu.usbmodem*
cd Bag3/Code/TeacherTools/BroadcastDial/BDialFirmware
PORT=/dev/cu.usbmodemXXXX
python3 -m mpremote connect $PORT resume \
  fs cp mpy/*.mpy :/flash/ + \
  fs cp kb_rings.json kb_letters.bin main.py :/flash/ + \
  exec "import os
fl = os.listdir('/flash')
for n in fl:
    if n.endswith('.mpy') and n[:-4] + '.py' in fl:
        os.remove('/flash/' + n[:-4] + '.py')"
python3 -m mpremote connect $PORT reset
```

Never copy the module `.py` files (`fs cp *.py`) to the Dial.

**Do not use ChatBroadcast's firmware installer or the Flasher
on a Dial that already has firmware until the installer change from `5702e9f3` is in.** On this
branch it copies the `.mpy` files but leaves the old `.py` files, so the Dial keeps running the old
firmware with no error. ChatBroadcast's installer picks
`DIAL_FILES` when identity reports `broadcast_dial`, and refuses when no identity yet.

Every module reachable from `main.py` must be listed in `manifest.js`.

`tools/deploy_dial.py` is an alternative to the batched chain above — one
`mpremote` invocation per file, with a full read-back to verify each write
actually landed:

```bash
python3 tools/deploy_dial.py $PORT
```

It reads the file list from `manifest.js` itself, so it can't drift from
what the installer deploys. It stops on a stale `.mpy` and deletes the
replaced `.py` files before its reset.

`tools/deploy.py` is only for a very stale device or freshly re-flashed blank firmware; for routine updates reset, then copy the changed files in one `mpremote` call (HARDWARE_PROTOCOL.md, "Routine updates"). `python3 tools/deploy.py --type dial --changed $PORT` does the same from the shared tool, copying only
files whose on-device sha256 differs.

## Verified vs open

Verified on hardware 2026-10-20 (`docs_and_design/2026-10-20-espnow-serving/RESULTS.md`),
36 KB game to a MockWandEUM wand from a real card:

- SERVE: 2/2 pulls; 2/2 with a host-pinned card (`@004c`).
- WRITE menus (`SHARE_IN_MENUS`): 3/3 pulls, including one after an NFC card write.
- Single state (`c566a21`): `mode` reports `WRITE`, `arm` replies `armed: true`, 3/3 pulls, `games.list` counts them for the active game only.
- `arm`/`disarm` over serial, 20/20 cycles in place.

Open:

- Several wands at once, and the icon-display role on hardware (offline tests only).
- Off-USB (battery) speaker volume check for `SPEAKER_VOLUME` in `dial_board.py`.
- The buzzer was reported as only clicking on 2026-10-20; not yet compared with the
  pre-ESP-NOW firmware.

Static checks done off-device: `python3 -m py_compile` on every `.py`;
`python3 tools/test_dial_station.py` green; import graph from `main.py` matches `DIAL_FILES`.
