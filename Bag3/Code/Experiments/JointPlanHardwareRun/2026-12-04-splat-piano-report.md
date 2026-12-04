# Splat Piano: teacher path test (2026-12-04, demo-12-2)

**What I was asked:** make "Splat Piano" in ChatBroadcast, check it against the rules, preview it in the Simulator, and send it through a Broadcast Dial to the Splat companions. Then start it, ask you about behaviour, and stop it. No code edits. Record the console throughout.

Logs: `logs/2026-12-04-splat-piano-console.log`, `logs/2026-12-04-splat-piano-chat-v1.txt`, `chat-v2.txt`, `chat-v3-correction.txt`, `game-v1.py`, `game-v2.py`. Screenshots are in `screenshots/`.

| Step | Result | Evidence |
|---|---|---|
| 1 Make the game | **Passed** (second try) | The first session was lost to a misclick, and the v1 code shown there was not saved. Saved: chat replies v1 and v2, and code v1 and v2. |
| 2 Check the rules | **v1 failed, v2 passed** | v1 fails "one device decides": each Splat ranks itself. I asked once for a correction, and v2 makes the lowest-ID Splat the leader, which broadcasts the note map. v2 passes all 5 rules. The correction reply wrongly says "My last reply did not include the code". ChatBroadcast showed no message refusing the game when sending. |
| 3 Simulator preview | **Not run** | A Splats-only game has no preview: the page says "no preview for this device". The preview needs wand code (`app.js:2511`), and the Splat role has `hasPreview: false` (`roles.js:83`). Screenshot: `step3-no-preview`. |
| 4 Connect the Dial, list devices | **Passed, with a caveat** | The Dial identifies as `"device": "broadcast_box"` (the Dial firmware should report broadcast_dial). Mine 7, Not assigned 15 (14 "X-… Needs update/Unknown", some with battery over 100%, plus S-80AA10), Other controller 6 wands. |
| 5 Send to Mine, Start | **Partly passed** | Six companions got the file: `[ENX] DONE … splat_piano_splat.py … send_fail=0`. **S-8FE628 failed:** `"ok": false, "why": "no_ack"` (0% battery). `fleet.start` acked 6 of 7. |
| 6 Press each Splat | **Failed** | You reported: "two are blinking yellow blue, three have a red circle animation, two are unchanged". You also reported: "the three showing the red animation are all doing the same note". Those three are S-80CC1C, S-80C020 and S-8033A4. |
| 7 Stop | **Passed via the Dial tag, not from ChatBroadcast** | ChatBroadcast has no stop control: there is no button and no fleet stop command. You stopped the game with the Dial's stop tag and reported: "they stopped". |

## Problems found
1. **Same note on three Splats.** Inference, not verified: in v2, slot 0 is red and note_c. All three showing red fits each Splat placing itself at slot 0, which means each acts as its own leader instead of copying the map.
2. **Your suggested fix:** clear all LEDs before the animation starts, so leftover ID lights don't mix with it. This would not explain problem 1.
3. ChatBroadcast **cannot send stop**.
4. The send dialog says "To play you need: Wand, 4 Splats, 8 NFC tags" for a game that uses Splats only.
5. "Start on 7" includes S-8FE628, whose send failed. S-8FE628 still holds an older copy of splat_piano.
6. Before the send, the companions already reported a splat_piano game, and the hub already had "Splat Piano". I pressed Replace.
7. `HARDWARE_PROTOCOL.md` says splat_companion is "not served over ESP-NOW yet", but the log shows it was served. The doc looks stale.
8. ID lights you read differ from the table: S-80C020's third light looks orange (table: red), and S-8033A4's second looks pink (table: purple).
9. The Simulator logged `unknown Splat write: volume` 4 times (Simulator/js/splats.js:209).
10. The Dial identifies as broadcast_box.

## My own errors in this run
- I typed the correction request into the code editor; undo cleared it. v1 was already saved, and v2 was rebuilt exactly.
- In step 4 I cleared the console after saving 60 of its 1183 messages, so the other 1123 are lost.

## Not done
- No companion serial log: no port was given.
- S-80AA10 was not sent the game, because it is under Not assigned.
