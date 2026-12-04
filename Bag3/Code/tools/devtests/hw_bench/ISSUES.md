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
