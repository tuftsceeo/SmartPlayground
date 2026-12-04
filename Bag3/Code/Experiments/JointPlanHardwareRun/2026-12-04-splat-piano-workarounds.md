# Splat Piano: workarounds and fixes outside the teacher path (2026-12-04)

Everything here is something a teacher could not do, or a change made outside the
chat-to-hub-to-device path, to get Splat Piano working. Each entry says what was done, why,
and whether it is still in place.

## Root cause found (not fixed)

- **`machine.unique_id()` is the same on every B4:3A:45:80 companion.** On both companions on
  ports 101 and 1101 it returned the same 6 bytes, `b'b43a45fffe80'`. That is the MAC's first three
  bytes `B4:3A:45`, then `FF:FE`, then `80`, so the board-specific bytes after `80` are missing.
  The fix belongs in `unique_id` (firmware). Not fixed here.

## Workarounds and out-of-path changes

1. **Leader ID taken from the MAC instead of `unique_id()`** (workaround for the root cause).
   - File: `ChatBroadcast/knowledge/game_patterns.md`, "One decider among several". The pattern
     now uses `network.WLAN(network.STA_IF).config("mac")[-3:]`.
   - Revert this once `unique_id` is fixed.
2. **Waiting spin clears all LEDs first** (your request).
   - File: `SplatCompanions/lib/splat_api.py` `waiting()` / `_spin_step`: the first step calls
     `allLEDsOff` instead of clearing only the inner ring.
   - `tests/test_companion.py` was updated to match. Deployment to the companions is in the log below.
3. **Debug game copied onto two companions with mpremote** (diagnosis only).
   - Ports 101 and 1101; it never ran a game session. The original `/games/splat_piano.py` is
     restored on both.
4. **Debug game sent through ChatBroadcast** (out of scope; you stopped it).
   - It was loaded into the editor by script and sent to S-80C020 and SPLAT1. Both pushes failed.
   - "Splat Piano Debug" is still on the teacher hub.
5. **ChatBroadcast knowledge reloaded in the page** so the fix in entry 1 applies without reloading
   the page and losing the Dial link. Details are in the log below.

## Log of steps

(appended as the run continues)
- Copied the fixed `lib/splat_api.py` (LED fix) to the companions on ports 101 and 1101 only, using
  mpremote reset, then `resume fs cp`, then reset. No compiled `.mpy` copy shadows it. The other 5
  companions still run the old `splat_api.py`: ChatBroadcast cannot update firmware libraries.
- Reloaded ChatBroadcast's knowledge files in the page by calling `chat.js` `loadKnowledgeBase()`
  by script. Before the reload, `game_patterns.md` did not have the MAC pattern; after it, it did.
  ChatBroadcast reads these files only at page load, and a reload would drop the Dial's WebSerial link.
- Discarded the unsaved "Splat Piano Debug" editor copy with New game. It stays on the teacher hub.
- Regenerated Splat Piano from the original teacher prompt. The new Splat file sets its key with
  `KEYS[network.WLAN(network.STA_IF).config("mac")[-1] % 7]` and has no leader. It does not use
  `unique_id`. Because 8 Splats share 7 notes, at least one pair must share a note. Predicted from
  the IDs: 80CC1C and 861C8C would both be red C; 80AA10 and 8FE6D4 would both be yellow E.
- Sent the game with "Replace existing game", which a teacher could also do. 6 of 6 were Ready and
  "Started on 6 of 6": AD965C, 80C020, 8033A4, 8FE628, SPLAT1 (80CC1C) and 861C8C. 80AA10 is
  under Not assigned, and 8FE6D4 was not listed.
- You reported: two Splats red, and one each green, blue, orange and cyan. That matches the MAC
  prediction: the two reds are expected to be 80CC1C and 861C8C. You also reported two Splats that
  did not get the game, one of them plugged into the laptop. ChatBroadcast listed 80AA10 under Not
  assigned and did not list 8FE6D4.
