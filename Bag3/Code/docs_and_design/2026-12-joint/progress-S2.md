# Progress — S2

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## Done
- 2026-12-02 Step 1 (read and report): checked `Experiments/MiniSplatCompanion/` against plan §8.
  No files changed. Report sent to oversight.
  - Met: one Splat (`SplatHub(count=1)`); `/splat_mac.txt` pin with first-found fallback;
    onboard antenna (`EXTERNAL_ANTENNA = False`, prewarm GPIO14 = 0); radio prewarm first in
    `main.py` (same inline pattern as the Wand's `main.py`); MAX17048 + 3 status pixels;
    `lib/` byte-identical to `Wand Module/lib/` except `espnow_manager.py` line 39 (documented)
    and its own `hubtype.py`; all 22 `.py` pass `py_compile`.
  - Gaps: no off-device test; reports `kind="wand"` and pulls as `"wand"`; unpinned companions
    can take each other's Splats; README still says "experiment".

## Open
- Waiting for oversight OK before the move (step 2).
- Questions to oversight: companion `kind` string; pull hub name for the `splat` file (needs
  S3 `code_sender.py` `ROLE_FILES`); whether the companion saves its first-found Splat address
  to `/splat_mac.txt`.

## Decisions

## Lessons
- Splat address for `splat_join` matching: `splat.hub.links[0].mac_address` ("AA:BB:..",
  upper case); `None` until an unpinned companion has found a Splat.
- Controller `code_sender.py` `ROLE_FILES` serves only `wand`/`""` and `icon_display`.
