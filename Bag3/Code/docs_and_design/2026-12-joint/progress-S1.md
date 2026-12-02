# Progress — S1

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## Done
- §3 status-reply timing fix in `espnow_manager.py`, both trees (Wand Module, IconDisplay):
  a pending reply is kept; slot = `((b[-1] >> 2) ^ b[-2]) % 16` + 0–150 ms jitter (`os.urandom`,
  imported inside the function). Devtest `tools/devtests/test_status_timing.py`: 17 bench MACs,
  before = bench push-back (1.5 s storm 8, 1.25 s random min 3 / median 12, 8 controllers min 0);
  after = 17/17 in every window, 2/4/8 controllers at 1–3 s gaps.

## Open
- §3 status fields (`cls nk sh co r v`) via `status_extra`; §1 claim; §2 `device_cfg.py`;
  §4 `cls` filter + `CLASS_ONLY`; §5 Find Me relaunch; §6 not-installed start; §8 `splat_join` send.
- Send oversight the `espnow_manager.py` diff for S2 when radio changes are done.

## Decisions
- Devtest models no collisions or controller drops; it proves push-back and slot spread only.
- Sim's 2.5 s / 2 s storms give 12 before the fix (bench 16–17 / 14–16): sim gaps are near-exact.

## Lessons
- Pre-existing failing devtests (fail identically on the unmodified tree; not touched):
  `test_wand_copies.py`, `test_wand_espnow_code.py` (stale MockWand paths),
  `test_splat_host.py` (2 cases), `test_deploy_changed.py`, `test_dial_code_link.py`.
- `test_status_timing.py` takes ~2 min.
