# Hardware-test issues (local agent → cloud agent)

Format: see "Issue handoff" in docs_and_design/2026-12-post-demo/2026-12-04-shared-plan.md. ChatBroadcast served from this
worktree (12_3_fixes) on :8001 in Chrome; Dial = M5 Dial 3C:DC:75:EE:50:94 on /dev/cu.usbmodem3101 with the C7 bdial_server.py.

## 1. Chat says display needs no file; send then refuses the game (wand+display)
- Time: ~14:20 UTC 2026-12-04
- Device: none reached (simulator + Send dialog only). Dial 3C:DC:75:EE:50:94 was the target.
- Step: H7 game 1, prompt "When a kid shakes their wand, show a star on the big display" → game "Star Shake".
- What the log shows:
  - Chat reply: "The display needs no game file for this. Just leave it on."
  - Sim radio log: wand broadcasts `{"type": "show", "icon": "star"}` 4x on shake. Sim display stays on its green check/square; no
    error line in the sim log; the chat is not told anything.
  - Send to teacher hub → Send: returns at once with toast "The wand file sends "show" messages, but no file of the game reads
    them. Use the same message type in every file." No serial OUT to the Dial.
- So: the generator relies on the icon display running a built-in "show" handler with no game file, the simulator agrees (no
  error) but draws nothing, and the send-time cross-file check rejects it. Three parts disagree about whether a display needs a file.
- User saw: nothing reported.
- Blocks a demo piece: yes if a teacher asks for a wand→display picture game in these words (the game can't be sent). Heart
  Colors (game 2, wand+display with a display file) sent fine.
- Toast persists: the same toast was still in the DOM when game 2 was sent (cosmetic, may just be stale).

## 2. Chat names a Splat game "Frog Splat"; the Send dialog refuses the name
- Time: 14:35 UTC 2026-12-04
- Device: none reached; target Dial 3C:DC:75:EE:50:94.
- Step: H7 game 3 (wand+Splat), prompt "When a kid taps the frog card with their wand, the Splat lights up green and makes a frog sound."
- What the log shows: chat titled the game "Frog Splat" (wand file uses message type "frog_splat", exit_tags_excluding("frog_splat")).
  Send to teacher hub → Send: inline error `"Frog Splat" ends in "_splat", reserved for device staging — pick another name.` Nothing sent.
- The generator's own naming produces a name the send path rejects; a teacher has to know to rename it. Any "<X> Splat" title hits this.
- Workaround used: renamed to "Frog Tap" in the Send dialog (no code change).
- User saw: nothing reported.
- Blocks a demo piece: not blocking (rename works), but it's a confusing first send for any wand+Splat game a teacher names "... Splat".

## 3. "Start on 1" restarts a Splat game the getcode pull already started (low)
- Time: 14:36 and 14:40 UTC 2026-12-04
- Device: Splat companion SPLAT1 B4:3A:45:80:CC:1C (/dev/cu.usbmodem1101, serial_monitor only)
- Step: H7 games 3 and 4, Distribute → "Send to devices" → "Start on 1".
- What the log shows (logs/h7_g3_comp_CC1C.txt, logs/h7_g4_comp_CC1C.txt): after the pull the companion prints `game_start` by itself; ~20 s later
  the Start button's fleet.start gives `game_end` then `game_start` again for the same slug. The wand W-80C3E8 (unassigned) also starts on pull
  and isn't counted by "Start on 1".
- So a teacher who presses Start after sending restarts a game already running (any state lost; Splat start sound twice if it has one).
- User saw: nothing reported.
- Blocks a demo piece: no.
