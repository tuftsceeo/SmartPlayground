# Progress — S1

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight (latest first)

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

## Open
- Phase 2 (§7) waits for oversight's merge notice.

## Decisions
- S1.15 per oversight: compact JSON, no role player, drop r/sh/co/nk/role to ≤ 240; sh ∈ ID_SHAPES.
- Default ID palette (`device_cfg.ID_COLORS`, order matters for the app):
  RED ORANGE YELLOW LIME GREEN TEAL CYAN BLUE PURPLE MAGENTA PINK WHITE. `co` must be one of these.
- `sh` is validated against the device's own SHAPE_* set (wand leds.py, display shapes.py).
- set_config with any invalid value is refused whole; '' clears a field; nk must be A–Z0–9 ≤ 8.
- Find Me with settings but no nickname shows the 6 digits in `co`, then `sh`.
- Idle Splat sticker: splat_join + confirm beep; `unpair` card still pairs-off until phase 2.
- Devtest models no collisions; sim 2.5 s/2 s storms give 12 before fix (bench 16–17 / 14–16).

## Lessons
- Pre-existing failing devtests (fail on the unmodified tree): `test_wand_copies.py`,
  `test_wand_espnow_code.py`, `test_splat_host.py` (2), `test_deploy_changed.py`,
  `test_dial_code_link.py`, `boot_display.py` (stale fill()), `boot_wand_lobby_game.py` (stuck),
  `boot_wand_idle.py`/`boot_wand_pairing.py` error-feedback cases.
- By design now failing: Splat-card-pairs cases in `boot_wand_idle.py` / `boot_wand_pairing.py`
  (plan §8); they go with phase 2.
- `game_slots.GAMES_DIR` is absolute `/games`: in the sims `g` is [] unless redirected.
