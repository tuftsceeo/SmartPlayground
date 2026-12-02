# Progress — S3

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight
**2026-12-02: S3.7–S3.11 done** (S3.8–S3.11 in commit 72e5752; staging merged in first).
- S3.7 Companion pulls: `ROLE_FILES` `splat_companion` in both `BDialFirmware/code_sender.py` and
  `BBoxFirmware/code_sender.py` (commit 32ccbb6). S2 can switch over.
- S3.8 `MIN_DEVICE_VERSION = "0.2.0"`, numeric compare per part; `splat_mini` → S restored.
- S3.10 Note under Other controller is now "Tap tag to claim".
- S3.11 `Fleet._send_one` (both trees) removes a peer only if `add_peer` succeeded; the test fake's
  `remove_peer` now raises on a bad address, so `test_set_nack_and_bad_mac` covers it.
- S3.9 Overlay CSS moved from `distribute.js` into `css/app.css` "Distribute code" block.
- Proof: py_compile both `fleet.py`; `test_fleet.py` OK on Dial, OK (1 skipped) on Box;
  `distribute_test.mjs` and `distribute_screens.mjs` all pass; screenshot unchanged.

Waiting only on: your word that S2's tree is merged, for S3.6 (Flasher entry).

## Done
- **Phase 1, controllers: S3.1–S3.4** (commit 4c28a57). Each tree edited separately:
  - `BDialFirmware/` and `BBoxFirmware/`: `UTILITY_TAGS` gains `claim`; `_card_text` writes it as
    `claim@<HOST_ID>` (Dial: card writes and the emulated tag both go through it).
  - `fleet.py` (both): `cls` on `find_device` and `code_push`; forwards `cls nk sh co r v`;
    `set()` sends `set_config` and forwards that device's one `status_report` outside a scan;
    `start()` unicasts `start_game {name, cls}`; shared `_send_one` (bad MAC → not acked).
  - Servers (both): `fleet.set {mac, nk?, sh?, co?}` → ok + `acked`; `fleet.start {slug, macs}` →
    ok + `total` + `acked` list.
  - `code_link.py` untouched in both trees.
  - READMEs: Dial fleet section and Group row; Box Utility Tags and command list.
  - Tests: `BDialFirmware/tools/test_fleet.py` 13 pass on the Dial copy; with
    `FLEET_DIR=…/BBoxFirmware` 12 pass + 1 skipped (per-device `replace` is Dial-only).
    `test_dial_station.py` 17 pass. `box_menu_check.py`: utility + claim checks pass.
- **Phase 1, ChatBroadcast: S3.5** (commit 7a6b8d5), `js/distribute.js` only:
  - headings Mine / Not assigned / Other controller from `cls` vs identity `host_id`;
  - labels letter + 6 digits, S and X kinds; nickname from the device; ID shape+colour icon;
  - details row, "Needs update" (no `v`, or below `MIN_DEVICE_VERSION`), "Not heard";
  - edit pop-up → `fleet.set`; Start → `fleet.start`; Find only Mine / Not assigned;
  - merged rescans with "Heard N of M"; localStorage nicknames removed.
  - Tests: `distribute_test.mjs` all pass; `distribute_screens.mjs` (Playwright, fake status) all
    pass; other `*_test.mjs` unchanged.

## Open
- S3.6 Flasher Splat Companion entry — waits for oversight to say S2's tree is merged.

## Decisions
- Companion `kind` is `splat_companion` (oversight, 12-02) → S.
- `claim` label in the menus; the HOST_ID suffix is added only at write time (no new
  module-scope string in the servers).
- Edit pop-up offers 16 symbol shapes and 12 bright colours (leds.py names).
- Overlay CSS lives in `css/app.css` "Distribute code" (oversight allowed that block only).
- `v` minimum 0.2.0 (message-format.md).
- A device of another controller can never be selected (its firmware drops our `cls` sends).

## Lessons / pre-existing issues seen
- The two `fleet.py` copies already differed (Dial-only per-device `replace`); not reconciled.
- `BBoxFirmware/tools/box_menu_check.py` crashes at baseline: `'DONE' is not in list` (line ~78).
- `ChatBroadcast/tools/splat_game_check_test.mjs`: 13 failures at baseline too.
- `bdial_server.py` / `bbox_server.py` load before `prewarm()`, so their own code is allocated
  ahead of the radio; additions there are kept to a few lines, logic lives in lazy `fleet.py`.
