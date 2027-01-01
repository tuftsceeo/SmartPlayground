# Dial send mode: a backup send after a restart (Jan 1 2027)

**Status: tested on the Dial, 21 rounds, both wands and the stand-in display. Every wand got every game. The display missed icons in 3 of the 9 rounds with the biggest game. The Dial went back to normal by itself every time. Its old files and games are back, and match the saved copy exactly.** Branch `claude/dial-send-mode`, from `1c776cf5`. Raw logs: [2027-01-01-dial-send-mode-logs](2027-01-01-dial-send-mode-logs/), with device addresses replaced by names.

**Main finding: the restart is not the exception.** The limit triggered in 21 of 21 first sends after an upload, so as built every such send restarts. With the limit off, the radio really refused in 9 of 12.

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

These were the old logs. The new rounds are below.

## Times (seconds)

| | Middle | Slowest | Count |
|---|---|---|---|
| Normal restart, old files: USB back | 3.6 | 3.6 | 10 |
| Normal restart, old files: first message | 5.3 | 5.5 | 10 |
| Normal restart, old files: `fleet.scan` works (asked from the start) | 6.0 | 6.2 | 5 |
| Restart into send mode: it answers and is sending | 3.3 | 3.6 | 24 |

In the first heartbeat, "up" was 9.0 to 9.2 s. Asking early did no harm.

What the teacher waits, send command to last device, and with the upload before it:

| Game | Way | Send: middle / slowest | With upload: middle / slowest | Rounds |
|---|---|---|---|---|
| Normal | backup, limit on | 11.0 / 12.6 | 18.5 / 20.2 | 3 |
| Normal, 1,716-character command | backup, limit on | 12.4 / 15.9 | 19.7 / 23.1 | 3 |
| Biggest | backup, limit on | 34.1 / 38.7 | 65.6 / 68.9 | 2 (round 4 left out: icons missing) |
| Normal | fast, limit off | 11.1 | 19.1 | 1 |
| Biggest | fast, limit off | 33.7 | 68.5 | 1 |
| Normal | backup after a refusal, limit off | 20.8 / 26.8 | 28.4 / 34.7 | 2 |
| Normal, 1,716-character command | backup after a refusal, limit off | 16.3 / 18.2 | 23.9 / 26.2 | 3 |
| Biggest | backup after a refusal, limit off | 35.9 / 38.9 | 69.0 / 71.1 | 2 |
| Biggest | forced backup | 63.3 / 69.6 | 93.8 / 101.1 | 3 |

After a backup send the Dial needs another 8.5 s (middle; 7.9 to 9.5) until it is back to normal. Sending, Start, Stop and Find work until that restart begins; cards, tags and the menus don't until it is over.

Correction: the "backup, limit on" row for the biggest game first said 29.5 / 38.7 from 3 rounds. That counted round 4, where the display did not get every icon. The other rows for the biggest game still count rounds 17 and 20, which also failed.

**Every round where all devices got the whole game, all ways together:**

| Game | Middle | Slowest | Rounds |
|---|---|---|---|
| Normal, short command | 11.9 | 26.8 | 6 |
| Normal, 1,716-character command | 14.6 | 18.2 | 6 |
| Biggest | 38.8 | 63.3 | 6 |

A backup that starts at once took about as long as the fast way. Waiting for a refusal first was slower. The fast way has only one round of each kind, so this is a hint, not proof. The upload time is the test script's; the app's may differ.

## Every round

