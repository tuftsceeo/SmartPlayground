# Progress — S3

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight
**2026-12-02: trimmed status reports handled** (your note on omitted role / r / sh / co / nk).
- `distribute.js`: a report that has `g` but no `role` clears the row's role (null = player);
  a report without `g` (pre-slot firmware) still keeps the earlier role, as before. Missing
  `nk`/`sh`/`co`/`r` were already read as unset; the details now leave out "Playing" when `r` is
  missing instead of showing "Nothing".
- Tests: new case "trimmed reports: missing role, r, sh, co, nk read as unset" in
  `distribute_test.mjs`; `distribute_screens.mjs` checks the Playing line is absent with no `r`.
  Both all pass.

**2026-12-02: S3.6 done** (Flasher Splat Companion entry; staging merged in first).
- `Live_Page/Flasher/js/devices.js`: entry `splat_companion` ("Splat Companion", icon `footprints`),
  `manifest: "splat_companion.yml"`, `hubTypeValue: "splat_mini"` (what `hubtype.txt` ships today),
  `hubTypeAlias: "splat_companion"`, root `/`, no hubtype write, `preserveFiles` lists
  `splat_mac.txt` and `device.json` (the Flasher only writes files, so both survive anyway).
- `Live_Page/Flasher/manifests/splat_companion.yml`: the whole `Bag3/Code/SplatCompanions`
  folder minus `.md` and `tests/`, so files S2 adds ship with no edit here.
- `Live_Page/Flasher/README.md`: Splat Companion added to the device list.
- Proof:
  - The Flasher's own `parseManifestYaml` / `isExcludedPath` / `shouldIncludeFile` on the staging
    folder keep 23 files: `hubtype.txt`, `jumpin.py`, `main.py`, `mini_splat.py`, `stubs.py` and
    all 18 `lib/*.py`. This matches the README deploy list. Dropped: `README.md`, `tests/*`.
  - `getDeviceByHubType("splat_mini")` returns `splat_companion`.
  - Playwright: the Flasher page shows the card "Splat Companion / One per Splat toy" with no page
    errors. The sandbox blocks the Tailwind and Lucide CDNs, so no card has icons here;
    `footprints` exists in lucide-static 0.460.0.
- Rechecked SplatCompanions just now: S2's branch adds `lib/device_cfg.py`, which the manifest
  already includes. `hubtype.txt` is `splat_mini` on staging and S2's branch. If S2 renames it to
  `splat_companion`, change `hubTypeValue` (one line).

All S3 tasks (S3.1–S3.11) are now done.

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
- None. Watch: S2 renaming `hubtype.txt` would need `hubTypeValue` changed in the Flasher.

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

## S4 scope (taken over 2026-12-02; pushed on `joint-s3-controllers-app`)

### For oversight
**2026-12-02 S4.1, S4.6, S4.7 done** (cd619bc4, c69d1698, e9ed3c69 on `joint-s3-controllers-app`).
Full run: every ChatBroadcast `*_test.mjs` passes; Simulator pytest 90 passed, node 13/0,
`sync_sources --check` OK (44), `room_smoke` PASS; `sync_splat_actions`, `sync_icons`,
`sync_shapes5 --check` OK. Two failures, both already at the staging merge ca45f504:
- `sync_game_tags --check`: `TeacherTools/NFC Station/game_tags.py` still has `unpair`, removed
  from `Wand Module/lib/game_tags.py` by S1 (988edff0). Outside my file list; S1's or mine?
- `CoderKit/tools/kit_test.mjs`: "next-device chaining" expects 2 requests, gets 3.
- (Also `build_skill` warns `build/pyodide` is missing; artifacts will not run the simulator.)
Choices to confirm: `roles.js` keeps `hasPreview: false` for `splat` though the Simulator now has
companions; `distribute.js` still shows `splat_host`/`h`/`l` reported by older firmware.

**2026-12-02 S3.14:** `do_fleet_set` keeps 16 characters of `sh` (12 for `nk`, `co`) in
`BroadcastDial/BDialFirmware/bdial_server.py` and `BroadcastBox/BBoxFirmware/bbox_server.py`;
`BATTERY_EMPTY` (13) now fits. Staging (`joint-claim-splat`) merged in. Idle until S1 phase 2.

