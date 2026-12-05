# Session record: 12_3_fixes, the 2026-12-05 demo, and clean-up

Covers the coordinator session from the 12-03 fix plan through the 12-05 demo and the post-demo PR. The coordinator
planned and merged. Sub-sessions (cloud) and local agents wrote the code. The local hardware agent ran the devices.
All times are UTC.

**Where to look for detail:**
- **Fix status (C1–C9) and replies to hardware issues:** [STATUS-cloud.md](STATUS-cloud.md).
- **Hardware bench run and its issues:** [`tools/devtests/hw_bench/`](../../tools/devtests/hw_bench/) (`STATUS.md`, `REPORT.md`, `REPORT2.md`, `ISSUES.md`).
- **Demo decisions and the morning checklist:** [2026-12-04-demo-readiness.md](../2026-12-demo/2026-12-04-demo-readiness.md).
- **Who flashed what, when:** [`DEVICE_VERSIONS.md`](../../DEVICE_VERSIONS.md).
- **Known issues:** [`known_issues/README.md`](../../known_issues/README.md).

## Outcome

- **The demo ran on 12-05;** the user reported it "went well enough".
- **This PR** (`12_3_fixes-to-september`) merges `12_3_fixes` into `September_2026` and re-promotes `Live_Page/`
  (ChatBroadcast, Simulator, IconEditor/webapp) from the Bag3 trees. GitHub Pages redeploys on merge.
- **Three branches stay out of it** (see "Unfinished").

## Issues found

From the hardware bench run (`hw_bench/ISSUES.md`) and demo prep.

| # | Issue | Status |
|---|---|---|
| 1 | Chat says the display needs no file; Send then refuses the wand+display game (Star Shake) | Fixed, 6a65f3e1 |
| 2 | Chat names a Splat game "Frog Splat"; Send refuses the name | **Open.** Sub-session `pd-hw-4` waits for the user's OK; nothing pushed |
| 3 | "Start on 1" restarts a Splat game the getcode pull already started (low) | **Open** |
| 4 | Color Match idle screens differ, sim vs hardware | Not a bug (reply in STATUS-cloud) |
| 5 | A page reload loses the magic-code unlock and the Box/Dial link | Fixed, fcbf54ce |
| 6 | Display-only game: Send says it's on the hub, but the Dial doesn't list it; distribute fails `unknown_slug` (`_boot_scan_games` skips `_icon.py`/`_splat.py`) | **Open** |
| 7 | First distribute of a wand game: Dial `code_link.py _send` fails `ESP_ERR_ESPNOW_NO_MEM`; retry a minute later worked | **Open.** Proposed: retry once after ~20 ms |
| 8 | Wand `B4:3A:45:8A:97:58`: NFC `Bad ACK` at boot, then a self-reset (1 boot in 50) | **Open.** Note: `known_issues/2026-12-04-wand-nfc-bad-ack-at-boot.md` |
| 9 | Wand `B4:3A:45:8A:8F:D8`: same `Bad ACK` (1 in 50); its status_report says `BATTERY_EMPTY` at battery 104 | **Open**, same note; the label is a separate bug |
| — | de3404fe wands don't broadcast Cooking/Melody/game-tag scans, so a narrator can't hear them | Worked around: paired-wand unicast for Cooking only (`pd-narrator`) |
| — | StickS3 Narrator crashed at boot: `TypeError: can't convert str to int` in `tag_for_raw_bytes` | Fixed on `pd-narrator`, a67a5c17 |
| — | Dial DRAM nearly used up after boot | Recorded in `known_issues/2026-11-14-dial-keyboard-send-stall.md`; no fix |

Other new known-issue notes from this period: controller card mode blocks the app (12-02), companion ID code
collisions, Splat sound-off/all-tasks-off mute (12-03), C6 unique ID shared, Splat pairing and sleep (12-04).

## Modifications and fixes

### Merged into `12_3_fixes` (in this PR)

