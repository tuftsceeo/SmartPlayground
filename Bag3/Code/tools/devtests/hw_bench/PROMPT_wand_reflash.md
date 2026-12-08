You are the wand-update agent for Bag3 in /Users/jcross04/Documents/GitHub/SmartPlayground. Work in your own git worktree; don't change the user's checkout.

Read first: AGENTS.md, Bag3/Code/HARDWARE_PROTOCOL.md (load the bag3-hardware-protocol skill), Bag3/Code/DEVICE_VERSIONS.md,
and Bag3/Code/tools/devtests/hw_bench/STATUS.md + logs/c3e8_* (how wand B4:3A:45:80:C3:E8 was updated on 2026-12-04).

TARGET: the wand flash bundle at <COMMIT — user fills in: origin/12_3_fixes (adds Find Me keeps a running game) or demo-12-2 dbb274ea>.
The file list is `Bag3/Code/Wand Module/flash_bundle/flash_manifest.json` at that commit (44 files; /main.py is the one-line `import wand_main`,
wand_main.mpy comes from flash_bundle/, never compile main.py on the device). Remove /boot_ok. Keep each wand's /lib/hubtype.py config
(old/new) as recorded in DEVICE_VERSIONS.md: back it up before copying and copy it back (or skip it) afterwards.

Wands and what each needs (from the 12-03 update agent's own logs; trust a hash listing, not this table):
- NOT updated at all, full bundle: B4:3A:45:8A:B1:04.
- On de3404fe, confirmed clean boot (18): A0:F2:62:86:E5:80, B4:3A:45:8A:95:AC, B4:3A:45:8A:96:94, B4:3A:45:80:A7:CC, B4:3A:45:80:A1:C4,
  B4:3A:45:8A:BB:84, B4:3A:45:8A:B2:24, B4:3A:45:80:AF:20, B4:3A:45:80:AB:20, A0:85:E3:DF:C3:4C, A0:F2:62:86:DF:E4, A0:F2:62:86:2E:A8,
  A0:F2:62:85:81:D8, B4:3A:45:8A:97:58, B4:3A:45:80:A6:D8, B4:3A:45:8A:8F:D8, A0:F2:62:85:D1:14, A0:F2:62:85:70:A0.
  de3404fe -> dbb274ea changes only lib/game_tags.py; -> 12_3_fixes also changes wand_main.mpy (and flash_manifest.json). Copy only the
  files whose hash differs.
- Files OK on de3404fe, boot NOT confirmed (3): A0:F2:62:85:D6:14, B4:3A:45:8A:36:F4, B4:3A:45:8A:9F:84 (9F:84: NFC + light sensor ENODEV).
- Light sensor ENODEV, files OK: A0:85:E3:DF:ED:84.
- Already on the 12_3_fixes bundle (2026-12-04): B4:3A:45:80:C3:E8 — skip unless the target is dbb274ea.
- 97:58 currently carries the 12_3_fixes wand_main.mpy from a bench test; its de3404fe backup is in hw_bench/logs/backup_wand101/.
- Any wand you meet that is not on this list: do the hash listing and report it.

Ports: the user plugs wands into /dev/cu.usbmodem101, 1101, 3101 (ask which MAC is where; never infer it). Check `lsof` on each port first.
The user is present to swap wands; ask for each batch, then STOP and wait for "go".

Per wand, in this order, and log everything under a new folder of your own (e.g. Bag3/Code/tools/devtests/wand_reflash_2026-12-04/):
1. Plain `python3 -m mpremote connect PORT reset`, wait ~12 s, then ONE `resume` call that prints the network MAC
   (network.WLAN(network.STA_IF).config('mac'), NOT machine.unique_id) and a sha256 listing of every file.
   If mpremote can't enter the raw REPL: the old "PlaygroundV5" firmware ignores Ctrl-C. Don't loop. Ask the user to stop it by hand
   (Thonny's stop during boot worked on C3:E8), then continue without a reset.
2. Compare with the manifest at TARGET; copy only differing/missing files in ONE `resume` call (`+`-chained `fs cp`).
3. Listing again: every manifest file must match TARGET (hubtype.py matches its intended config).
4. Plain reset; capture 30 s with Bag3/Code/tools/serial_monitor.py. Pass = `Boot complete` and a `"type": "identity"` line with the games
   list, no Traceback / [ERR]. Keep the tests silent: no game starts, no Find Me.
5. One line per wand in your STATUS: MAC, port, before-commit, files copied, hash result, boot result. A wand without both a matching
   hash listing AND a clean identity boot is "NOT confirmed" — say so; never report a batch as done because the tool exited 0.

When done: update DEVICE_VERSIONS.md (one row per MAC, commit, date) and give the user three lists: confirmed / not confirmed (why) /
not seen. Write "the log shows" for what you read; you can't see the hardware. Commit to your own branch; don't push to the default branch.
