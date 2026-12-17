# Joint plan: classroom claim, simple game start, Splat companions (Bag3)

Status: **approved by the user 2026-12-02.** Lives on staging branch `joint-claim-splat`.
Wire details: [2026-12-joint/message-format.md](2026-12-joint/message-format.md).
Supersedes `2026-12-01-group-play-plan.md` (A) and `2026-11-30-splat-companions-plan.md` (B).

## Context
Testing on 11-18 (8 controllers, more than 15 devices) showed three problems:
1. **Teachers could not identify devices for sending code.**
   - The radio device list gave 12, then 2, then 5 devices.
   - Find Me ended children's games.
   - Names were per browser.
2. **Lobbies confused children and teachers.** The leader is chosen by join order, and a button
   press starts the game.
3. **The Splat host model confused users.** One wand holds four Splats. Users expected one
   add-on per Splat, as in Bag2.

Outcome:
- Each device is assigned to a classroom controller by an NFC tap.
- Status checks don't disturb games and return every device.
- Find Me resumes the game afterwards.
- Games start from a card with no lobby.
- Each Splat has its own companion that stores and runs games.

## Rules for every session
- **Smallest diffs that work.** No change just to make a change. Reuse existing functions.
- **Backwards compatible with Bag3 wands already in use.** Every new message field and type is
  additive; old firmware ignores what it doesn't know. **No over-the-air firmware updates:** new
  firmware reaches devices only by USB through the Flasher.
- **No assumptions about physical parts or physical changes.** Ask the oversight session, which
  asks the user.
- **Children's actions are tag-based and deterministic.** Buttons and motion never cause
  irreversible state changes.
- **Memory rule:** nothing may be imported or allocated ahead of the radio. New modules are loaded
  lazily, after the radio is up.
- **Verify against code, not docs.** Docs and known-issue notes may be stale.
- **No hardware until the final phase.** Prove each change off-device (see Testing).

## Decisions (user, 2026-12-01/02)
| Topic | Decision |
|---|---|
| Classroom claim | Each controller (Dial, Box, CrowPanel) gets its own claim tag, written by the controller. Tapping it is the **only** way to change a device's controller. One controller at a time. |
| Controller ID | The existing `HOST_ID`: 4 hex digits from the controller's chip address. |
| Device ID | Type letter (W wand, D display, S Splat companion, X unknown) + last 6 address digits. A nickname, shape and colour can be set from the app (claimed devices only) and are saved on the device. No stickers, no number cards. |
| Status check | Stays harmless to games. Adds config fields to the reply. Fixes the 11-18 reply timing. |
| Find Me | Only for devices assigned to this controller, or unassigned ones. Afterwards the device **relaunches the interrupted game from its start**. Devices assigned to another controller are listed but cannot be found or edited. |
| Message scope | Unlabelled and heard by everyone by default. Classroom-only: code send/download, controller start, set-config, Find Me, and messages of games that opt in. The game's author in ChatBroadcast chooses "everyone nearby" or "our class only". |
| Old devices | Accept all unlabelled messages. The app shows "needs update"; the device shows nothing. |
| Game start | Start card: starts the game if installed, otherwise an error screen. Or a controller start command. Or the end of a download. |
| Lobby, Splat host, wand-to-Splat Bluetooth pairing | Deleted from the repo. Wands already flashed keep their files. |
| Multiplayer model | Events + role cards (the Freeze Dance pattern). A game that needs N players shows one waiting screen to every member. |
| Splats | One companion per Splat; it stores and runs games. A claimed wand tapping the Splat's sticker (`splat-<Splat Bluetooth address>`, unchanged) gives the companion that wand's classroom and joins it to the wand's running game. A controller can also start a game on it. |
| Companion tree | Move `Experiments/MiniSplatCompanion/` to `SplatCompanions/`, after S2 confirms it meets the plan-B goals that still apply. |
| M5Paper Remote | Out of scope; stays send-to-all. **Later:** status updates, new tag lists, maybe controller IDs. |
| Emulated Tag Dial tap, card reader/writer | Unchanged. |

