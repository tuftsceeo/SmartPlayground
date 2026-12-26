# Knowledge Sync: status note

- **STATE: waiting** for Jenn's answers and for the held tracks.
- **Branch:** `claude/knowledge-sync`, from design-2 `16d69238`, plus the two approved merges: midDecember-additions `f1b5fbbc`, upbeat-hopper `8331ee9f`. Neither had moved.
- **Not tested:** real chat replies (no API key used) and hardware.
- This session created the branch on GitHub (Dec 24, 23:47 UTC, at `16d69238`) and made every push to it.

## Done

- Both merges; the two conflicts were in `policy.md` and `troubleshooting.md`.
- Review v2: every row rechecked, with status and fix location in two new columns.
- Knowledge and send-check fixes, except held rows. The two false sentences ("Hold a card on the device to write it", "On the teacher hub, choose Share") are gone from the knowledge.
- `js/upload.js`: when a second device's file was never written, the message now says so and no longer blames the message type.
- Every Python snippet in the knowledge runs as a test: `ChatBroadcast/tools/knowledge_snippets_test.mjs`. On the old text four snippets were broken: two in `game_patterns.md`, one in `devices/wand.md`, one in `devices/icon_display.md`.
- `knowledge/PENDING.md`, and `tools/pending_test.mjs`, which fails if that file reaches the prompt or CoderKit. I made it leak both ways; it failed both times.
- 11 folder notes, `tools/check_folder_notes.py`, one section in `Bag3/AGENTS.md`.
- **Dec 25:** fixed the findings of Bug Review's `KNOWLEDGE_SYNC_REVIEW.md` (`claude/bug-review` `d5bc93b0`), K1 to K12:
  - K12: `js/upload.js` again refuses a wand game marked as a display game. With the wand's arguments, a display file may not import `leds` or `game_tags`. `codebreakers.py` still passes.
  - K1: a display game that crashes right after a send can leave the display dark or stuck until it is switched off and on. Corrected in `icon_display.md`; new row in `troubleshooting.md`.
  - K2 to K11: corrected in the text. K4 differs from the review: it suggested 9 pixels per message, but the worst case that fits 250 bytes is 8, or 7 with a class label, so the text says 7. Worked out, not measured.
  - Not proven, so not changed: whether `random.shuffle`, `sample` and `choices` exist on the wand.
- CoderKit rebuilt. Its page had lost all its colors, because `app.css` now imports `tokens.css`; the build script now includes that file.

## Rows (counts from v2)

| | Findings | Signals |
|---|---|---|
| Closed by this branch | 80 | 14 |
| Closed by upbeat-hopper | 12 | 2 |
| No change needed | 4 | 11 |
| HELD: Splat driver (SC-01 to SC-15, MG-13, AP-20, AP-22, TB-22) | 19 | 0 |
| HELD: Teacher App stage 1 (DS-17, SG-09) | 1 | 1 |
| HELD: no-wand send check on hardware (GO-05, GO-06, GO-07, FR-01, FR-03) | 5 | 0 |
| Not built yet (DS-05) | 1 | 0 |
| Need the app (FR-04, FR-08, AP-03, AP-09, AP-10, AP-12, AP-21) | 7 | 0 |
| Belong to someone else (AP-17, TB-24) | 2 | 0 |
| Jenn decides (GO-02) | 1 | 0 |
| **Total** | **132** | **28** |

Some closed rows also need code. The knowledge now describes what the code does today; the code fix is below.

## Next, when unblocked

1. Splat driver cleared or rejected: the 19 held rows, and refuse mute commands and made-up note names.
2. Teacher App stage 1: DS-17, SG-09, connect/Start/Stop/Find text, then the ChatBroadcast folder note (it also points to `Live_Page/WebApp2/`).
3. Hub Firmware: folder notes for `BroadcastDial/`, `BroadcastBox/` and `CrowPanel5_Display/`.
4. After any knowledge change: rebuild CoderKit (`npm install && node tools/build_skill.mjs` in `CoderKit/`).

## Questions for Jenn

