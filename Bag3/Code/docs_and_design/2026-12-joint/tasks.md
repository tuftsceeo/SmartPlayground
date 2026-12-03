# Joint plan task list

Kept by oversight. Updated at every review. Plan sections (§) refer to
[../2026-12-01-joint-plan.md](../2026-12-01-joint-plan.md).

**Status values**
- **Checked**: committed, and oversight has reviewed the diff and re-run its tests. Merged into
  staging.
- **Committed**: pushed by the session, not yet reviewed by oversight.
- **In progress**: the session is working on it, nothing pushed.
- **Not started**: in the plan, not yet begun.
- **Waiting**: blocked on another task (named).
- **New**: added after the plan was approved (marked with the date).

## Summary (2026-12-02 09:15 UTC)
Each task is counted once, in the column for its current status.

| Session | Tasks (incl. new) | Checked by oversight | Committed, unchecked | Planned, not done | New, not done |
|---|---|---|---|---|---|
| S1 Wand + Icon Display | 19 | 19 | 0 | 0 | 0 |
| S2 Splat companion | 18 | 16 | 0 | 0 | 1 |
| S3 Controllers + device list + Flasher | 17 | 17 | 0 | 0 | 0 |
| S4 Knowledge + Simulator | 8 | 8 | 0 | 0 | 0 |
| Oversight | 5 | 2 | 0 | 3 | 0 |
| **Total** | **67** | **62** | **0** | **3** | **1** |