## Design (all additive)

### 1. Claim tag
- **Text:** `claim@<HOST_ID>`, parsed by the existing `nfc_reader.split_prefixed()`.
- **Controllers:** add the host-specific `claim@<HOST_ID>` to the existing utility-tag list, so the
  teacher writes it from the controller's own Utility menu. No app change.
  - Dial: `UTILITY_TAGS` / `_groups` in `BDialFirmware/bdial_server.py`.
  - Box: the same in `BBoxFirmware/bbox_server.py`.
- **Devices:** the idle loop reads `claim@…`, saves it, and shows a check and success beep.
  - Reuse the `battery` utility branch (`Wand Module/main.py`, near the "UTILITY" comment).
  - Add `"claim"` to the reader prefix set beside `getcode` (`BROADCAST` in `main.py`).
- Old firmware ignores the text.

### 2. Device settings file `/device.json`
- **Contents:** `{"cls": HOST_ID, "nk": nickname, "sh": shape name, "co": colour name}`. Missing
  file = unassigned, default ID.
- **New small module `device_cfg.py`**, one copy each in the wand, display and companion trees.
  Imported after the radio. Writes use temp file + rename, like `lib/pairing.py`.
- **Set by:** the claim tag (`cls` only), or a `set_config` message.
  - `set_config` is sent one-to-one by the claiming controller.
  - It is applied only if the message's `cls` equals the stored `cls`.
  - Handled in `check_broadcast()` (idle) and `_StartGameCapture.poll()` (in game), where
    `set_role` and `code_push` are handled today.
- A new claim keeps the nickname, shape and colour; the new controller can edit them.

### 3. Status reply: harmless to games, reliable
- **New fields via the existing `enow.status_extra` hook** (wand `main.py`, IconDisplay
  `main.py`):
  - `cls`, `nk`, `sh`, `co`
  - `r`: the running game slug
  - `v`: firmware version
- **Timing fixes in `espnow_manager.py`:**
  - (a) `_schedule_status_reply` keeps a reply that is already pending instead of restarting it.
  - (b) The slot uses more than the last address byte, which is always a multiple of 4 (e.g.
    `((b[-1] >> 2) ^ b[-2]) % N_SLOTS`), plus a small random jitter.
- **Dial/Box:** `fleet.on_msg` forwards the new keys (extend its `("role", "g")` loop).
- **Budget:** keep the reply under 240 bytes; check with the longest `g` list.

### 4. Classroom label `cls` on messages
- **Key name:** `"cls"`, a reserved key. Not `"c"`, which games may use.
- **Rule in `espnow_manager.poll()` (new firmware):** drop a dict message whose `cls` is present,
  the device is claimed, and the two differ. Unassigned devices accept everything. Messages
  without `cls` pass, as today.
- **Controllers add `cls: HOST_ID` to:**
  - `code_push`
  - `find_device`
  - `set_config`
  - controller `start_game`
- **Classroom-only games:** a game file declares `CLASS_ONLY = True`.
  - `main.py` sets `enow.class_only` while it runs.
  - `broadcast()` then adds the device's `cls` to the game's dict messages.
  - Old firmware ignores the constant and plays room-wide.

### 5. Find Me
- **In `_run_games`** (wand `main.py`; IconDisplay `main.py`):
  - when the pending switch is `finddevice`, remember the interrupted game and relaunch it when
    `finddevice` ends;
  - `finddevice.py` ignores further `finddevice` starts while it runs (the Dial sends 3 copies).
- **What `finddevice.py` shows:**
  - If set: the nickname letter by letter in its colour, then its shape.
  - Otherwise: the last 6 address digits shown one at a time in one of 12 colours. The colour comes
    from several address bytes (e.g. `(b[-3] + b[-2] + (b[-1] >> 2)) % 12`); the last byte alone
    gives only 3 colours.
  - It reuses `leds.SHAPE_0..9` and `SHAPE_A..Z` and the `leds.py` palette. The beep stays.
