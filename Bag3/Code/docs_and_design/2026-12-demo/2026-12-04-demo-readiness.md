# Demo readiness check (2026-12-04, for the 2026-12-05 demo)

A read-only review of the device records, the open known issues, and the code on the frozen demo
branch (`demo-12-2` at `dbb274ea`) and the working branch (`12_3_fixes`). No code was changed.

## Demo pieces and what stands behind each

| Piece | Devices | Code status | Hardware status (from records) | Known risks |
|---|---|---|---|---|
| Splat Piano (start/stop from the paper remote) | Paper remote, 8 companions + Splats | Companions run the 250 ms-note `splat_piano.py`, the same file as `demo-12-2` (hash `789076f8…`) | You reported Splat Piano looks good. All 8 companions are recorded in `DEVICE_VERSIONS.md` | Splat sleep and pairing order (below) |
| Melody | Wands | Unchanged since the freeze | Wands on `de3404fe`; 50/50 and 49/50 clean restarts on the bench | Opens with a slightly different colour than the menu lists (cosmetic) |
| NFC Bell Choir | Wands, `note_c_high` tag | Unchanged | As above | `check_tags.mjs` flags `note_c_high`; known, the game is unaffected |
| Cooking | Wands, ingredient tags | Unchanged | As above | Opens with no start shape (cosmetic) |
| Corn recipe in ChatBroadcast | Laptop + Chrome, a controller (Dial or Box), wands | The ready-made "Cooking + Corn" example exists only on `12_3_fixes`. It runs on the wand alone, so the demo Icon Display doesn't need the new `corn` icon | Browser test passes: corn, and corn + butter + cheese, match; corn + egg doesn't | See "Decisions" |
| Freeze Dance | Wands | Unchanged | As above | Opens without its start icon pair (cosmetic) |

## Open known issues that could show up tomorrow, with the workaround

- **Splats go to sleep after about 2 minutes with no radio traffic** (`known_issues/2026-12-04-splat-pairing-and-sleep.md`).
  - **Workaround:** wake the Splats shortly before Splat Piano.
  - If a companion shows "Waiting: Splat link", restart it while a free Splat is awake. That fixed it on the bench.
- **Pairing is first come, first served** (same note). A companion takes whichever free Splat answers first, so a Splat can end up with a different companion than yesterday. This is by design.
- **Companion ID colours can clash** (`2026-12-03-companion-id-code-collisions.md`). Two companions may show the same colour code. Cosmetic.
- **A wand can fail its NFC check at start-up, about 1 start in 50** (`2026-12-04-wand-nfc-bad-ack-at-boot.md`). It restarts itself within seconds; wait for it.
- **A wand can crash if a laptop sends Ctrl-C while it boots** (`2026-11-17-wand-ctrlc-boot-crash.md`). Don't connect wands to a laptop during the demo.
- **Sending from ChatBroadcast while the Dial or Box is on a tag-writing screen fails** (`2026-12-02-controller-card-mode-blocks-app.md`). Press back on the controller first. The working-branch app tries to do this itself, but only with the Dial's new file.
- **The Dial can stall sending just after its on-screen keyboard is used** (`2026-11-14-dial-keyboard-send-stall.md`). It hasn't been reproduced, and its memory after boot is nearly full. Avoid the keyboard before sending; if a send stalls, restart the Dial.
- **The CrowPanel's touch stops working after a software reset** (`2026-10-28-crowpanel5-display.md`). Unplug it and plug it back in instead.
- **The direct USB wand send in ChatBroadcast is hidden** (`2026-12-03-chatbroadcast-direct-wand-send.md`). Send through the Dial or Box.

Notes checked and not relevant to the demo: the Splat host wand notes (companions replaced the host wand), Live_Page paths,
the PN5180 capsule, the CrowPanel teacher-tool screen designs, the game ideas backlog, and the Box USB port notes.

## Device state drift from today's bench tests

Today's hardware tests changed some demo devices. Each must be put back, or deliberately kept, before the demo:

- **Dial `3C:DC:75:EE:50:94`:** now runs the working-branch `bdial_server.py`, which adds a way for the app to take
  the Dial off its tag-writing screen. Its memory after boot is unchanged (2228 vs 2236 bytes free). The backup is in
  `hw_bench/logs/backup_dial/`.
- **Wand `B4:3A:45:8A:97:58`:** has the working-branch wand file for the Find Me test (Find Me no longer stops a
  running game). The plan restores the backup afterwards.
- **Teacher-path test:** generated games are sent to a wand, the Dial, and an Icon Display or companion. They may
  take game slots on demo devices.

## Wand update check (added 14:23 UTC)

The bench found that wand `B4:3A:45:80:C3:E8` had **never been updated**, although the wand update was reported
complete. It's fixed now (`DEVICE_VERSIONS.md`). Other demo wands may be in the same state.
- **Cheap check before the demo:** turn on every demo wand, and scan from ChatBroadcast through the Dial. A wand on old
  firmware shows as **"Needs update"** and can't be claimed.
- `hw_bench/PROMPT_update_agent_questions.md` holds questions for the agent that did the update, so you can find which wands it really updated.
- The two bench wands carry an older `lib/game_tags.py`. The only difference is the `splat_piano` tag, which the demo
  doesn't use (Splat Piano starts from the remote).

**Dial tag-writing exit:** passed on hardware at 14:13 UTC (`hw_bench/STATUS.md`).

## Decisions (recorded at pack-up, 2026-12-04 ~10:55 local / 15:55 UTC)
1. **ChatBroadcast: serve `12_3_fixes`.** You reported the Cooking + Corn test "worked" on 12/4 with Dial `50:94` and a wand
   (full report on the local Mac as `REPORT2_final.md`, not pushed). Not confirmed: whether that run came after the last
   app merges (reload unlock `fcbf54ce`, send check `6a65f3e1`, both ~10:05 local). If not, run the 5-step check below once.
2. **Dial `3C:DC:75:EE:50:94`: keep the working-branch `bdial_server.py`** and use this Dial for the corn recipe. Tag-writing
   exit passed; 16/20 restarts clean, the 4 misses blamed on the host reset tool (hw_bench, not re-checked). Its test games
   stay (extra list entries only). The second Dial is not recorded; don't use it.
3. **Wands: no update tonight.** 20 are on `de3404fe`. Set aside:
   - `97:58` (still on the working-branch test file; backup in `hw_bench/logs/backup_wand101/`);
   - `36:F4` (NFC not found), `ED:84` (light sensor not found), `9F:84` (NFC and light sensor not found);
   - `80:C3:E8` only if its game list lacks a demo game (test games replaced some slots).
4. **Icon Displays:** the v2 display `A0:F2:62:FF:FE:86` now has the breathing idle and tap feedback (`1aff836d`); the
   log shows a clean boot, but nobody has seen it on screen. Use the other display unless the morning glance looks right.
5. **Companions:** none has the claim-blink change; it stays on the bench.

## Morning checklist (2026-12-05)
1. **Charge** wands, companions, Splats, both remotes, Dial `50:94`.
2. **Scan** every demo wand from ChatBroadcast through the Dial: any "Needs update" wand is set aside (see "Wand update check").
3. **Quick test** if decision 1 is unconfirmed: unlock, connect the Dial, send Cooking + Corn, distribute to one wand, tap corn,
   then corn + butter + cheese. Any failure: serve `demo-12-2` and generate the corn recipe live.
4. **Wake** the Splats shortly before Splat Piano.
5. **Glance** at the v2 display: slow fade while idle; a ring, then a flash, when a known tag is tapped.

## After the demo
Hardware issues #2 (Frog Splat name; its sub-session waits for your OK), #3, #6, #7, #8/#9 (NFC Bad ACK at boot), the
`BATTERY_EMPTY` label on wand `8F:D8`, the Splat cap of 8, echobeat, and restoring wand `97:58`. Replies in
`docs_and_design/2026-12-post-demo/STATUS-cloud.md`.