## S1 — Wand + Icon Display (`joint-s1-wand-display`)
| # | Task | § | Status |
|---|---|---|---|
| S1.1 | Status-reply timing fix + devtest reproducing the 11-18 numbers | §3 | Checked (`e2aa0aef`; before-fix numbers match the bench, after: 17/17 with 1–8 pollers) |
| S1.2 | Status fields `cls nk sh co r v`; `WAND_VERSION` 0.2.0; display version constant | §3 | Checked |
| S1.3 | `device_cfg.py` + `/device.json` (wand, display) | §2 | Checked |
| S1.4 | Claim tag read in the idle loop (wand, display) | §1 | Checked |
| S1.5 | `set_config` handling, idle and in game | §2 | Checked |
| S1.6 | `cls` receive rule and `CLASS_ONLY` send labelling in `espnow_manager.py` | §4 | Checked |
| S1.7 | Find Me: ID screen, ignore repeats, relaunch interrupted game (wand, display) | §5 | Checked |
| S1.8 | Error screen for a start card of an uninstalled game | §6 | Checked |
| S1.9 | `splat_join` send: idle branch and in-game `NfcReader` hook | §8 | Checked |
| S1.10 | Send `espnow_manager.py` diff to oversight for S2 | — | Checked |
| S1.11 | Phase 2: delete lobby, Splat host and wand-pairing files, paths and tags | §7 | Checked (also fixed: device_cfg.py added to manifest.js) |
| S1.12 | Phase 2: refusal for games declaring lobby/Splat-host constants | §7 | Checked |
| S1.13 | Phase 2: rebuild `flash_bundle/` | §7 | Checked (`--check` up to date) |
| S1.14 | Off-device proofs: `cls` cases, `set_config` refusal, import order, old-firmware compatibility, `sync_game_tags --check` | Testing | Checked (old-firmware download path not covered: its existing test was already broken; code_push handling unchanged) |
| S1.15 | Status size rule: compact JSON, omit role "player", drop r/sh/co/nk to fit 240 bytes; validate `set_config`; worst-case devtest | §3 | Checked (219 bytes worst case; same code in both trees) |
| S1.16 | `set_config` `sh` accepts only the 16 shared ID shapes (not any `SHAPE_*`); use the updated list | §2 | Checked (any shape; unknown shape skipped) |
| S1.17 | Pin the old-firmware reference in `test_joint_wand.py` to `Chat_to_Tap_Doggle` (staging now holds the new code) | Testing | Checked |
| S1.18 | Drop `simonstomp` from `EXAMPLE_TAGS` (its game was deleted) | §7 | Checked (new 2026-12-02) |
| S1.19 | Update `TeacherTools/NFC Station/game_tags.py` copy (`unpair` removed) so `sync_game_tags --check` passes | §7 | Checked (new 2026-12-02; done by oversight: S1's session correctly refused a file outside its brief) |

## S2 — Splat companion (`joint-s2-splat-companion`)
| # | Task | § | Status |
|---|---|---|---|
| S2.1 | Check MiniSplatCompanion against plan-B goals; report gaps | §8 | Checked (report reviewed; answers sent) |
| S2.2 | Move the tree to `Bag3/Code/SplatCompanions/` | §8 | Checked (`b41063a3`, pure rename) |
| S2.3 | Off-device test with fake radio and fake Splat | §8 | Checked (`6c4cc089`) |
| S2.4 | `kind` `splat_companion`, `v` 0.2.0, `PULL_HUB` `splat_companion` | §3, §8 | Checked (pull through the Dial's real `code_sender` tested) |
| S2.5 | Save the first Splat found to `/splat_mac.txt` | §8 | Checked |
| S2.6 | `device_cfg.py` + status fields | §2, §3 | Checked |
| S2.7 | `cls` receive rule: copy S1's `espnow_manager.py` changes | §4 | Checked (differs from the wand copy only by antenna, splat_join routing and the size rule) |
| S2.8 | Find Me on the companion | §5 | Checked |
| S2.9 | `splat_join` receive | §8 | Checked |
| S2.10 | README: move out of "experiment", copies list, hardware-to-confirm list | §8 | Checked |
| S2.11 | Same status size rule on the companion (copy S1's code) | §3 | Checked (new 2026-12-02; interim copy per the note, swap to S1's code under S2.7) |
| S2.12 | Update `ID_SHAPES`: BULLSEYE and SPIRAL replace SNOWFLAKE and TRIANGLE | §2 | Checked (new 2026-12-02; any shape in `leds.py`; bad field skipped) |
| S2.13 | Hardware-run companion section drafted | Testing | Checked (merged; user questions batched by oversight) |
| S2.14 | Replace the interim size code with S1's `STATUS_MAX` version | §3 | Checked (new 2026-12-02) |
| S2.15 | `splatsoak` load-test game (wand + Splat files) for hardware plan phase 6 | Testing | Checked (new 2026-12-02; `73fffad`, 78/78 companion tests) |
| S2.16 | Companion status lights breathe 30-60% once paired, like Bag2 (hardware run: too bright) | — | Checked (new 2026-12-03, user decision; `1ef312e`: fixed library scalar 0.5 at boot in place of the wand's light sensor, regular colours, 86/86) |
| S2.17 | Code-pull progress lights use regular colours, not BLUE_DIM (user: no dim colours) | — | Folded into S2.18 |
| S2.18 | Companion 3-colour ID code: lights always status (steady unpaired, breathing paired, low-battery triple red), Splat shows the code in 3 segments, games get null `leds`, `splatmap` layout probe | §8 | In progress (new 2026-12-03, user decision) |

## S3 — Controllers + device list + Flasher (`joint-s3-controllers-app`)
| # | Task | § | Status |
|---|---|---|---|
| S3.1 | Claim utility tag on Dial and Box | §1 | Checked |
| S3.2 | Forward new status fields | §3 | Checked |
| S3.3 | `cls` on `find_device` and `code_push` | §4 | Checked |
| S3.4 | `fleet.set` and `fleet.start` | §6, §9 | Checked |
| S3.5 | Device list: headings, labels, details, "Needs update", edit pop-up, merged scans, nicknames retired | §9 | Checked |
| S3.6 | Flasher Splat Companion entry | §8 | Checked (whole folder ships minus .md/tests; `splat_mac.txt`, `device.json` preserved) |
| S3.7 | Dial/Box serve companion pulls (`ROLE_FILES`) | §8 | Checked (new 2026-12-02, from S2) |
| S3.8 | `MIN_DEVICE_VERSION` "0.2.0" with numeric compare | §9 | Checked (new 2026-12-02) |
| S3.9 | Move the device-list CSS into `css/app.css` | §9 | Checked (new 2026-12-02) |
| S3.10 | Claim note text under 5 words: "Tap tag to claim" | §9 | Checked (new 2026-12-02) |
| S3.11 | Guard `Fleet._send_one` cleanup on a malformed address | — | Checked (new 2026-12-02) |
| S3.12 | Device list handles missing `role`, `r`, `sh`, `co`, `nk` | §9 | Checked (new 2026-12-02) |
| S3.13 | Update app `ID_SHAPES`: BULLSEYE and SPIRAL replace SNOWFLAKE and TRIANGLE | §9 | Checked (new 2026-12-02; 111 shapes from shapes5.js, scrolling grid) |
| S3.14 | Controllers keep up to 16 characters of `sh` (was 12; BATTERY_EMPTY is 13) | §9 | Checked (new 2026-12-02) |
| S3.15 | Old-firmware rows: keep the "Needs update" badge but stay selectable with Find Me (found in oversight's visual review) | §9 | Closed, not merged: oversight's premise was wrong. The greyed row is pre-game-slots firmware (no `g`), whose games fail to start after a download; that guard predates the plan and stays. Current firmware without `v` only shows the badge. |
| S3.16 | "Tap tag to claim" note styled like the overlay's grey subtitle | §9 | Checked (new 2026-12-02) |
| S3.17 | Companion ID code in knowledge, send-time check, Simulator panel and device-list dots | §8, §9 | Checked (`641ace8d`, merged `b0f79f50`; Simulator 91, app tests, sync checks pass. Open: Simulator Splat shows the code once S2.18 lands) |

## S4 — Game generation + Simulator (`joint-s4-gen-sim`, run by the S3 session)
| # | Task | § | Status |
|---|---|---|---|
| S4.1 | Remove lobby, Splat host and wand-Splat game types from knowledge and checks | §7 | Checked (13 old splat_game_check failures fixed) |
| S4.2 | Add the `splat` device file type | §8 | Checked (`378e9c2a`) |
| S4.3 | "Other classes nearby?" choice → `CLASS_ONLY` | §4 | Checked (`378e9c2a`) |
| S4.4 | Waiting-screen and role-card game patterns | Decisions | Checked (`378e9c2a`) |
| S4.5 | `cls` as a reserved message key in `platform.md` | §4 | Checked (`378e9c2a`) |
| S4.6 | Simulator: remove the JS lobby; add the companion | §7, §8 | Checked (Simulator pytest 90 passed; vendor resynced by oversight after S1.18) |
| S4.7 | Rebuild CoderKit; run sync `--check` tools and tests | Testing | Checked (one baseline failure remains: CoderKit kit_test next-device chaining, 3 requests vs 2 expected) |
| S4.8 | Triage the 13 baseline failures in `splat_game_check_test.mjs` | — | Checked (triaged: all 13 are lobby/Splat-host cases; fixed under S4.1) |

## Oversight
| # | Task | Status |
|---|---|---|
| O.1 | Hardware run script for the user (final phase). Note: open the Flasher from the staging branch and set its advanced ref to `joint-claim-splat`; the hosted page lacks the companion entry until merge. | Done (`hardware-run.md` + `hardware-run-companion.md`) |
| O.2 | Sign-off and merge staging into `Chat_to_Tap_Doggle` | Waiting (hardware run) |
| O.4 | Hardware test plan covering every change, user vs local agent, 3 USB ports (`hardware-run-plan.md`) | Done (new 2026-12-02; revision 2, waiting for the user's review) |
| O.5 | Code-generation test of Splat companion games (about 10 games through the checks and Simulator) | Waiting (companion passes the hardware run; user decision 2026-12-02) |
| O.3 | Re-promote ChatBroadcast and Simulator copies into `Live_Page/` | Waiting (O.2) |

## Noted, not tasks
- `box_menu_check.py` crashes on the original code (baseline), found by S3. Not in scope.
- `Experiments/EspnowModem/host/code_sender.py` stays without the companion entry, on purpose.
