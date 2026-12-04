# Shared plan: cloud + local, unattended (2026-12-04, about 3 hours)

Two equal agents work in parallel and never message each other. Both push to one branch,
`12_3_fixes` (from `dbb274ea`). Git is the only channel: each agent owns its own folders and status
file, and reads the other's with `git fetch`.

## Ground rules
- **`demo-12-2` is frozen at `dbb274ea`** for tomorrow's demo. Nobody commits or merges to it.
- **No flashing demo devices.** Local scripts run from RAM (`mpremote run`); devices are reset and
  hash-checked against `dbb274ea` at the end.
- **A failure stops that task only.** Record it in your status file and move to the next task. No questions:
  the user is away.
- **Never claim hardware behaviour.** Write "the log shows".

## Who owns what (no shared files)
| | Cloud (oversight + sub-sessions) | Local (hardware agent) |
|---|---|---|
| **Branch** | `12_3_fixes`; sub-sessions work on `pd-*` and cloud merges them in | `12_3_fixes`, direct commits |
| **Writes** | everything except the local folder | only `Bag3/Code/tools/devtests/hw_bench/` (new files) |
| **Status file** | `Bag3/Code/docs_and_design/2026-12-post-demo/STATUS-cloud.md` | `Bag3/Code/tools/devtests/hw_bench/STATUS.md` |
| **Hardware** | none | all USB devices |
| **Merges** | merges `pd-*` into `12_3_fixes` | none |

- **Local may create new scripts in its own folder.** It never edits existing code, `DEVICE_VERSIONS.md`
  or `known_issues/`; findings go in its `REPORT.md`, and cloud folds them in later.
- **Pushing to the shared branch:** `git fetch`, `git rebase origin/12_3_fixes` (only your own
  unpushed commits move), then push. Never force-push. Because nobody writes the other's files, a
  rebase never conflicts; if one does, stop and record it.
- **Status files** carry a time, the task in progress and each task as done / failed / skipped. Commit and
  push them at each task change.

## Local tasks (hardware agent), in order
- **H1 baseline:** for each device on USB, MAC and file hashes against `dbb274ea`.
- **H2 radio memory headroom:** the largest free block before and after the radio comes up, per device type.
- **H3 ESP-NOW loss and delay:** about 2 hours of messages between the devices; lost, late, resets.
- **H4 boot loop:** 50 resets per device; does every boot reach its main loop.
- **H5 (only if a spare, non-demo device is connected):** when `STATUS-cloud.md` marks C3 ready,
  copy the Find Me fix from `12_3_fixes` to the spare device, and check that a running game survives Find Me. Then restore it to
  `dbb274ea` and hash-check it.
- **End:** reset every device, hash-check against `dbb274ea`, write `REPORT.md` (at most 20 lines), and set STATUS to done.

## Cloud tasks (sub-sessions, merged to `12_3_fixes`)
- **C1 game tags, one source:** a sync script with `--check` over the Bag3 copies (wand `lib/game_tags.py`,
  remote, NFC Station, `commands.json`). It reports drift and doesn't rewrite device files.
- **C2 add an ingredient:** a `corn` icon via `sync_icons.py`, tortilla and elote examples in ChatBroadcast,
  and a send-check test for a new ingredient tag.
- **C3 Find Me must not stop a running game** (`known_issues/2026-11-18-stress-test-find-and-scan.md`).
  The fix is tested in the Simulator; `STATUS-cloud.md` says when it's ready for H5.
- **C4 `check_tags.mjs`** accepts the 8 notes of `nfc_sound`.
- **C5 merge `fix-remote-pages`** into `12_3_fixes`.
- **C6 docs:** the Splat pairing note says first come, first served is the intended design.
- **Stretch:** a Box/Dial on a card screen refusing app scans (`2026-12-02-controller-card-mode-blocks-app.md`).
- **Held:** echobeat.

## Done when
- Both status files say done or list what failed.
- `12_3_fixes` passes the off-device tests.
- The local `REPORT.md` has H1–H4 numbers and shows that every device hash-matches `dbb274ea`.

## Decisions after the local review (2026-12-04)
- **End check:** each device is compared with its own H1 baseline, not `dbb274ea`. Expected differences are
  listed (Boxes and wands were flashed at `de3404fe`; wands carry a local `lib/hubtype.py`). Wand `.mpy`
  files are compared with `flash_bundle/wand_main.mpy`.
- **H2:** "before the radio" comes from the boot log only. The script reads the largest free block after
  boot. A radio start-up that fails is a finding, not retried.
- **Silent testing:** H3 sends one-to-one messages in a format the firmware ignores; no stop, send-code or
  Find Me. H5 sends at most 3 Find Me, to the spare only. A beep in the log during H4 stops H4.
- **Wands:** interrupted only after the 30 s boot countdown (`known_issues/2026-11-17-wand-ctrlc-boot-crash.md`).
- **H5 pass:** C3 prints one line, `findme: kept <game>`, when Find Me arrives during a game. Pass = that
  line appears and the log shows no `finddevice` start and no exit of the running game. Restore = the
  spare's own H1 backup; MAC and commit go in `REPORT.md`.
