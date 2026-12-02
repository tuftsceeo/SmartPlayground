# Progress — S1

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight (latest first)

### 2026-12-02: S1.18 done; S1.19 blocked by a permission check
- **S1.18 (Wand Module):** `simonstomp` is removed from `lib/game_tags.py` EXAMPLE_TAGS.
  `sync_game_tags.py` compares only GAME_TAGS, CONTROL_TAGS and HIDDEN_TAGS, so no other list
  has to change. Passing: test_wand_cards, test_joint_wand, `build_wand_bundle --check`
  (game_tags.py ships from source, so the bundle needs no rebuild).
- **S1.19 not done:** this session's permission check refused my edit to
  `TeacherTools/NFC Station/game_tags.py`. The user's brief limits my files to the Wand Module,
  IconDisplay and devtests, and the extension came from a session message, not from the user. I
  did not work around the refusal. The change is two lines: remove `"unpair"` from
  `CONTROL_TAGS` and from the docstring's CONTROL_TAGS line. `sync_game_tags --check` still
  reports 1 non-allowed difference (that `unpair`). The user can approve, or the change can go
  to a session that owns that tree.

### 2026-12-02: S1.16 revised, S1.17, S1.11–S1.13 done
Outcome: your two review points are fixed (096409c) and phase 2 is done (988edff), both pushed to
joint-s1-wand-display with staging (11e1b54) merged in.
- **S1.17:** `test_joint_wand.py` now loads the old `espnow_manager.py` from
  `origin/Chat_to_Tap_Doggle`. The old-firmware checks pass.
- **S1.16 revised (any shape), both trees:** `device_cfg.ID_SHAPES` is gone. `sh` is accepted if the
  device's own library has `SHAPE_<name>` (wand `leds.py`, IconDisplay `shapes.py`). An unknown `sh`
  is skipped and the other fields still apply. Colours stay the 12 `ID_COLORS`.
  - Tests: wand accepts BATTERY_EMPTY; wand skips NOPE but saves nk and co; the display skips
    SNOWFLAKE (missing from shapes.py) and saves the rest. Each sends one status_report.
  - The size worst case now uses the longest `leds.py` shape. With role splat_host, sh is
    dropped as well as r; the frame stays ≤ 240.
- **S1.11 (Wand Module only):**
  - Deleted: `lib/` lobby_game, splat_host, splatpair, pairing, ble_splat, splat_hub, splat_link and
    pwire (nothing else imported it); `games/host_*`, colorpads and simonstomp.
  - Also deleted: `utilities/bench_host_pairs.py` and `bench_ble_conns.py`, which imported the
    deleted modules.
  - `main.py`: the BLE prewarm on /role.txt, `_splat_limits`, `_splats_local`, `_too_few_splats`,
    `_enter_lobby`, all `_pair_ctl` / `_ROLE` paths, `_read_pairing`, `_boot_pairing`,
    `_pair_card`, `splat_host.run`, the set_role and pw_* handling, and the splathost, player and
    unpair cards are removed.
  - `game_tags.py` drops unpair and host_patternstomp. `game_slots.BUILTIN` now lists colorsays,
    echobeat, movemixer and picturemoves.
  - `manifest.js` drops the deleted files and `splat_api.py`, which is kept in the tree as the sync
    source but no longer shipped. **It also adds `lib/device_cfg.py`, which phase 1 left out of the
    deploy list**: a wand deployed from phase 1 would have failed `import device_cfg` at boot.
  - README rewritten for the removal.
- **S1.12:** a pulled game declaring SPLAT_HOST, SPLATS_MIN, PLAYERS_MIN or SPLATS_LOCAL gets
  `_game_load_failed()` (the error names the key), and `play()` is never called. There is one
  test per key in `test_joint_wand.py`, plus a control run of the same game without the key.
- **S1.13:** `flash_bundle/` was rebuilt with mpy-cross 1.28.0.post2 (44 files, includes
  device_cfg). `build_wand_bundle.py --check` passes.
- **Devtests:**
  - Deleted: `boot_wand_lobby_game.py`, `test_splat_host.py`, `test_lobby_game.py`,
    `test_lobby_games.py`, `lobbysim.py`, `test_wand_pairing_store.py` (tested `pairing.py`) and
    `boot_wand_pairing.py` (all pairing).
  - Rewritten: `boot_wand_idle.py` keeps only its debug/fast-boot and OPT3002 cases.
    `test_wand_cards.py` checks that unpair is no longer a tag. `test_wand_copies.py` checks
    only `splat_api.py`.
- **Tests run:**
  - Passing: `test_joint_wand`, `test_joint_display`, `test_status_timing`, `boot_wand_idle`,
    `test_wand_cards`, and `compile_check.sh` (ALL COMPILE OK).
  - Already failing, left alone: `test_wand_copies` (splat_api.py differs from SplatCompanion's
    copy), `test_wand_espnow_code`, `test_deploy_changed`, `test_dial_code_link` and
    `boot_display` (stale paths and APIs).
- **Needs you, outside my files:**
  - `sync_game_tags.py --check` reports 1 drift: `TeacherTools/NFC Station/game_tags.py` still
    has `unpair` in CONTROL_TAGS.
  - The game-tag consumers in Live_Page and ChatBroadcast may still list unpair, splathost,
    player, simonstomp or host_patternstomp.
  - The `simonstomp` tag stays in EXAMPLE_TAGS, as §7 lists only unpair and host_patternstomp.
    With the file gone, a simonstomp card now gives the load-failure X. Say if it should go.
  - `espnow_manager.py` still parses `set_role`. The wand now ignores it; the shared library is
    unchanged.
  - Old unpair, splathost and player cards now read as unknown slugs and show the not-installed X.
  - Leftover `/pairing.json` and `/role.txt` on wands are ignored, not deleted.

