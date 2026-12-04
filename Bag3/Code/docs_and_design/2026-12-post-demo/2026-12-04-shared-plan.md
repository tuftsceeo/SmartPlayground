# Shared plan: cloud + local, unattended (2026-12-04, about 3 hours)

Two equal agents work in parallel and never message each other. Git is the only channel: each agent
owns its own branch, folder and status file, and reads the other's with `git fetch`.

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
| **Branch** | `post-demo` (integration) and `pd-*` sub-session branches | `hw-bench-1204` only |
| **Writes** | everything except the local folder | only `Bag3/Code/tools/devtests/hw_bench/` (new files) |
| **Status file** | `Bag3/Code/docs_and_design/2026-12-post-demo/STATUS-cloud.md` on `post-demo` | `Bag3/Code/tools/devtests/hw_bench/STATUS.md` on `hw-bench-1204` |
| **Hardware** | none | all USB devices |
| **Merges** | merges `pd-*` and, at the end, `hw-bench-1204` into `post-demo` | none |

- **Local may create new scripts in its own folder.** It never edits existing code, `DEVICE_VERSIONS.md`
  or `known_issues/`; findings go in its `REPORT.md`, and cloud folds them in later.
- **Status files** carry a time, the task in progress and each task as done / failed / skipped. Commit and
  push them at each task change.

## Local tasks (hardware agent), in order
- **H1 baseline:** for each device on USB, MAC and file hashes against `dbb274ea`.
- **H2 radio memory headroom:** the largest free block before and after the radio comes up, per device type.
- **H3 ESP-NOW loss and delay:** about 2 hours of messages between the devices; lost, late, resets.
- **H4 boot loop:** 50 resets per device; does every boot reach its main loop.
- **H5 (only if a spare, non-demo device is connected):** when `STATUS-cloud.md` marks C3 ready,
  copy the Find Me fix from `post-demo` to the spare device, and check that a running game survives Find Me. Then restore it to
  `dbb274ea` and hash-check it.
- **End:** reset every device, hash-check against `dbb274ea`, write `REPORT.md` (at most 20 lines), and set STATUS to done.

## Cloud tasks (sub-sessions, merged to `post-demo`)
- **C1 game tags, one source:** a sync script with `--check` over the Bag3 copies (wand `lib/game_tags.py`,
  remote, NFC Station, `commands.json`). It reports drift and doesn't rewrite device files.
- **C2 add an ingredient:** a `corn` icon via `sync_icons.py`, tortilla and elote examples in ChatBroadcast,
  and a send-check test for a new ingredient tag.
- **C3 Find Me must not stop a running game** (`known_issues/2026-11-18-stress-test-find-and-scan.md`).
  The fix is tested in the Simulator; `STATUS-cloud.md` says when it's ready for H5.
- **C4 `check_tags.mjs`** accepts the 8 notes of `nfc_sound`.
- **C5 merge `fix-remote-pages`** into `post-demo`.
- **C6 docs:** the Splat pairing note says first come, first served is the intended design.
- **Stretch:** a Box/Dial on a card screen refusing app scans (`2026-12-02-controller-card-mode-blocks-app.md`).
- **Held:** echobeat.

## Done when
- Both status files say done or list what failed.
- `post-demo` passes the off-device tests.
- The local `REPORT.md` has H1–H4 numbers and shows that every device hash-matches `dbb274ea`.