- **Devices:** the Broadcast Dial (3C:DC:75:EE:50:94, H3 peer, Find Me sender; not used in tomorrow's demo),
  one demo wand (A0:F2:62:85:81:D8), the spare wand B4:3A:45:8A:9F:84 for H5. The user confirms ports.
- **Time (about 3 h):** H3 cut to 75 min. Wand H4 runs on the spare during H3; Dial H4 is 20 resets;
  demo-wand H4 after H3. Order: H1, H2, H3 (+ spare H4), Dial H4, demo-wand H4, H5, end check.

## Addendum 2026-12-04 12:55 UTC: round 2 for the local agent (about 1 h)

Same ground rules. Write only `hw_bench/` (logs, NOTES, REPORT2.md, STATUS). The cloud agent folds results in.

- **H6 Dial on 12_3_fixes** (Dial 3C:DC:75:EE:50:94; not in tomorrow's demo, so it may be written).
  1. Back up the Dial's `/flash/bdial_server.py` to `hw_bench/logs/backup_dial/`.
  2. Copy only `TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py` from origin/12_3_fixes (C7 `card.exit`)
     per HARDWARE_PROTOCOL.md, then a plain reset. Record it in `hw_bench/` (cloud updates DEVICE_VERSIONS.md).
  3. **H2 again:** the same after-boot DRAM reading as H1/H2. Compare with 2236 B free / min 216 B. Pass = boots,
     heartbeats, no traceback; report the numbers whatever they are.
  4. **Card mode** (needs the user and ChatBroadcast in Chrome on 12_3_fixes): the user puts the Dial on a card
     screen (e.g. tag writing), then scans from the app. Pass = the log shows `card.exit` handled and the scan
     lists the Dial with no "press back" message. If the user is away, mark "not run (needs user)".
  5. **H4 again:** 20 resets. Pass = 20/20 reach the main loop.
  6. Leave the C7 file on the Dial (it's the branch's code); note it in STATUS.
- **H5b Find Me (optional, only if the user says a bench wand may be changed).** On ONE wand: back up its
  `/wand_main.mpy`, copy `Wand Module/flash_bundle/wand_main.mpy` from origin/12_3_fixes, reset, start a game,
  send Find Me from the Dial/app. Pass = the log shows `findme: kept <game>`, no `finddevice` start, no game exit.
  Then restore the backup, reset, and confirm the hash matches H1. Skip if no answer.
- **Don't:** flash wands without that answer, touch companions, or work the NFC Bad ACK / Dial stall notes.

### H7 teacher path, ChatBroadcast in Chrome to hardware (added 13:50 UTC; after H6, about 1 h)

Why: yesterday many generated games ran in the simulator, then the icon display (red X) or a Splat companion
failed at or just after game start. Those errors went only to the footer log, never back to the chat agent
(only a wand error gets "Fix in chat"). Goal: count how often this happens and whether hardware fails the same way.

- **Setup:** ChatBroadcast served locally from origin/12_3_fixes, driven with Claude in Chrome. The user picks the
  serial port when Chrome asks and enters the API key. Ports: Dial + one wand + either the Icon Display or one
  Splat companion with its Splat (the user says which; 3 ports).
- **Games (generate each from a plain teacher prompt, no code edits):** 2 wand+display, 2 wand+Splat, 1 Splat-only,
  1 display-only, 1 wand-only. Let each run in the practice window for 60 s and press/tap as a teacher would.
- **Per game, record in REPORT2.md:** the prompt; for each device in the practice window, ok or error, with the
  footer-log error line (`{"type":"error"...}`, `[FAIL] game load`, traceback last line) and seconds after start;
  whether the chat was told (it should not be, today); then Send to the Dial, start it on hardware, and record
  what the serial logs show per device for 60 s (same fields). Note any game where sim and hardware disagree.
- **Don't:** fix games by hand, ask the chat to fix them, or flash devices other than as H6 says.
- **Since 14:00 UTC** `12_3_fixes` includes the error pop-up for icon display and companion failures in the practice
  window. If you re-serve ChatBroadcast, record whether the pop-up shows for each failing game. For the first one only,
  take a screenshot and press "Send problem to chat" once, then record whether the chat got the device's error. Don't
  apply the fix it suggests.

### H8 put the demo devices back (added 14:20 UTC; after H7, before the user leaves)

- **List** the games on each device used in H6/H7 and compare with the H1 baseline. Report any games H7 added. Remove
  them only if the user says so.
- **Wand `B4:3A:45:8A:97:58`:** restore the H5b backup, reset, and confirm the hash matches H1.
- **Dial:** ask the user whether to keep the new `bdial_server.py` or restore the backup in `logs/backup_dial/`.
  Suggest keeping it only if the H6 tag-writing check and the 20 restarts passed.
- **Report** each device's final state (hashes against H1) in REPORT2.md. Cloud updates `DEVICE_VERSIONS.md`.

### Issue handoff, 14:30-15:30 UTC (user's instruction)

The cloud agent owns fixes for anything the hardware tests find in this hour. The local agent does **not** fix code.
- **Write each issue** in `Bag3/Code/tools/devtests/hw_bench/ISSUES.md`, one block per issue: a number, the time (UTC),
  the device (name + MAC), the game or step, what the log shows (excerpt, or the log file path), what the user saw (only
  if they said so), and whether it blocks a demo piece. Commit and push right away.
- **Cloud checks** `ISSUES.md` about every 15 minutes. For each issue it answers in `STATUS-cloud.md` under "Issue
  replies" with the issue number and: fix commit on `12_3_fixes`, the exact files to copy to which device, and what to
  re-test. It may also answer "known issue, no fix (note link)" or "after the demo".
- **The local agent then** copies only the files named, re-tests as written, and records the result in `ISSUES.md`.
- **Fixes stay small.** Demo devices change only if the user agrees.