- **Companion:** it flashes its ID colour and plays a Splat sound.

### 6. Game start
- **Installed game:** unchanged (`is_game(cmd)` dispatch).
- **Game not installed:** `NfcReader` keeps the decoded text (`last_text`). If it is a valid slug
  (`is_valid_slug`) that isn't installed, the idle loop shows the load-failure display and plays
  the error beep.
- **Controller start:** new `fleet.start {macs, slug}` on Dial/Box. It reuses
  `send_start_game(mac, name)` with `cls`, one-to-one, to the chosen devices in "Mine".
- **After a download:** unchanged.

### 7. Delete the lobby, Splat host and wand pairing (Wand Module)
- **Delete:**
  - `lib/lobby_game.py`, `splat_host.py`, `splatpair.py`, `pairing.py`, `ble_splat.py`,
    `splat_hub.py`, `splat_link.py`, and `pwire.py` if nothing else imports it
  - `games/host_*.py`, `colorpads.py`, `simonstomp.py`
- **Edit:**
  - `main.py`: the `_enter_lobby` / `_splat_limits` / `_splats_local` / pairing paths and the
    `splathost` / `player` / `unpair` tags.
  - `game_tags.py`: drop `unpair` and `host_patternstomp`.
  - `game_slots.py`: `BUILTIN`.
- **Keep a short refusal:** a pulled game that declares `SPLAT_HOST`, `SPLATS_MIN`,
  `PLAYERS_MIN` or `SPLATS_LOCAL` gets `_game_load_failed()`, not a crash.
- **Keep** `lib/splat_api.py`: it is the source for `sync_splat_actions.py`.
- **Rebuild** `flash_bundle/` with `tools/build_wand_bundle.py`.

### 8. Splat companion
- **Check first, then move.** S2 checks `Experiments/MiniSplatCompanion/` against the plan-B
  goals that still apply:
  - one Splat per companion;
  - Splat address pinned in `/splat_mac.txt`, falling back to the first Splat found;
  - onboard antenna (`EXTERNAL_ANTENNA = False`, GPIO14 = 0);
  - radio prewarm before any other import;
  - battery gauge and status lights;
  - `lib/` copies match `Wand Module/lib/` except as listed;
  - an off-device test with a fake radio and fake Splat.
  Superseded plan-B goals (relay-only, `sc_*` messages, 3-colour identity) are not required. S2
  reports the gaps to oversight. After oversight's OK: git move to `Bag3/Code/SplatCompanions/`.
- **Add:**
  - `device_cfg.py`
  - status fields
  - `cls` filter (its `espnow_manager.py` copy)
  - Find Me
  - `splat_join` handling
- **Wand side:** reading a `splat-<addr>` sticker no longer pairs.
  - **Idle:** the existing "SPLAT CARD" branch in `main.py`.
  - **In game:** a 3-line hook in `NfcReader.read_command` (`lib/nfc_reader.py`, where splat cards
    are already returned): module-level `on_splat`, set by `main.py` while a game runs.
  - Both broadcast `{"type": "splat_join", "s": addr, "name": running slug or null, "cls": wand
    cls}` 3 times.
- **Companion holding that Splat:**
  - sets its `cls` to the wand's;
  - if `name` is set and installed, starts it;
  - if `name` is set and not installed, shows an error flash.
- **Splat game code:** the game's own `splat` file (a ChatBroadcast device type, like the icon
  display file), sent to companions from "Mine".
- **Flasher:** add a Splat Companion entry (`Live_Page/Flasher/js/devices.js`, `manifests/`).
  The Flasher is canonical in `Live_Page/`.