1. **GO-02: should another generated game's Play tag end the running game?** Today it does not; the child taps `stop` first, and the knowledge says so. *Recommendation:* yes, in wand and display firmware, next time they are changed. Built-in game tags already work that way.
2. **May generated games use held Splat notes?** Left allowed. *Recommendation:* decide with the driver. Until then, prefer notes that stop by themselves: Bug Review S3 found that a note stop can be lost.
3. **Is `EmulatedTagDial/` replaced by the Dial?** Skipped. *Recommendation:* call it an experiment and leave it out; it needs an extra tag chip that the Dial does not have.
4. **How does a Splat companion join a class now that Splat tags are retired?** The knowledge no longer says how. *Recommendation:* decide it with the Splat bar, and until then do not promise class-only games with Splats.
5. **Who owns `js/splat/`?** *Recommendation:* Teacher App, once the driver is decided.

## Needs from others

Smallest change for each. Paths from `Bag3/Code/`; `CB/` is `ChatBroadcast/`.

**Teacher App**
- `CB/index.html:668-670`: `#sent-banner` still says "Hold a card on the device to write it". No code shows it, so delete it.
- AP-05, `CB/js/app.js:3032` `gameCheckProblems()`: run every send check before Send, not only the Splat ones.
- FR-04, `CB/js/chat.js:281`: add `displays` to `SETTINGS_LIMITS`; use it at `CB/js/app.js:159` and `3234`.
- FR-06, `CB/js/app.js:4284`: `briefSummary` ignores the new `splats` and `displays` lines.
- DS-03, `CB/js/ledicons/iconLibrary.js:252`: also report `read_icon(` with anything but a quoted name.
- AP-03, `CB/js/gameName.js:32`: add the wand library names and `echobeat`, `movemixer`, `colorsays`, `picturemoves`.
- AP-10, `CB/js/app.js:4247`: the cut-off retry should ask for every unfinished file. AP-21, `CB/js/app.js:2559`: pass the example's settings to the preview.
- K8, `CB/js/gameTags.js:48` `topLevelAssignment()`: skip comments. The wand template no longer triggers this, but a generated game with a comment on its `COMMANDS` line still puts false tags on the teacher's list.
- K9, optional: a send check that refuses a built-in game's name as a game's own tag.
- FR-08: one Splat starter idea in `CB/js/starterIdeas.js`. AP-12: starter prompt text in `CB/js/examples.js`. AP-09: one sentence, `CB/REPLY_HANDLING.md:61`.

**Whoever owns `js/splat/` (HELD: Splat driver)**
- Mute commands: `splats.link.soundOff()` and `splats.link.allTasksOff()` pass every check. Smallest fix: `companionGameProblems` in `CB/js/splat/splatGameCheck.js` refuses `.link`, `soundOff` and `allTasksOff`.
- Made-up note names: a quoted one, such as `note("H9")`, is refused when the teacher sends (`CB/js/app.js:3535`), but not by `js/upload.js` or the earlier game check. One held in a variable passes everything. Smallest fix: call `unknownSplatActionsIn` for the Splat file at `CB/js/upload.js:147` (mine) and `CB/js/app.js:3038`. A name in a variable cannot be checked before sending.
- This is also Bug Review S7.

**Wand firmware, no owner**
- WA-15, `Wand Module/main.py:264-266, 810-819`: after a pull, refresh `ALL_COMMANDS` and `reader.commands`. The comment says the wand resets after a pull; it no longer does.
- WA-14: switch the motor pin off when a game ends.

**Icon display firmware, no owner**
- **K1, `Stations/IconDisplay/main.py:709-716` `main()`:** wrap the launch of a just-sent game in `try/except`, as `Wand Module/main.py:1157-1160` does. Without it, a game that crashes right after a send stops the display until it is switched off and on.
- MG-03, `Stations/IconDisplay/lib/espnow_manager.py:135`: add `self.enow.config(rxbuf=4096)`, as the wand does.

**Simulator, no owner**
- DS-04, `Simulator/py/icon_host.py:317`: calls every display game with three arguments, so a display game that reads tags fails in the practice window.

**Hub Firmware**
- TB-24: the `fleet.py` copies differ. "Label Splat" on the Box writes retired tags (list below).

## Splat tags

79 files still mention them. Every file, line and owner: [knowledge-sync-splat-tags.md](knowledge-sync-splat-tags.md). Nothing was removed.

