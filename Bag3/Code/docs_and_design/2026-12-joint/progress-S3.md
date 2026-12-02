# Progress — S3

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight
**2026-12-02, companion pulls: done** (commit after 12fbda9). Tell S2 it can switch over.
- `ROLE_FILES` gains `"splat_companion": ("_splat", False)` in **both** copies:
  `BDialFirmware/code_sender.py` and `BBoxFirmware/code_sender.py`. A pull with hub
  `splat_companion` gets `<slug>_splat.py`; no icons; unknown hubs are still refused.
- Proof: py_compile on both; an off-device check of `CodeSender._lookup` / `_icon_path` against a
  temp games dir passed on both copies (wand → `tag.py`, icon_display → `tag_icon.py`,
  splat_companion → `tag_splat.py`, missing slug and `splat_mini` → refused).
- App: kind `splat_companion` → S. I removed my provisional `splat_mini` mapping;
  `distribute_test.mjs` and `distribute_screens.mjs` still all pass.

Still open from my phase-1 report: (1) the `v` version format and minimum; (3) may the overlay CSS
move from `distribute.js` into `css/app.css`; (4) OK to start the Flasher entry once S2 is merged.

## Done
- **Phase 1, controllers** (commit 4c28a57). Each tree edited separately:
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
- **Phase 1, ChatBroadcast** (commit 7a6b8d5), `js/distribute.js` only:
  - headings Mine / Not assigned / Other controller from `cls` vs identity `host_id`;
  - labels letter + 6 digits, S and X kinds; nickname from the device; ID shape+colour icon;
  - details row, "Needs update" (no `v`, or below `MIN_DEVICE_VERSION`), "Not heard";
  - edit pop-up → `fleet.set`; Start → `fleet.start`; Find only Mine / Not assigned;
  - merged rescans with "Heard N of M"; localStorage nicknames removed.
  - Tests: `distribute_test.mjs` all pass; `distribute_screens.mjs` (Playwright, fake status) all
    pass; other `*_test.mjs` unchanged.

## Open
- Phase 2: Flasher Splat Companion entry — waits for oversight to say S2's tree is merged.
- `MIN_DEVICE_VERSION` is null until S1/S2 fix the `v` format.

## Decisions
- Companion `kind` is `splat_companion` (oversight, 12-02) → S.
- `claim` label in the menus; the HOST_ID suffix is added only at write time (no new
  module-scope string in the servers).
- Edit pop-up offers 16 symbol shapes and 12 bright colours (leds.py names).
- New overlay CSS is injected from `distribute.js` (`#dist-style`) because `css/app.css` is not in
  S3's files; can move into app.css's "Distribute code" block if oversight allows.
- A device of another controller can never be selected (its firmware drops our `cls` sends).

## Lessons / pre-existing issues seen
- The two `fleet.py` copies already differed (Dial-only per-device `replace`); not reconciled.
- `BBoxFirmware/tools/box_menu_check.py` crashes at baseline: `'DONE' is not in list` (line ~78).
- `ChatBroadcast/tools/splat_game_check_test.mjs`: 13 failures at baseline too.
- `bdial_server.py` / `bbox_server.py` load before `prewarm()`, so their own code is allocated
  ahead of the radio; additions there are kept to a few lines, logic lives in lazy `fleet.py`.
