# Progress — S2

Read at the start of each work block. Keep it short: done, open, decisions, lessons.

## For oversight

### 2026-12-02 — Phase 1 (step 2) report

**Outcome:** step 2 is done and proved off-device. The companion is in `Bag3/Code/SplatCompanions/`
(git mv, no copy). It has `device_cfg`, the status fields, the `cls` rule, Find Me and `splat_join`
receive. `tests/test_companion.py` passes 43 of 43 checks. One message-format problem needs your
decision (Q5 below). It also affects S1's wand.

**Done** (commits `b41063a`, `6c4cc08`, `43e0fcc` on `joint-s2-splat-companion`; merged staging at `34ea2ae`):
- **Move:** `git mv Bag3/Code/Experiments/MiniSplatCompanion Bag3/Code/SplatCompanions`.
- **Test first:** `tests/compboot.py` boots the real `main.py` on wandsim's fake radio and fake BLE
  Splats. It imports `tools/devtests/wandsim.py` and does not edit it. The baseline (12 checks)
  passed on unchanged code before any feature was added.
- **`lib/device_cfg.py`:** loads `/device.json`; a missing or corrupt file reads as `{}`. Writes
  go to a temp file that is renamed over the real one. `set_config` applies only when the stored
  `cls` matches the message `cls`. An empty string clears a field, and invalid values are skipped.
  `set_cls` replaces `cls` only.
- **Its `espnow_manager.py` copy:** adds `self.cls` and the `cls` receive rule, with `splat_join`
  exempt. `poll()` now returns `splat_join` and `set_config` (the latter only for this device's
  mac). It also adds a status-report size guard (Q5).
- **`main.py`:**
  - `STATUS_KIND = "splat_companion"`; `PULL_HUB` stays `"wand"` as you said; `v` = `0.2.0`.
  - Status fields `cls`, `nk`, `sh`, `co`, `r`, `v` go through `status_extra`.
  - `set_config` is handled in idle and in game, and sends one `status_report` after it applies.
  - Find Me shows the ID colour on the 3 pixels for 5 s and plays one Splat sound ("duck").
    Repeat copies are ignored. In a game, it relaunches the interrupted game from its start.
  - `splat_join`: only the companion holding Splat `s` acts. It takes the wand's `cls`. If `name`
    is installed it starts it, and a game already running under that name is left alone. If
    `name` is not installed it flashes red and emits an `error` line. A copy with the same
    `(cls, name)` within 2 s is ignored.
- **`mini_splat.py` (Q3):** saves the first Splat it finds to `/splat_mac.txt` and adds an
  `address()` accessor.
- **README:**
  - The file held two concatenated copies; I kept the newer one.
  - It now gives the new path and behaviour, lists every `lib/` difference, notes the pin race,
    and has "To confirm on hardware" (MAX17048, GPIO20 × 3, antenna).
- **Proof:**
  - `python3 Bag3/Code/SplatCompanions/tests/test_companion.py` prints "companion tests passed"
    with 43 ok and exit 0.
  - `py_compile` passes on every `.py` in the tree.
- **Checks covered:**
  - import order: prewarm → tree modules → `enow.init` → `device_cfg` / `mini_splat`;
  - `cls` cases: unassigned, claimed, other class, unlabelled;
  - `set_config`: refused on a mismatch or when unassigned; applied, cleared, invalid value
    skipped; one reply;
  - Find Me: idle, in game with relaunch, 3 copies giving one Find Me, another class dropped,
    another device ignored;
  - `splat_join`: other Splat ignored, 3 copies giving one start, the cls exemption, a running
    game not restarted, a game not installed, no name;
  - the pin file;
  - the lobby refusal;
  - report size.

**Not done:**
- **S1's `espnow_manager.py` changes:** not copied yet. I am waiting for you to send them. I did
  see S1's commit `e2aa0ae` (status timing) on its branch.
- **`CLASS_ONLY` broadcast tagging:** not added. It lives in `espnow_manager.broadcast()`, so I
  will take it from S1's diff.
- **`PULL_HUB`:** still `"wand"` until S3's `ROLE_FILES` entry is merged.