## Merge conflicts, how resolved

| Where | Resolution |
|---|---|
| `policy.md`, "Send to…" | design-2's "teacher hub" wording; hopper's facts (Choose devices sends the game out; the Code tag is written from the hub's menu) and its "Starting a game on each device" point. Left out "taps its Splat sticker" |
| `troubleshooting.md`, writing tags | hopper's facts in design-2's wording; both false sentences removed |
| `troubleshooting.md`, wand table | hopper's red X, bars and green check rows |
| `troubleshooting.md`, hub table | hopper's "No Game to Serve" and radio-off rows; design-2's "Sending 2/5" row |

Files Git merged by itself (`icon_display.md`, `platform.md`, `game_patterns.md`): every corrected fact survived.

## Future conflicts (trial merges, nothing kept)

| Branch | File | What to do |
|---|---|---|
| `claude/splat-library-cleanup`, and `claude/splat-control-bar` on top of it | `CoderKit/artifact/coderkit.js`, `CoderKit/skill/kit/coderkit.js`, `CoderKit/skill.zip` | Built files: take either side, rebuild |
| same | `Simulator/js/panels/splats.js` | Not from this branch: design-2 already conflicts there |
| same | `js/upload.js`, `js/prompt/buildRequest.js`, `full-files.json`, `priming.md` | Git merges them; reread the first two, rebuild the others |
| `claude/hub-firmware` (`03220ead`, Dec 25) | `TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py` | Both sides changed it; here the change is `ed8c249c`, which came with midDecember-additions. Hub Firmware should resolve it, then rebuild its `.mpy` files |
| `claude/teacher-app` (`1335daaa`, Dec 25) | none | Its copies of the knowledge and send checks are refreshed with its `tools/copy_knowledge.py` after this merges. Teacher App's app code will meet the changes in `js/upload.js` (`altSignature`, one message) and `buildRequest.js` (two brief lines) |

`devices/splat.md` does not conflict: this branch did not touch it.

## Folder notes

- Run: `python3 Bag3/Code/tools/check_folder_notes.py`. It fails on a missing path, a folder with no note and no reason, a note over 15 lines, or a knowledge file no note lists. It then runs the five copy checks and reports drift (`--strict` fails on it).
- `--commit SHA` shows what the notes flag for a past commit; `--changed` does the same for uncommitted work.
- Not written yet: ChatBroadcast, BroadcastBox, BroadcastDial, CrowPanel5_Display. The script prints them as NOT DONE. Six knowledge files are waiting for the ChatBroadcast note, so the script does not fail on them.
- `SplatCompanions/` has a note, though `claude/splat-library-cleanup` edits that folder. Every path in it also exists there.

Three past changes that left the knowledge out of date. None touched a knowledge file:

| Commit | Change | What the notes would have flagged | Row it caused |
|---|---|---|---|
| `a28a8436` | Icon display: new idle and tap pictures | `icon_display.md`, `troubleshooting.md` | TB-19 |
| `bfd8f907` | Icon display: station mode | `icon_display.md`, `js/upload.js` | DS-13, DS-14 |
| `e179fb0c` | Splat companion starts with no Splat | `devices/splat.md`, `splatGameCheck.js` | SC-01 |

One miss: `ed8c249c` (sending games with no wand) flags nothing, because the Box and Dial notes are not written yet.

## Tests

After the merges, before any change: 40 checks, 5 failed. After the changes: 42 checks (two new), the same 5 failed, nothing new.

**Correction (Dec 25):** this note first said those five failed "with the same output". That was wrong for `chatbroadcast_flow.mjs`: it had one more failing step, "wand file is REJECTED as an icon file", caused by this branch (K12). I had compared only the end of each log. After the K12 fix the full logs match, except the wording of that one refusal, which now says the file looks like a wand game.

Failed before I changed anything:
- `Simulator/tools/sync_sources.py` (`cooking.py`, `game_tags.py`)
- `tools/check_game_tags.py` (extra tags)
- `tools/devtests/icon_panel.mjs` (missing file)
- `tools/devtests/chatbroadcast_flow.mjs` and `tools/devtests/role_state.mjs`: not in the task's list; I ran that folder too

## Usage

All work that is not held is finished. Nothing is running.