### 9. ChatBroadcast device list
- **Three headings by reported `cls`:**
  - **Mine:** send, find, edit, start.
  - **Not assigned:** send, find.
  - **Other controller:** view only, with the note "Tap this controller to claim".
    *Changed 2026-12-17 (user):* code can be sent to these after a warning that they might be
    in another classroom; `fleet.distribute` `unlabelled` sends their `code_push` without
    `cls`. Find, edit, start and stop stay Mine only; the claim does not change.
- **Rows:**
  - Label = letter + last 6 digits (`deviceLabel`), or the nickname.
  - Kind letters: add S and X.
  - Expand a row for details: installed and running games, version, controller.
  - "Needs update" when `v` is missing or old.
- **Edit pop-up (Mine only):** nickname, shape, colour → new `fleet.set` → `set_config`.
- **Scans:** merge results; Rescan doesn't clear the list; show partial counts.
- **Retire** per-browser nicknames (`distribute.js` localStorage).
- **Teacher text:** under 5 words per step.

## Sessions: four workers plus oversight
| Session | Owns (exclusive) | Starts |
|---|---|---|
| **S1 Wand + Icon Display** | `Wand Module/`, `Stations/IconDisplay/`, `tools/devtests/`, `tools/build_wand_bundle.py` output | Now |
| **S2 Splat companion** | `Experiments/MiniSplatCompanion/` → `SplatCompanions/` | Now |
| **S3 Controllers + device list + Flasher** | `TeacherTools/BroadcastDial/BDialFirmware/`, `BroadcastBox/BBoxFirmware/`, `ChatBroadcast/js/distribute.js` + device-link files + their tests, `Live_Page/Flasher/` | Now |
| **S4 Game generation + Simulator** | `ChatBroadcast/knowledge/`, `js/splat/*`, `js/prompt/*`, `Simulator/`, `CoderKit/` rebuild | After S1 phase 2 and S2 phase 1 merge into staging |
| **Oversight (this session)** | Plan, message-format note, known-issue notes, reviews, merges into staging, final sign-off, Live_Page re-promotion | Throughout |

**Shared file rule:**
- S1 owns the wand's `espnow_manager.py`. S2 copies S1's radio changes into its own copy after S1
  posts them, and says so.
- Message fields and types come only from the message-format note. Changes to the note go through
  oversight.

### How oversight runs the sessions
- **Starting them:** each session is created with `create_session` from staging, with its brief
  as the first message, its own branch as the outcome branch, and a tag `joint-plan`. Model and
  effort are inherited; they are not overridden unless the user asks.
- **Monitoring them:** `get_session` and `list_events` for status; `send_message` from oversight
  for steering and answers. An hourly scheduled check covers all sessions.
- **Reporting channel (changed 2026-12-02):** sessions do **not** call `send_message`; in a worker
  session it waits on a permission approval nobody can give. They write reports and questions
  under `## For oversight` at the top of their progress file, commit, push, and keep working. If
  fully blocked, they end the turn with the question. They never wait for the user.
- **Their limits:** they run in cloud containers with no USB, so they cannot touch hardware. That
  fits the no-hardware-until-the-end rule. Questions only the user can answer come to oversight,
  which batches them for the user.

## Branches
- **Integration:** `Chat_to_Tap_Doggle`. Unchanged until the end.
- **Staging:** `joint-claim-splat`, created from `Chat_to_Tap_Doggle`. Holds the plan and the
  message-format note. Oversight merges reviewed session work here.
- **Session branches** (from staging):
  - `joint-s1-wand-display`
  - `joint-s2-splat-companion`
  - `joint-s3-controllers-app`
  - `joint-s4-gen-sim`
- **Flow:**
  1. A session pushes to its own branch.
  2. Oversight reviews and merges it into staging.
  3. The user does hardware testing on staging.
  4. Oversight signs off and merges staging into `Chat_to_Tap_Doggle`. No pull request unless the
     user asks.
- **Rebasing:** sessions merge staging into their branch when oversight says it has moved. No
  force-push.