- Correction, as you reported: the two Splats not playing are PINK RED BLUE (S-80CC1C, SPLAT1) and
  BLUE RED GREEN (S-80AA10). S-80CC1C is one of the two that got the LED fix by mpremote, and it is
  plugged into the laptop. ChatBroadcast still showed it Ready and "Started".
  The second red is S-861C8C, which you reported is not plugged in.
- You reported the outer ring: the green (8033A4) and red (861C8C) Splats show their note colour on
  the outer ring. The blue (8FE628), orange (AD965C) and cyan (80C020) Splats still show leftover
  ID colours there. 80C020 is one of the two with the LED fix, so the fix does not clear the outer
  ring for this game. Note: the new game calls `pad.waiting(color)`, then `pad.color(color)` on a press.
- Port map, from the board's MAC: 101 = S-80C020, 1101 = S-80CC1C, 3101 = Broadcast Box (you reported).
- The 15 s passive capture on 101 and 1101 printed nothing.
- `mpremote resume exec` on 101 (80C020) read its MAC and `/games`, and stopped its game (my out-of-path step).
- `mpremote resume exec` on 1101 (80CC1C): `/games/splat_piano.py` is the new game (1366 bytes), so
  the send reached it but the start did not run it.
- Reset 80CC1C with mpremote (out of path). The boot log shows "Splat: first Splat found by name
  (no pairing kept)", "SplatHub: unit 0 -> AB:42:00:00:64:2A", then waiting for start_game.
- Pressed "Start on 6" again in ChatBroadcast (teacher path). The 1101 log shows a game_start for splat_piano.
- You reported that pink-red-blue (80CC1C) is now taking Splats from other companions: three Splats
  show its colour pattern. My reset is the likely trigger, because it had no pairing kept and took
  the first Splat it found by name. Not confirmed.
- 80C020 (port 101) was never reset after my `exec`, so it is still stopped at the REPL. You reported
  it looks off. The second "Start on 6" could not reach it.
- You reported that Splats pair first come, first served, so a companion reset is safe.
- Reset 80C020 (port 101) with mpremote (out of path). The boot log shows it linked to Splat
  AB:42:00:00:5E:9F and waiting for start_game.
- Pressed "Start on 6" again in ChatBroadcast (teacher path).
- You reported that two Splats went to sleep because pairing took too long after the resets.

## Firmware gap found (not fixed): a companion that loses its Splat stays in the game

- You reported two companions and two Splats now unpaired, with the companions not picking the
  Splats up while the game runs.
- `SplatCompanions/main.py:242-250` already refuses to start a game that declares `SPLATS_LOCAL`
  when no Splat is connected. Splat Piano declares `SPLATS_LOCAL = 1`, so a companion that was
  unpaired at Start would refuse.
- The gap is during the game: neither `main.py` nor `lib/splat_api.py` reconnects or ends the game
  when the link drops. A companion whose Splat sleeps mid-game keeps running with no Splat, and it
  only searches again after the game ends.
- Workaround (teacher can do it): stop the game with the Dial's stop tag. The companions go back to
  idle and search, and you press Start once the Splats are paired.
- Scope from here, as you set it: I only take notes. Firmware fixes are out of scope for me.

## Code changes left uncommitted for review (not pushed)

These are in the working tree on demo-12-2 only, for the other agent to review and commit or revert:

- `Bag3/Code/SplatCompanions/lib/splat_api.py`: the waiting spin's first step calls `allLEDsOff()`
  (entry 2). It is also copied to 80C020 (port 101) and 80CC1C (port 1101), but not to the other 6 companions.
- `Bag3/Code/SplatCompanions/tests/test_companion.py`: updated to match. The companion tests pass.
- `Bag3/Code/ChatBroadcast/knowledge/game_patterns.md`: the MAC-for-ID workaround (entry 1). Revert it
  once `unique_id` is fixed.
- Update: commit 85acd28b, from the other agent, adds `espnow_manager.get_unique_id()` (the radio address) and
  changes `game_patterns.md` to use it. My MAC workaround in that file conflicted, so I dropped it and
  kept 85acd28b's version. The workaround is still in `git stash` (autostash). The `splat_api.py` and
  `test_companion.py` LED changes stay uncommitted.