**Questions:**
- **Q5 (needs a decision, affects the wand too). `status_report` can exceed ESP-NOW's 250-byte
  limit.** On the device, the send would then raise and the device would silently not answer
  status. Measured with `json.dumps`, which uses the same `", "` / `": "` spacing as MicroPython:
  - 3 slots of 16-char slugs, every new field, typical `sh`/`co`: **291 bytes** (wand with
    `kind: "wand"`: 280);
  - 3 slots of 8-char slugs: 259;
  - 3 slots of 4-char slugs: 243;
  - the old fields alone: 188.
  The note's "under 240 with the longest `g`" cannot hold with all of the new fields.
  - Interim fix in my copy only: `broadcast_status_report` drops `r`, `co`, `sh`, `nk`, `role` in
    that order until the report fits 240. `cls` and `v` are always kept (the app's headings and
    "needs update" depend on them). Test: the worst case is sent at 235 bytes, with `r`, `co`
    and `sh` dropped.
  - Please decide the real rule in the message-format note. Options: this drop order for every
    device; compact JSON separators (if v1.28 `json.dumps` supports them); omitting `role` when
    it is `"player"`; shorter `g` entries. Then tell S1 and me.
- **Q6. Default ID colour palette.** The note says "one of 12 palette colours" but does not list
  them. I used `RED ORANGE YELLOW LIME GREEN TEAL CYAN BLUE INDIGO PURPLE MAGENTA PINK` (all
  `leds.py` names). S1's `finddevice.py` and S3's app must use the same list. Please fix it in
  the note.
- **Q7 (FYI).** The USB `identity` line still says `device: "splat_mini"`, and `hubtype.txt` is
  still `splat_mini`. I left both alone. Tell me if the Flasher (S3) needs `splat_companion` there.

**What the big goal of this session is:** Turn MiniSplatCompanion into the one-per-Splat companion in `Bag3/Code/SplatCompanions/`: it stores and runs games, joins a classroom through `splat_join`, and answers status, Find Me and `set_config`.
**What you were working on last:** Step 2, the move plus the features, proved by the 43-check off-device test.
**What has changed since the last reply:** The tree is moved, all step-2 features are in, the test harness and tests are added, the README is rewritten, and the status-size guard is added. All of it is pushed.
**What are the next steps:** Copy S1's `espnow_manager.py` changes when you send them (status timing, `CLASS_ONLY`). Apply your answers to Q5–Q7. Switch `PULL_HUB` once S3's entry is merged.

## Done
- Step 1: checked MiniSplatCompanion against plan §8 (6 of 7 checks met; no test). Answered by oversight.
- Step 2: move, test harness (baseline first), device_cfg, status fields, cls rule, Find Me,
  splat_join, Splat pin, README. 43 of 43 checks pass.

## Open
- Copy S1's `espnow_manager.py` changes when oversight sends them, including `CLASS_ONLY`.
- Set `PULL_HUB = "splat_companion"` when oversight says S3's `ROLE_FILES` entry is merged.
- Q5 status size, Q6 palette, Q7 identity string: waiting on oversight.

## Decisions
- Oversight 2026-12-02: kind `splat_companion`; pull hub `splat_companion` (later); pin the first
  Splat found; hardware assumptions listed under "To confirm on hardware"; reports go in this file
  (no send_message).
- Mine: `splat_join` repeats keyed on `(cls, name)` for 2 s; a join to the game already running
  does not restart it; Find Me drops other messages while it shows, except `code_push`, which is
  kept.

## Lessons
- `wandboot.py` is wand-only. The companion harness must set `network.WLAN.mac` after `_purge()`
  and `exec`, or `get_own_mac()` reads the stub's default MAC.
- CPython's real `select` is already loaded, so the stub cannot shadow it. The harness gives
  `stdin_drain` a fake `select`.
- Controller sends in the harness advance virtual time, so they must run inside the stdout
  capture.
- Splat address for `splat_join`: `splat.address()`, which is `None` until a Splat is found.
- Controller `code_sender.py` `ROLE_FILES` serves only `wand`/`""` and `icon_display`.