| Item | What changed | Where |
|---|---|---|
| C1 game tags check | `tools/check_game_tags.py` reports drift between the game-tag copies (reports only) | Bag3/Code/tools |
| C2 corn | Corn icon kept (291 icons); the premade Cooking + Corn example was removed after the demo (user: it was meant to be built live in chat) | IconDisplay icons, ChatBroadcast |
| C3 Find Me | Find Me keeps the running game | Wand Module, SplatCompanions |
| C4 check_tags | `check_tags.mjs` passes (`note_c_high`) | ChatBroadcast |
| C5 remote pages | Remote catalog pages, daa5feda | M5Paper Remote |
| C6 pairing doc | First come, first served is the design | docs |
| C7 card-mode scans | `card.exit` on Box and Dial; the app retries a scan once | Box, Dial, ChatBroadcast |
| C9 sim errors to chat | Icon Display / Splat companion sim errors open the Can't-simulate pop-up; USB wand `game_load` error adds "Fix it in chat", 73fc9e9a | ChatBroadcast `js/app.js` |
| #1 Star Shake | Wand-only games may send Icon Display station-mode show/dance, 6a65f3e1 | ChatBroadcast |
| #5 reload | Unlock and Box/Dial link kept across a reload, fcbf54ce | ChatBroadcast |
| Box tag menu | The tag menu shows with no game loaded, f6d5a74a | BroadcastBox |
| Companion claim | Green claim signal when `splat_join` sets a new `cls`, f9b851fa | SplatCompanions |
| Icon Display feedback | Breathing idle, wand-style tap feedback, no repeat for a card left on the reader, fbdec665 | Stations/IconDisplay |
| Live_Page | ChatBroadcast, Simulator, IconEditor/webapp re-copied from Bag3 (53 files), c950b19d | Live_Page |

### Hardware changes (recorded in `DEVICE_VERSIONS.md`)

- **Icon Display `A0:F2:62:FF:FE:86`:** `main.py` and `lib/idle_fx.py` flashed from 5cff0e31; backup and boot log kept.
- **StickS3 `14:C1:9F:D4:CD:64`:** was a Broadcast Box; overwritten with the StickS3 Narrator (user approved). One Box is left (`D5:51:C0`).
- **One demo wand:** flashed with `narrator_link.py` + the Cooking change from `pd-narrator`; it unicasts to the narrator.
- **Wands `97:58` and `8F:D8`:** set aside (Bad ACK). `97:58` still needs restoring.
- **Bench wands, Dial, companions:** see the `hw_bench` logs and backups.

### Standalone demo work (not merged, by choice)

- **`pd-narrator` (a67a5c17):**
  - `Bag3/Code/TeacherTools/StickS3Narrator/`: main, boot, phrases, UI, and copies of `espnow_manager.py` and `game_tags.py` from `Wand Module/lib` at de3404fe;
  - 20 Bag2 clips, plus 14 espeak-ng clips (8 ingredients, 6 recipe results);
  - `Bag3/Code/Wand Module/lib/narrator_link.py`: unicasts `{"type":"narrate",...}` to the narrator MAC;
  - `Bag3/Code/Wand Module/cooking.py`: says the game start, each ingredient and the recipe result.
  - Only the Bag3 Wand Module tree was touched; Bag2 wasn't.

## Unfinished, and where it sits

| Item | Where | Next step |
|---|---|---|
| echobeat stop check | Branch `fix-companion`, 2900685a | Review and merge |
| Splat cap 4 → 8 | Branch `pd-c8-splatcap`, 944d499c | 8-companion sim test timed out; find the count that boots |
| StickS3 Narrator | Branch `pd-narrator`, a67a5c17 | Decide: keep standalone or integrate. Hardware result after a67a5c17 never reported |
| Melody narration | Not started | Same unicast pattern as Cooking |
| Narrator clip quality | espeak-ng clips sound robotic | Re-record or use better TTS |
| Corn | Has a narrator clip; not an ingredient in `cooking.py` | Add it, or drop the clip |
| #2 Frog Splat name | Sub-session `pd-hw-4`, blocked on the user | Give the OK or close it |
| #3, #6, #7 | Not started | See the table above |
| #8/#9 NFC Bad ACK, `BATTERY_EMPTY` label | Known-issue note | Investigate; restore wand `97:58` |
| C3 Find Me | Merged; never tested on hardware | Run H5 per STATUS-cloud |
| C7 card mode | Merged; never tested on hardware | Bench test |
| Live_Page game-tag copies | `Live_Page/WebApp2/hubCode2/game_tags.py`, `js/utils/commands.json` drift; C1 reports it | Sync them |
| Simulator display | No Icon Display station mode in the sim | Add it |
| Leftover toast | ChatBroadcast | Find and remove |
| Box count | One Box left | Re-flash a StickS3 as a Box if needed |

## Testing on this branch (off-device)

- **Bag3 ChatBroadcast node tests:** 14/14 pass (15 before the Cooking + Corn example test was removed).
- **Live_Page Simulator pytest:** 99 passed.
- **Live_Page ChatBroadcast:** `send_checks_test`, `splat_game_check_test`, `preview_no_wand` and `check_tags` fail with ENOENT, because they read Bag3 sibling folders (`DemoGames`, `Experiments`, `Wand Module`) that don't exist beside the copy. They are path-only failures; the same tests pass in Bag3.
- **Hardware:** see `hw_bench/REPORT2.md`. Nothing in the Live_Page promotion runs on a device.
