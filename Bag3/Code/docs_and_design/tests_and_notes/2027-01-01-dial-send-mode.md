# Dial send mode: a backup send after a restart (Jan 1 2027)

**Status: built and tested off the device. Nothing has been run on a Dial yet**, so there are no restart or send times here. Branch `claude/dial-send-mode`, from `1c776cf5`.

How it works: "Backup send" in [the Dial's README](../../TeacherTools/BroadcastDial/README.md).

## When the backup is used
Just before a send, the Dial clears unused memory, then checks two things:

- **Python's largest free piece is at least 1,536 bytes.**
- **The radio's block is at least 20,000 bytes.** Whole, it reads 23,552 to 25,600. Used, 1,536 or less.

It also goes to the backup if the radio refuses during the send.

How well 1,536 separates the logged first sends that had the block whole:

| Result | Largest free piece | At this limit |
|---|---|---|
| Failed, 11 sends | 512 to 1,312 | all 11 go to the backup |
| Delivered, 3 sends | 1,024 to 1,040 | go to the backup without needing it |
| Delivered, all others | 1,712 or more | stay on the fast way |

The long send command is the other case: 2 sends had about 5,900 bytes free and still failed, because reading the command had used the block. The second check is for those.

Two limits to this: the logged readings were taken before the send command and the new check runs after it, so the number still has to be checked on the Dial. And the samples are small.

## Smallest Teacher App change (not made)
Branch `claude/teacher-app`. Without it, the rows turn to "Not connected. Check the cable." during the restart. By reading the code, they then fill in with the real results, because the Dial repeats them after it reconnects. Not tried.

1. `js/device/bboxDeviceLink.js`: add `dist_restart` to `FORWARDED_EVENTS`.
2. `js/distribute.js`: on `dist_restart`, mark the send as moving and show "Still sending".
3. `js/distribute.js`, `linkChanged`: while the send is moving, don't abort when the link goes down and don't scan when it comes back.
4. Clear the mark at `dist_done`, or abort as today if the Dial isn't back in 60 seconds.

`js/hubConnection.js` needs no change: `bye` already starts its restart handling.

## Worth knowing
- An icon display now counts as done only with all its icons. If it stops asking for 12 seconds it is reported as `icons missing`. That does not start the backup, which is only for memory and refusals.
- `code_sender.py` now differs from its copies in the Broadcast Box and `Experiments/EspnowModem/host`. `fleet.py` differs from the Box's.

## Checks run
- `tools/test_send_mode.py`, 29 tests: flag set, missing and damaged; power lost at each write; refusal after each send; cancel; timeout; failed upload; some devices done and some not.
- The existing Dial tests pass, except `tools/devtests/test_dial_code_link.py`. It already failed before this work, because it uses `CodeLink.arm`, removed in November.
- `tools/send_mode_bench.py`, the script for the Dial tests, has run only against a simulated Dial.

## Still to do on the hardware
Step 1 (record the Dial's files, time today's restart), then the restarts and 11 rounds of step 4, then put the files back. Nothing is installed before step 1 is done.
