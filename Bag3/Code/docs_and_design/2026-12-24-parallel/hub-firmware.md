# Status note: Hub Firmware

**Session:** Hub Firmware. **Branch:** `claude/hub-firmware`, from `origin/design-2` `16d69238` (not moved).
**Updated:** 2026-12-25. **State:** built and pushed, ready to flash one Dial. Not tested on hardware.

**SIMULATED:** all 8 Dial and Box test scripts and the CrowPanel test pass. `build_mpy.py --check` passes (23 Dial, 14 Box modules).
**HARDWARE:** none run.

**Do not install this branch on a Dial or Box from ChatBroadcast or the Flasher.** Neither deletes the old `.py` files, so the old firmware keeps running with no error. TeacherApp's installer deletes them since `364f457f` (simulated only). Use `deploy_dial.py` or `deploy.py` for the Dial, and the README's copy-then-reset commands for the Box.

## Check first

| Question | Answer |
|---|---|
| Is the Dial memory fix in `Chat_to_Tap_Doggle`? | No. `5702e9f3` and `2be800c0` are not in its history, and it has no `build_mpy.py` and no hand-made copy: its Dial, Box and CrowPanel folders are identical to design-2. The fix is also missing from design-2, `midDecember-additions` and `September_2026`. |
| What hub firmware differs between `Chat_to_Tap_Doggle` and design-2? | None, either way. `Chat_to_Tap_Doggle` (`09c6b8c0`) has 0 commits that design-2 lacks and is 73 behind. |
| Where to start? | design-2. It already contains all of `Chat_to_Tap_Doggle`. |
| Is `2216c9f6` (send-hang) in? | No, not in any of the five branches compared. |
| Where is `ed8c249c`? | `midDecember-additions`, and since tonight `claude/knowledge-sync` (merge `35ef22c6`). |

## Done

| Step | Commit | What changed |
|---|---|---|
| 1. Games with no wand part | `3fbd2f8f` | `ed8c249c`, same diff |
| 2. CrowPanel report | `6348ab2c` | `status_report` passes on `cls nk sh co r v` |
| 3. CrowPanel classroom limit | `b7079c40` | Find, send, Start and Stop carry `cls`. The broadcast Stop is now a dict. "Not assigned" devices still accept everything |
| 4. CrowPanel start and stop | `c1c8f237` | `fleet.start` and `fleet.stop`, with the Dial's replies |
| 5. Box: clear the picked game | `45a1f003` | `replace` accepts `{mac: slug}`. Box and Dial `fleet.py` are now identical |
| 6. Old parts after a re-send (Bug Review H9) | `08aa64d5` | Dial only: `games.rescan` removes that game's files that were not in this send. A send that fails before the rescan removes nothing |
| 7. Dial memory fix and rebuild | `5b82b13a` | Files copied from `fix-dial-mpy`, not merged, then every `.mpy` rebuilt |
| 8. Dial: stop a send at the first failure | `b8c04f38` | Same change as `2216c9f6`. A failed send blocks about 2 s, so a window of failures could trip the 15 s watchdog |
| 9. Feature list in `identity` | `9d4cfc6f` | Dial and Box, see "For Teacher App" |
| 10. Rebuild | `3eec095f` | Every `.mpy` again; `--check` passes |

On its own branch, `2216c9f6` was run on a Dial: the bench log shows longest heartbeat gaps of 6.2 to 6.7 s, against 14.8 to 15.9 s before (`hw-send-hang-1205`, send-hang `PROGRESS.md`). The combination on this branch has not been run.

New tests: `tools/devtests/test_crowpanel_fleet.py` (steps 2 to 4), 5 `replace` checks in the Box's `test_box_serve.py`, 5 re-send tests in the Dial's `test_game_upload.py`, `test_code_sender.py` (Dial), and one `identity` check per hub. The Dial's `test_fleet.py` also runs against the Box's `fleet.py`.

## Not done

- **Left out of step 7:** `Live_Page/Flasher/` (3 files), `ChatBroadcast/js/device/boxFirmwareInstaller.js`, `.github/workflows/mpy_check.yml`. Nothing on GitHub runs `--check` for this branch.
- **Old parts on the Box and CrowPanel:** the app writes their files directly, so the app must delete them. TeacherApp does for the Box since `364f457f`.
- **Left alone, by Jenn's decision:** two CrowPanel gaps. It ignores the `replace` dict, and it lists Splat-only games but cannot send their Splat part.
- **Already failing on design-2, not touched:** `test_dial_code_link.py`, `test_deploy_changed.py`, `game_menu_scan.py`.

## Questions for Jenn

None blocking. The `Live_Page/Flasher` and ChatBroadcast installer edits (in `5702e9f3`) are still open; recommend making them before anyone uses those installers with this firmware.

## Next

1. Hardware check on one Dial, then one Box: back up, flash, send a game, Start, Stop, re-send without its display part.
2. The Flasher and ChatBroadcast installer edits.

