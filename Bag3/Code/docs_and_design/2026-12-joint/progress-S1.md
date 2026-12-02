# Progress — S1

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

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
- **status_report size**: worst case 289–293 bytes (> 240). Asked oversight (options sent).
- Phase 2 (§7) waits for oversight's merge notice.

## Decisions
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