## Testing
- **Off-device, during development (all sessions):**
  - `python -m py_compile` on every changed `.py`;
  - devtests with `tools/devtests/wandsim.py` (fake radio with drop, duplicate and lost ACK);
  - companion tests with a fake radio and fake Splat;
  - `node` tests in `ChatBroadcast/tools/*_test.mjs`;
  - the Simulator tests;
  - the sync `--check` tools;
  - Playwright for ChatBroadcast screens.
  A session runs these on its own cadence and never waits for hardware.
- **Required off-device proofs:**
  - status replies from 17 devices with 2–8 pollers at 1–3 s gaps all arrive (compare with
    `docs_and_design/2026-11-18-multi-controller-bench/`);
  - `cls` filter cases: claimed, unassigned, other controller, unlabelled;
  - `set_config` refused unless `cls` matches;
  - Find Me relaunches the interrupted game and ignores repeat copies;
  - a lobby-declaring game is refused cleanly;
  - import order: nothing new loads before the radio;
  - `splat_join` reaches only the companion holding that Splat;
  - an old-firmware wand image (unchanged flash) still downloads, plays and answers status in the
    fake-radio test.
- **Hardware, final phase only, with the user (after noon PST at the earliest).** Run plan, split
  between the user and a local agent with 3 USB ports: `2026-12-joint/hardware-run-plan.md`. Flash through
  the Flasher, following `HARDWARE_PROTOCOL.md`. The run:
  - two controllers, each with its claim tag;
  - wands claimed to each, with a rescan while a game runs;
  - Find Me on own, unassigned and other devices;
  - a `CLASS_ONLY` game in two classes side by side;
  - a wand tapping a Splat sticker mid-game;
  - an unflashed old wand in the room.
  The user reports what devices did. Oversight signs off after that.

## Phases
| Phase | Work | Who | Parallel? |
|---|---|---|---|
| 0 | Create staging; commit the plan + message-format note; superseded notes on A/B; start S1–S3 | Oversight | first |
| 1 | §1–§6, `splat_join` send | S1 | with S2, S3 |
| 1 | §8 check → move → §2–§5, `splat_join` receive | S2 | with S1, S3 |
| 1 | §1 controller side, §3 forwarding, §4 `cls` on sends, `fleet.set` / `fleet.start`, §9 | S3 | with S1, S2 |
| 2 | §7 deletions + refusal + bundle rebuild | S1 | after S1 phase 1 merges |
| 2 | Flasher companion entry | S3 | after S2 phase 1 merges |
| 3 | Knowledge, checks and Simulator for the new model; CoderKit rebuild | S4 | after phase 2 merges |
| 4 | Hardware run with the user on staging; fixes; sign-off; merge to `Chat_to_Tap_Doggle`; re-promote Live_Page copies | All + user + oversight | last |

Phase ends are reviewed by oversight. They are not user or hardware gates.

## Not changed / flagged only
- Bag1 and Bag2.
- `Experiments/*` other than the moved companion.
- `Stations/SplatCompanion/` (two-board, historical).
- NFC Station and CrowPanel5: stale copies.
- `Bag3/Code/lib/`: unexplained copy of `espnow_manager.py`; find its user before editing.
- M5Paper Remote (later note above).
- `EmulatedTagDial/ETDialFirmware/`.

## How the briefs are written
Applied from the prompting guidance for current Claude models:
- **Goal and reason first.** Who it's for and what it enables. Then constraints and boundaries.
  Not step-by-step scripts; over-prescriptive prompts lower quality.
- **Small context.** Name the few files that matter. Point to this plan and the message-format note
  as the only design sources. Tell the session not to read old plans, debriefs or known-issue
  notes unless a task needs one.
- **Explicit boundaries.** Files it owns; what it must not touch; no hardware; no physical
  assumptions; no tidying or refactors beyond the task.