## Bring Chat_to_Tap_Doggle up to date

Merging this branch into it is a fast-forward: no conflicts, and it also brings in design-2's 73 commits. Do the hardware check and the installer edits first. Jenn's decision; nothing merged.

## Needs from others

- **Teacher App:** nothing open. Its installer edit and the Box's old-part removal are in `364f457f`.
- **Knowledge Sync, `midDecember-additions`:** each conflicts with this branch in one file, `bdial_server.py`. Keep this branch's version, then rebuild the `.mpy` files.

## Knowledge impact

- CrowPanel: the app can start and stop games. Its messages now reach only its own classroom and "Not assigned" devices.
- Box: sending a game can clear the game the teacher picked on each device, as on the Dial.
- Dial: re-sending a game replaces all of its parts.
- Dial and Box: modules are installed as `.mpy`. After editing a module `.py`, run `Bag3/Code/tools/build_mpy.py` and commit the result.

## For Teacher App

- **`identity.features`** (Dial and Box): a list of names. Without the field, assume the firmware has none of them. Ignore names you do not know. `identity` still also has `upload: 1` (Dial) and `fleet: 1` (Box).

| Name | Dial | Box | Meaning |
|---|---|---|---|
| `start_stop` | yes | yes | `fleet.start` and `fleet.stop` |
| `replace_map` | yes | yes | `fleet.distribute` accepts `replace` as `{mac: slug}` |
| `no_wand_games` | yes | yes | Lists and sends games that have no wand file |
| `resend_clean` | yes | no | `games.rescan` deletes the parts left out of a re-send. On the Box the app must delete them |

- **Box `fleet.distribute`:** `replace` may be a slug or `{mac: slug}`, as on the Dial.
- **Dial re-send:** send every current part, then `games.rescan {active}`. Files of that game left out of the send are then deleted. Reply unchanged.
- **CrowPanel `fleet.start {slug, macs}`** replies `{"type":"ok","id","cmd":"fleet.start","slug","total","acked":[macs]}`.
- **CrowPanel `fleet.stop {macs}`** replies `{"type":"ok","id","cmd":"fleet.stop","total","acked":[macs]}`.
- Errors for both: `no_macs`, `not_serving`; `fleet.start` also `unknown_slug` (no slug given).
- `acked` means the radio delivered the message. A device from another classroom can appear there and still ignore it, so compare `cls` in `status_report`.
- **CrowPanel `status_report`** adds `cls nk sh co r v` when the device sends them.
- `identity` still reports version 0.1.0.
- Sending, Start, Stop and Find for a device another hub has claimed: not built, by Jenn's decision.

## Splat Bar items (D6), listed only

- `_bar` role in both `code_sender.py` files, both servers' `STAGING_SUFFIXES`, `game_upload.py` `STAGED`, and the suffix lists `ed8c249c` adds.
- Fleet screens show kind `splat_bar`. The CrowPanel needs the same lists.

## Back up, flash and restore one Dial

Not run on hardware. The copy steps were checked against a simulated board. Run from `Bag3/Code/` with only that Dial's port, and close the app and any other program using it. If a command says the port is missing after a `reset`, wait 2 s and repeat it.

Get the branch:

```bash
git fetch origin claude/hub-firmware && git switch claude/hub-firmware && git pull --ff-only
```

```bash
PORT=/dev/cu.usbmodemXXXX
```

Once per computer (`deploy.py` checks the precompiled files with it):

```bash
python3 -m pip install --user mpy-cross==1.28.0.post2
```

Back up (use a new folder name each time):

```bash
python3 -m mpremote connect $PORT reset
```

```bash
python3 -m mpremote connect $PORT resume fs cp -r :/flash ~/dial_backup
```

Check free space. The copy needs about 80 KB free on `/flash`, because the old `.py` files are deleted only after it:

```bash
python3 -m mpremote connect $PORT resume df
```

Flash:

```bash
python3 tools/deploy.py $PORT --type dial --dry-run
```

```bash
python3 tools/deploy.py $PORT --type dial -y
```

Wait about 10 s, then check it. The `identity` line should include `"features"`; if it does not, the old firmware is still running:

```bash
python3 -c "import serial,sys; s=serial.Serial(sys.argv[1],115200,timeout=3); s.write(b'{\"cmd\":\"identify\",\"id\":1}\n'); [print(s.readline().decode('utf-8','replace').rstrip()) for _ in range(8)]" $PORT
```

Restore the old firmware (saved games are not touched):

```bash
python3 -m mpremote connect $PORT reset
```

```bash
python3 -m mpremote connect $PORT resume exec "import os
for n in os.listdir('/flash'):
    if n.endswith('.mpy'): os.remove('/flash/' + n)" + fs cp ~/dial_backup/*.* :/flash/
```

```bash
python3 -m mpremote connect $PORT reset
```

Record the MAC and commit in `DEVICE_VERSIONS.md` after a flash or a restore.

## Usage

Finished. Nothing left running.