| | Game | Limit | Largest free piece | Radio's block | Check that triggered | Way | Refusals | Wand 1 | Wand 2 | Display | Upload s | Send s | Total s | Pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | normal | on | 656 | 25,600 | piece | backup | 0 | yes 10.6 | yes 12.2 | yes 12.6 | 7.6 | 12.6 | 20.2 | yes |
| 2 | normal | on | 18,944 | 7,680 | block | backup | 0 | yes 8.3 | yes 10.0 | yes 11.0 | 6.8 | 11.0 | 17.8 | yes |
| 3 | normal | on | 576 | 25,600 | piece | backup | 0 | yes 8.2 | yes 10.6 | yes 10.9 | 7.6 | 10.9 | 18.5 | yes |
| 4 | big | on | 18,368 | 7,680 | block | backup | 0 | yes 11.5 | yes 14.6 | **icons missing** 27.2 | 32.6 | 27.2 | 59.8 | **no** |
| 5 | big | on | 720 | 25,600 | piece | backup | 0 | yes 9.6 | yes 12.2 | yes 29.4 | 32.7 | 29.5 | 62.2 | yes |
| 6 | big | on | 18,384 | 7,680 | block | backup | 0 | yes 10.0 | yes 12.5 | yes 38.7 | 30.2 | 38.7 | 68.9 | yes |
| 7 | long | on | 19,344 | 7,680 | block | backup | 0 | yes 10.0 | yes 11.1 | yes 12.4 | 7.3 | 12.4 | 19.7 | yes |
| 8 | long | on | 19,408 | 7,680 | block | backup | 0 | yes 8.0 | yes 10.4 | yes 11.5 | 6.4 | 11.5 | 17.9 | yes |
| 9 | long | on | 19,408 | 7,680 | block | backup | 0 | yes 8.4 | yes 10.8 | yes 15.9 | 7.2 | 15.9 | 23.1 | yes |
| 10 | normal | off | 640 | 25,600 | piece | backup | 1 | yes 14.5 | yes 16.9 | yes 26.8 | 7.9 | 26.8 | 34.7 | yes |
| 11 | normal | off | 18,144 | 7,680 | block | backup | 1 | yes 11.1 | yes 13.4 | yes 14.8 | 7.2 | 14.8 | 22.0 | yes |
| 12 | normal | off | 18,752 | 7,680 | block | fast | 0 | yes 5.3 | yes 8.1 | yes 11.1 | 8.0 | 11.1 | 19.1 | yes |
| 13 | long | off | 21,360 | 7,680 | block | backup | 1 | yes 10.9 | yes 13.3 | yes 13.3 | 6.9 | 13.3 | 20.2 | yes |
| 14 | long | off | 21,008 | 7,680 | block | backup | 1 | yes 11.9 | yes 14.9 | yes 16.3 | 7.6 | 16.3 | 23.9 | yes |
| 15 | long | off | 21,664 | 7,680 | block | backup | 1 | yes 12.7 | yes 14.7 | yes 18.2 | 8.0 | 18.2 | 26.2 | yes |
| 16 | big | off | 17,616 | 7,680 | block | backup | 1 | yes 14.8 | yes 15.9 | yes 38.9 | 32.2 | 38.9 | 71.1 | yes |
| 17 | big | off | 17,568 | 7,680 | block | backup | 1 | yes 13.5 | yes 16.3 | **icons missing** 32.9 | 33.9 | 32.9 | 66.8 | **no** |
| 18 | big | off | 17,568 | 7,680 | block | fast | 0 | yes 7.3 | yes 10.8 | yes 33.7 | 34.8 | 33.7 | 68.5 | yes |
| 19 | big | off, forced | 17,616 | 7,680 | block | backup | 1 | yes 13.4 | yes 16.7 | yes 43.6 | 30.6 | 43.6 | 74.2 | yes |
| 20 | big | off, forced | 17,568 | 7,680 | block | backup | 0 | yes 7.3 | yes 19.3 | **icons missing** 69.6 | 31.5 | 69.6 | 101.1 | **no** |
| 21 | big | off, forced | 736 | 25,600 | piece | backup | 1 | yes 16.7 | yes 18.8 | yes 63.3 | 30.5 | 63.3 | 93.8 | yes |

A block of 7,680 means the radio's block is used: that number is the largest piece of another, small memory area. Whole, it reads 25,600.

"Limit off": the check still ran and was logged, but the send went on. Device columns: got the whole game, and seconds after the send command. The block is read just before the check.

- Round 20 is the one that restarted partway: wand 1 was done, wand 2 and the display were partway. In rounds 19 and 21 the radio really refused before my forced stop, so they restarted for that.
- **In between, in round 20:** wand 2 stalled for about 7 s, gave up, was told again and got the whole game. The display lost the icon it was fetching, went on with the other 15, then fetched the game again.
- The 5 extra restarts into send mode, with a normal game and no upload before it, all delivered to every device.

## How the limit did
- **1,536 bytes in one piece** was the reason in 5 of 21 rounds, with 576 to 736 bytes free. Two of those had the limit off, and both were refused. But the check itself had just made Python use the block, so that does not prove the number.
- **The radio's block already used** was the reason in the other 16, with 17,568 bytes or more free in one piece. The 1,536-byte limit alone would have missed all of them. Ten of these had the limit off: 7 were refused, 2 went through, and one was stopped by me before any refusal.
- **So:** 9 of 12 triggers were needed, 2 were not, 1 is unknown.
- No first send after an upload was ever judged safe, so these rounds can't show whether the limit misses bad ones. The 5 sends without an upload had 3,568 bytes or more free and were judged safe; they were forced to restart right away, so they don't show it either.
- The upload still leaves the block used in most rounds, although `ccdf0d34` was made to give it back. These rounds had 4 games on the Dial, not the 3 in the earlier test, because I did not delete yours. In the earlier rounds with the biggest game the block was whole after the command in 6 of 6; here it was used in 7 of 9. Two causes are not separated: the fourth game, and **this build itself**, which loads more code in normal mode (`fleet.mpy` 3,005 to 4,290 bytes, `bdial_server.mpy` 13,541 to 14,165, and the test readings). So "21 of 21" may partly come from this change.

