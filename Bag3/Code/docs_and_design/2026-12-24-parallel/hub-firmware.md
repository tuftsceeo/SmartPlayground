# Status note: Hub Firmware

**Session:** Hub Firmware. **Branch:** `claude/hub-firmware`, from `origin/design-2` `16d69238` (not moved).
**Updated:** 2026-12-24. **State:** plan written, waiting for Jenn's OK. No firmware changed.

**SIMULATED:** all 7 Dial and Box test scripts pass on the unchanged code, and again with `ed8c249c` applied in a throwaway copy. The CrowPanel has no tests.
**HARDWARE:** none run.

## Check first

| Question | Answer |
|---|---|
| Is the Dial memory fix in `Chat_to_Tap_Doggle`? | No. `5702e9f3` and `2be800c0` are not in its history, and it has no `build_mpy.py` and no hand-made copy: its Dial, Box and CrowPanel folders are identical to design-2. The fix is also missing from design-2, `midDecember-additions` and `September_2026`. |
| What hub firmware differs between `Chat_to_Tap_Doggle` and design-2? | None, either way. `Chat_to_Tap_Doggle` (`09c6b8c0`) has 0 commits that design-2 lacks and is 73 behind. |
| Where to start? | design-2. It already contains all of `Chat_to_Tap_Doggle`. |
| Is `2216c9f6` (send-hang) in? | No, not in any of the five branches compared. |
| Where is `ed8c249c`? | `midDecember-additions`, and since tonight `claude/knowledge-sync` (merge `35ef22c6`). |

## Plan

1. **Games with no wand part.** Cherry-pick `ed8c249c` unchanged. The trial applied without conflicts.
2. **CrowPanel classroom report.** In `panel.py` `on_msg`, forward `cls nk sh co r v` as well as `role g`. Only that line from `4090bb92`.
3. **CrowPanel classroom limit.** Confirmed: none of its messages carries `cls`, so another class's devices accept them. Add `"cls": HOST_ID` to Find and send (`fleet.py:65,136`), Start (`panel.py:267,455`) and Stop (`panel.py:466`). The broadcast Stop becomes a dict, because the list `["stop"]` cannot carry a label. "Not assigned" devices still accept everything.
4. **CrowPanel `fleet.start` and `fleet.stop`.** Add both to `host.py`, with the Dial's replies.
5. **Box: clear the picked game.** The app sends `replace` as `{mac: slug}`. The Box accepts only a string and silently ignores the dict (`bbox_server.py`, `do_fleet_distribute`). Copy the Dial's handling into the Box's `fleet.py` and `bbox_server.py`.
6. **Old parts after a re-send** (Bug Review finding). Confirmed, and reproduced in simulation on the Dial: after re-sending only `tag.py`, `tag_icon.py` and `tag_splat.py` were still there, and `code_sender` serves any part file it finds.
   - Dial fix: `game_upload.py` remembers the files received in this send. On `games.rescan`, delete that game's other parts, tags and icons. A send that fails before the rescan deletes nothing.
   - Box and CrowPanel: the app writes their files directly, so the firmware cannot see a send. This needs an app change (see "Needs from others").
7. **Last: Dial memory fix and rebuild.** In the trial, `build_mpy.py --check` failed after `ed8c249c` (both server files stale) and passed after a rebuild. I will copy files, not merge the branch: a partial merge would mark the left-out files as merged, and a later merge would skip them.
   - **Bring in:** the Dial and Box files (`manifest.js`, `mpy/`, READMEs, `deploy_dial.py`), `Bag3/Code/tools/` (`build_mpy.py`, `deploy.py`, `deploy_bak.py`), `HARDWARE_PROTOCOL.md` (one conflict to resolve) and the `bag3-hardware-protocol` skill.
   - **Leave out:** `Live_Page/Flasher/` (3 files), `ChatBroadcast/js/device/boxFirmwareInstaller.js`, and `.github/workflows/mpy_check.yml` (it runs only on pull requests into `September_2026`).

**Tests:** run the Dial and Box scripts before and after. Add one test each for CrowPanel start, stop, labels and report fields, the Box `replace` dict, and the Dial re-send.

**Hub feature list:** recommended, not in the plan until approved. Add `"features": [...]` to each hub's identity reply. Cost: about one line and one test per hub, plus a few dozen bytes of memory. The app can already detect a missing command (`unknown_cmd`), but not an ignored option such as the Box's `replace` dict.

## Risk: installing from the app after step 7

MicroPython loads `foo.py` ahead of `foo.mpy`. After step 7 the file lists install `.mpy` files, and the installer must delete the old `.py` files. The two edits that do this are among the files left out. Until they land, installing from ChatBroadcast or the Flasher onto a Dial or Box that already has firmware leaves the **old firmware running, with no error**. `deploy.py` and `deploy_dial.py` do delete the old files.

## Questions for Jenn

1. **OK the plan, including the files outside my three folders in step 7?** Recommend yes.
2. **Who makes the installer edits?** Recommend: Teacher App takes the 8-line `boxFirmwareInstaller.js` edit from `5702e9f3`/`2be800c0`, and you decide on the `Live_Page` edit. Until both land, install this branch only with the deploy tools.
3. **Add `2216c9f6`?** One line: the Dial stops a send at the first failure instead of waiting about 2 s per failed packet. Recommend yes, Dial only. The Box and CrowPanel have the same loop. Its test file already fails on design-2 for another reason (`CodeLink` has no `arm`).
4. **Add the hub feature list?** Recommend yes.
5. **Fix two more CrowPanel gaps?** It ignores the `replace` dict as the Box does, and its `code_sender.py` cannot serve Splat parts, although `ed8c249c` makes it list Splat-only games. Recommend yes to both.

## Needs from others

- **Teacher App:** the installer edit (question 2). For Box and CrowPanel, delete a game's old parts before a re-send.
- **Knowledge Sync:** it already carries `ed8c249c`, which this branch will also cherry-pick. Whoever merges second may get conflicts where step 5 edits the same Box code; keep this branch's version of the hub files.

## For Teacher App (planned, not built)

- CrowPanel `fleet.start {slug, macs}` replies `{"type":"ok","id","cmd":"fleet.start","slug","total","acked":[macs]}`.
- CrowPanel `fleet.stop {macs}` replies `{"type":"ok","id","cmd":"fleet.stop","total","acked":[macs]}`.
- Errors for both: `no_macs`, `not_serving`; `fleet.start` also `unknown_slug`.
- `acked` means the radio delivered the message. A device from another classroom can appear there and still ignore it, so compare `cls` in `status_report`.
- CrowPanel `status_report` adds `cls nk sh co r v` when the device sends them.
- Jenn decided the app controls only the teacher's own classroom. Sending, Start, Stop and Find for devices claimed by another hub will not be built.

## Knowledge impact

- None yet. After the build: CrowPanel Start and Stop from the app, the CrowPanel classroom limit, Box clearing the picked game, and Dial and Box modules installed as `.mpy`.

## Splat Bar items (D6), listed only

- `_bar` role in both `code_sender.py` files, both servers' `STAGING_SUFFIXES`, `game_upload.py` `STAGED`, and the suffix lists `ed8c249c` adds.
- Fleet screens show kind `splat_bar`. The CrowPanel needs the same lists.

## Usage

Plan stage done. I expect to finish the build in this session. Not polling while waiting.
