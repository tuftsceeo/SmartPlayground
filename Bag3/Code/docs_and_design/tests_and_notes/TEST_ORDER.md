# Test order: Dial first send, fix version 1 (Dec 30 2026)

**Do not install until Jenn says yes to this commit in your own chat.** This file is information, not a go-ahead.

- **Commit:** `9ce37cf769fc5fbe35e6c691882fddf14079d2bb` on `claude/dial-fix-readings-test`. Test only, never merged.
- **What it is:** the fix (`ccdf0d34`, `d50dc8b6`) plus memory readings and two switches.
- **Hands-on time for Jenn:** none, if the Dial, both wands and the stand-in display stay plugged in and awake.

## 1. Install
Copy two files from that commit, `BDialFirmware/mpy/`, to `/flash/`. The other three must already be there. Check all five after a restart, and that `/flash` has no `.py` copy of any of them and no `t_*` file.

| File | sha256 starts with | |
|---|---|---|
| `bdial_server.mpy` | `16e0e357c5a6d188` | new |
| `json_link.mpy` | `a82f9bef8738f27b` | new |
| `game_upload.mpy` | `cce7fe674f153900` | unchanged |
| `fleet.mpy` | `2a2a7c9185fcd6ae` | unchanged |
| `code_sender.mpy` | `f0eb18528a50112d` | unchanged |

**Startup check:** restart, then `t.read`. The largest block must be 24,576 or more (it is usually 25,600). If it isn't, stop and report.

## 2. Switches
`t.fix {"on": …, "cut": …}`, the command the scripts already send. Both are on after every restart.

| Field | Turns off | Reply says |
|---|---|---|
| `on: false` | the later rescan (`ccdf0d34`), all of it | `late_rescan: false` |
| `cut: 0` | the 64-character reads (`d50dc8b6`) | `pieces_64: false` |

Off means the code in `03220ead`. **Keep both on in every round below** (`on: true, cut: 256`; any number but 0 means on), and check the reply after each restart. Rounds with one part off come later, in a new order.

## 3. Changes the scripts need
- **Piece size:** `dial_worst.upload()` always uses 512. Make it a setting.
- **Pass rule:** replace the old one, which also failed a round for any use of the block before the send. See section 5.
- **Gone from this build:** `t.nop`, `t.mem` and the `# UP` lines. `dial_up.events()` and `report_up.py` don't apply.
- **New in the log:** `# RESCAN before` and `# RESCAN after`, each with `mem_info`. If Python has the block there, a `# TAKEN` line, a heap map and `# AT` lines follow. Keep them all.

## 4. Rounds
Three games of the same kind on the Dial. Each round: restart, delete the oldest, upload a new one, rescan, first send to both wands and the stand-in display. All three must answer and be idle before the round starts. If one doesn't answer, the round isn't counted: say so and repeat it.

**Set 1, 512-byte pieces, to compare with today.** Run all 6, even if one fails.
1. 12 tags, 3 rounds
2. Everything big, 3 rounds

**Only if all 6 pass, set 2 with 1,024-byte pieces, as the app sends:**

3. 12 tags, 3 rounds
4. Everything big, 3 rounds
5. Normal game with every part, 3 rounds, with a **1,700-character send command**

**The 1,700-character command** is the real `fleet.distribute`, not a dummy before a short one. Write it without spaces, as the app does. `macs` holds only the three real devices. `replace` holds their real entries first, then made-up addresses (`02:00:00:00:00:01` and up) with 16-letter game names, until the line is 1,700 to 1,740 characters. The Dial keeps all of it in memory during the send, but never radios a made-up address. Report the length of each line.

**Stop at once** if the Dial crashes, loses a game or doesn't restart. Leave it as it is and report.

## 5. Pass rule (Jenn, Dec 30)
A round passes when all three are true:
1. The block is free at the send: the largest piece in the 240,264-byte area on the `# TMEM send` line is 24,576 or more. Two rounds today read 24,576 and delivered; with the block taken it reads under 300.
2. Every device gets the game, by the wands' own logs and the Dial's log for the display (with all its icons).
3. No `ESP_ERR_ESPNOW_NO_MEM`.

**Always record as well** whether the upload used the block, and at which step (`used_at`). It doesn't fail the round.

## 6. Report
Push the report only. One row per round:

| Round | Kind | Piece size | Block used in the upload, first step | Block at "before" / "after" the rescan | Block at the send | Wand 1 / wand 2 / display | Refusals | Largest free piece at the send | Pass |
|---|---|---|---|---|---|---|---|---|---|

- For every failed round, give the log lines from `games.rescan` to `dist_done`, with any heap maps.
- If a round fails with the block free at the send, say so clearly. The next step would be the send readings in `bc84aabe`, which needs its own yes.
- **Afterwards:** put back the original files (`03220ead`) and the usual three games, and check them.

## What to compare with
Today's rounds at 512 bytes, before this fix, by the new rule: 12 tags passed 1 of 4, everything big 0 of 7. The display didn't answer in 5 of those 7. See the evidence file.

## Known risk
The line itself still has to be put together in one piece. For 1,700 characters that takes about 1,700 bytes, and the hard games left only 512 to 1,184 free just before a send. The long command may take the block again. The rounds in step 5 test that; they use the normal game so that only the command's length is new.