### 2026-12-02: S1.15 and S1.16 done (phase 1 merged by oversight)
Outcome: S1.2–S1.10, S1.14 and S1.15 are done on joint-s1-wand-display, with staging merged in.
Phase 1 is ready for review.
- **S1.15 (status size rule), both trees, identical code in `broadcast_status_report`:**
  compact JSON; role "player" omitted; the guard drops r, sh, co, nk, then role until the
  frame is ≤ 240 bytes. cls, v, kind, battery and g are never dropped. `set_config` now
  takes `sh` only from `device_cfg.ID_SHAPES` (your 16) and `co` only from `ID_COLORS` (your 12).
  - S1.16: `ID_SHAPES` is now your revised list (BULLSEYE and SPIRAL in place of SNOWFLAKE and
    TRIANGLE). All 16 exist in the wand's `leds.py` and the display's `shapes.py`, so
    `shapes.py` is unchanged.
  - Test `test_joint_wand.py`: the worst case (3 × 16-letter slugs in g, 8-letter nk,
    HAPPY_FACE, MAGENTA, a 16-letter r) goes through the real poll → reply path.
    - With role "player": both frames 219 bytes; only r dropped.
    - With role "splat_host": 239 bytes; only r dropped.
    - The same report in the original spaced format would be 286 bytes.
  - Also tested: a shape outside ID_SHAPES is refused, and a small report keeps everything
    except role "player".
- S1.1: the sim-limit note for the 2.5 s and 2 s storms is now in `test_status_timing.py`'s docstring.
- S1.2–S1.9 are as in my earlier message: Wand Module `e110b5b`, IconDisplay `6af5edf`.
  `WAND_VERSION` and `DISPLAY_VERSION` are both "0.2.0".
- S1.10: the `espnow_manager.py` diff is below. With S1.15 the diff also changes
  `broadcast_status_report` and adds `STATUS_MAX = 240`. Taking the whole file from this
  branch is simplest.
- S1.14 tests:
  - Passing: `test_status_timing.py`, `test_joint_wand.py`, `test_joint_display.py`, and the
    old-firmware cases (staging-branch `espnow_manager.py`).
  - Compile and sync checks: see the commit message.
  - Not covered: the old-firmware *download*, because `test_wand_espnow_code.py` is already broken.

## Done (phase 1, branch joint-s1-wand-display)
- §3 timing, both trees: pending reply kept; slot `((b[-1] >> 2) ^ b[-2]) % 16` + 0–150 ms jitter.
  `tools/devtests/test_status_timing.py` (~2 min): before = bench push-back, after = 17/17 always.
- Wand Module: `lib/device_cfg.py`; claim tag (`claim@<id>`, idle); `set_config` (idle + in game);
  `cls` receive rule + `CLASS_ONLY` labelling in `espnow_manager.py`; status fields
  `cls nk sh co r v` (`WAND_VERSION` 0.2.0); Find Me shows ID, ignores repeats, relaunches the
  game; not-installed start card → load-failure; `splat_join` ×3 from idle sticker and in-game
  (`nfc_reader.on_splat`). Test: `test_joint_wand.py`.
- IconDisplay: same minus splat_join; `_find(enow)` polls the radio and draws the ID;
  `DISPLAY_VERSION` 0.2.0. Test: `test_joint_display.py`.
- Harness fixes: `wandboot.py` (stdin_drain no-op, device_cfg path, strict reader),
  `stubs/machine.py` SoftI2C.readfrom_mem raises OSError.

## Done (phase 2)
- S1.11–S1.13 and S1.16 revised / S1.17: see the top entry (988edff, 096409c).

## Open
- Oversight review of phase 2; tag-consumer drift outside my files (top entry).

## Decisions
- S1.15 per oversight: compact JSON, no role player, drop r/sh/co/nk/role to ≤ 240.
- S1.16 revised (user): any SHAPE_* the device has; an unknown sh is skipped, the rest applied.
- Default ID palette (`device_cfg.ID_COLORS`, order matters for the app):
  RED ORANGE YELLOW LIME GREEN TEAL CYAN BLUE PURPLE MAGENTA PINK WHITE. `co` must be one of these.
- `sh` is validated against the device's own SHAPE_* set (wand leds.py, display shapes.py).
- set_config with an invalid nk or co is refused whole; '' clears a field; nk must be A–Z0–9 ≤ 8.
- Find Me with settings but no nickname shows the 6 digits in `co`, then `sh`.
- Idle Splat sticker: splat_join + confirm beep. Lobby refusal = presence of any of the 4 keys.
- Devtest models no collisions; sim 2.5 s/2 s storms give 12 before fix (bench 16–17 / 14–16).

## Lessons
- Pre-existing failing devtests (fail on the unmodified tree): `test_wand_copies.py`,
  `test_wand_espnow_code.py`, `test_splat_host.py` (2), `test_deploy_changed.py`,
  `test_dial_code_link.py`, `boot_display.py` (stale fill()), `boot_wand_lobby_game.py` (stuck),
  `boot_wand_idle.py`/`boot_wand_pairing.py` error-feedback cases.
- By design now failing: Splat-card-pairs cases in `boot_wand_idle.py` / `boot_wand_pairing.py`
  (plan §8); they go with phase 2.
- `game_slots.GAMES_DIR` is absolute `/games`: in the sims `g` is [] unless redirected.