**2026-12-02 (resumed):** S4 commits now ride on `joint-s3-controllers-app` (as you said);
`joint-s4-gen-sim` stays local only.
- **S3.13 (any shape):** `ID_SHAPES` in `js/distribute.js` is now every `SHAPE_*` in
  `js/ledicons/shapes5.js` (111; pictures first, then digits and letters); the edit pop-up shape
  grid scrolls (`.dist-edit-shapes { max-height: 168px; overflow-y: auto }` in the "Distribute
  code" block). 12 `ID_COLORS` unchanged. Supersedes 06157665.
  `docs_and_design/2026-12-joint/message-format.md:17` still names the old 16; yours to update.
- **Splat tab:** `index.html` device tabs gain "Splat code" (`data-role="splat"`); `app.js`'s
  generic tab code enables it when Splat code exists. Not seen in a browser: the full app needs
  the CodeMirror CDN, which the sandbox blocks.
- **Pre-existing failures (same at 06157665^):** `check_tags.mjs` (nfc_sound has `note_c_high`),
  `chat_ui_smoke.mjs` (marked STALE in its header). `splat_game_check_test.mjs` 13 → S4.1.
- `js/roles.js` edit approved; `gameName.js` left alone; S4.8 accepted, fix under S4.1.

### Done
- S4.5: `knowledge/platform.md` — reserved key `cls` section; `set_config`, `splat_join` added to
  the never-use types. `tools/prompt_eval.mjs` flags a broadcast that sets `"cls"`.
- S4.3: `platform.md` "Other classes nearby? (`CLASS_ONLY`)": default everyone nearby; offer
  "Our class only" as a `[CHOICES:]`; yes → `CLASS_ONLY = True` in every device file.
  `interview.md` item 7 asks "Other classes nearby?" only when devices signal each other;
  brief gains `classes` ("Other classes nearby") in `BRIEF_FIELDS` (`js/prompt/buildRequest.js`).
- S4.4: `game_patterns.md` Pattern B renamed "role cards" (cards, never join order or a lobby);
  new Pattern E "waiting screen for N players" (beacons, count by mac + self, hourglass for all,
  no host).
- S4.2: `knowledge/devices/splat.md` (facts from `SplatCompanions/main.py`, `mini_splat.py`,
  `lib/splat_api.py`): `SPLATS_LOCAL = 1`, eight-arg wand contract, `splats` 8th, stubs, 3 lights.
  `js/roles.js` row `splat` (`_splat`, hubtype `splat_companion`, no preview, action-name check).
  `wand.md` points Splats-with-a-companion to the splat file.
- Tests: `chat_request_test.mjs` 21 pass (new: splat role contract + template passes the send
  check, bad names caught; knowledge contains the new sections; brief `classes`).
  Other `*_test.mjs` pass except `splat_game_check_test.mjs` (13, as before → S4.1).

- S4.1 (ChatBroadcast): `splat_host_games.md` deleted; `game_types.md` rows 7/9 gone, type 2 =
  Splats with companions; wand.md Splats section → pointer (color table moved to splat.md);
  platform, game_patterns, interview, troubleshooting, policy, ADDING_A_DEVICE updated.
  `splatGameCheck.js`: wand refuses `_LOBBY_KEYS` and `net`/`splats` use; splat file needs
  `SPLATS_LOCAL = 1`. `splat_game_check_test.mjs` rewritten (was 15 FAIL at ca45f504; now passes).
  `prompt_eval.mjs`: lobby simulation and `--self-test-sim` removed; Splat cases expect a splat file.
- S4.6 (Simulator, via a fork): JS lobby, peers, headless, `sim_run.mjs` and lobby tests deleted;
  `runtime.py` refuses `_LOBBY_KEYS`; vendor resynced; Splat companion added
  (`<sim-room>.splatSource`, `settings.splats` 0-4). ChatBroadcast listens for `companion-print`.
- S4.7: CoderKit `skill/`, `skill.zip`, `artifact/` rebuilt.

### Open
- Nothing in S4 beyond the two questions above.