- **Act autonomously within scope.** Proceed on reversible steps without asking. Ask oversight only
  for decisions outside the brief.
- **Self-verification.** Build and run off-device checks as it goes.
- **Grounded reporting.** Every progress claim backed by a tool result in that session; failures
  shown with output.
- **A memory surface.** One progress file per session:
  `Bag3/Code/docs_and_design/2026-12-joint/progress-<session>.md`. It holds done, open, decisions
  and lessons, and is read at the start of each work block.
- **Report format.** Lead with the outcome, then what's done, what isn't, and what it needs.
  Plain sentences, no private shorthand. End with the four headings the user uses.

## Session briefs (sent as each session's first message)
Shared header for all four:
> You are one of four sessions carrying out the Bag3 joint plan
> (`Bag3/Code/docs_and_design/2026-12-01-joint-plan.md`) for Smart Playground: MicroPython
> playground devices for 5-year-olds, and the ChatBroadcast app teachers use.
>
> The plan fixes what 11-18 classroom testing showed: teachers couldn't identify devices, lobbies
> confused children, and the one-wand-many-Splats model confused everyone.
>
> - **Design sources.** Read repo-root `AGENTS.md`, `Bag3/AGENTS.md`, the plan and the
>   message-format note. They are the only design sources; older plans and notes may be stale.
> - **Your branch.** Work on `<branch>`, which starts from staging `joint-claim-splat`. Push there
>   only.
> - **Your files.** You own only the files listed for you. Ask oversight about anything else.
> - **Change rules.** Keep diffs minimal and reuse existing functions. Stay compatible with
>   flashed Bag3 wands.
> - **Testing.** No hardware: you have no USB. Prove each change with off-device tests.
> - **Progress file.** Keep `Bag3/Code/docs_and_design/2026-12-joint/progress-<session>.md`.
> - **Reporting.** At each phase end, or when blocked on a decision outside your brief, send
>   oversight a report. Lead with the outcome. Back every claim with a test or command you ran.

- **S1 (Wand + Icon Display), branch `joint-s1-wand-display`.**
  - Implement plan §1–§6 and the `splat_join` send (§8) in `Wand Module/`, and the matching parts
    in `Stations/IconDisplay/`.
  - Start with the status-reply timing fix, proved by a devtest that reproduces the 11-18 bench
    numbers.
  - After oversight merges phase 1: §7 deletions, the refusal check, and the flash-bundle rebuild.
  - Post your `espnow_manager.py` diff to oversight for S2.
  - Say which tree each change is in.
- **S2 (Splat companion), branch `joint-s2-splat-companion`.**
  - First check `Experiments/MiniSplatCompanion/` against the plan-B goals in §8 and report the
    gaps.
  - After oversight's OK: move it to `SplatCompanions/`, add §2–§5 and the `splat_join` receive,
    and keep its game runner.
  - Onboard antenna. Copy S1's radio changes when oversight sends them.
- **S3 (Controllers + device list + Flasher), branch `joint-s3-controllers-app`.**
  - On Dial and Box: the claim utility tag, status-field forwarding, `cls` on push/find/set/start,
    `fleet.set` and `fleet.start`.
  - In ChatBroadcast `distribute.js`: the three headings, edit pop-up, details, labels and "needs
    update", with teacher text under 5 words. Test with the `.mjs` tests and Playwright.
  - After S2 merges: the Flasher companion entry.
  - **No new module-scope content in `code_link.py`.**
- **S4 (Game generation + Simulator), branch `joint-s4-gen-sim`, started later.**
  - Update ChatBroadcast knowledge and checks: remove lobby, Splat host and wand-Splat types; add
    the `splat` device file, the "Other classes nearby?" choice (`CLASS_ONLY`), the waiting-screen
    and role-card patterns, and `cls` as a reserved key.
  - Update the Simulator to match, and rebuild CoderKit.
  - Run the sync `--check` tools and the `.mjs` and Simulator tests.