## Display: icons missing
In rounds 4, 17 and 20 the display's last fetch got exactly icons 01 to 03 and then asked for nothing more. The game's first message has room for exactly those 3 names. The display asked for the other 13 only once, and waited 0.8 s.

What the Dial's logs show in all three rounds:
- All 3 icons arrived whole. No refusal, no failed icon, no dropped transfer.
- The display then reported that it was running the new game, which it only does after the fetch has ended normally. So it did not crash partway.
- Any icon request that reached the Dial would have logged an `offer` line, and none follows icon 03. Without a lost list, about 39 requests in a row would have to be lost, against one lost question or answer.

So the lost list explains all three. It is an inference: the Dial does not log list requests and there is no display log, so the logs can't show whether the question or the answer was lost. In round 20 the display had fetched icons 02 to 16 in an earlier fetch, so it may have all 16.

**Fix (`c73f798c`, with the 10 s stop corrected in the next commit to that file; off-device tests only, not run on a display yet):** the display asks up to 3 times for each page of names, then goes over what is still missing up to 2 more times. It stops once 10 s pass with no answer from the Dial (the longest pause it recovered from in these rounds was 5.4 s), and prints `icons missing: ...`. The messages are the same as before, so it works with a Dial on the old files. Test: `Stations/IconDisplay/tests/test_icon_retry.py`, 15 cases, each against the new and the old Dial sender. The wand and the other copies of `espnow_code.py` are unchanged.

Twice the Dial's screen library printed `RuntimeError: schedule queue full`. The Dial went on. Not seen in the restarts on the old files.

## The Teacher App
**It reconnects by itself, by reading the code. Not tried.** `bye` sets the link to `rebooting`, and the browser's "port is back" event opens the port again (`hubConnection.js`, `tryAutoReconnect`). Only a visible tab does this; a hidden one waits until it is shown. `reconnect()` sends `identify` at once, and the app's listeners stay attached. The Dial answers and repeats every result. In 16 of 16 backup rounds (the forced ones left out) the Dial answered the first `identify` sent after USB came back. If that one is ever lost, a heartbeat can set the app to live without asking again, and the rows would stay at "Getting it".

Correction: an earlier version of this page said the rows would show "Not connected. Check the cable." That only happens if the link is given up as lost, not during a restart. The rows stay at "Getting it".

**"Still sending" is made, not live:** branch `claude/teacher-app-still-sending`, 3 lines in `js/device/bboxDeviceLink.js` and `js/distribute.js`. Checked against a pretend Dial only: `tools/still_sending_test.mjs`, and once on the real page in Chrome, which showed "Still sending…" and no error while the Dial was away. The app's Playwright tests were not run; they are for cloud sessions.

**If the app's tab is hidden during the restart** (from the code and the same test):
- The app does not reconnect until the teacher opens the tab again.
- Opened within 20 s: "Still sending…", then the results.
- Opened later: unfinished rows say "Failed", "Not connected. Check the cable.", even if the game arrived. If the Dial is still in send mode (up to 30 s after the send ends) the real results then replace that.
- If the Dial is already back to normal, the wrong "Failed" stays until the teacher presses Refresh. Refresh shows the list again, not the result of the send. Not fixed.

## Worth knowing
- An icon display now counts as done only with all its icons. If it stops asking for 12 seconds it is reported as `icons missing`. That does not start the backup, which is only for memory and refusals.
- `code_sender.py` now differs from its copies in the Broadcast Box and `Experiments/EspnowModem/host`. `fleet.py` differs from the Box's.

## Checks run
- `tools/test_send_mode.py`, 29 tests: flag set, missing and damaged; power lost at each write; refusal after each send; cancel; timeout; failed upload; some devices done and some not.
- The existing Dial tests pass, except `tools/devtests/test_dial_code_link.py`. It already failed before this work, because it uses `CodeLink.arm`, removed in November.
- `tools/send_mode_bench.py`, the script for the Dial tests, drove all the rounds. Its test build is this code plus a memory reading just before the check and two commands, `t.force` and `t.nolimit`.

## Left on the devices
- **Dial:** the files and games from before, checked by hash. `tiny_one` is active.
- **Wands:** one test game each (the biggest kind), `t_sm_21115`, in place of the older test game `t_fu_83049`. Their own games are untouched.
- **Display:** test games `t_sm_20938` and `t_sm_21115`, in place of `t_fu_82907` and `t_fu_83049`.
