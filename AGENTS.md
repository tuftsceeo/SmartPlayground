# AGENTS.md

Non-production research prototype: MicroPython firmware for playground devices (ESP32-C6, ESP32-S3,
M5Stack) plus static web tools. Small team, weekly iteration.

## Summary:
Keep diffs minimal. Device code
is MicroPython: no type annotations, `python -m py_compile` is the only static check, only boot.py may allocate before the radio comes up.

### Talking to the user:
- The user may be building hardware and switching between several strands of work. Assume they have
  not seen your tool calls, reasoning or opened files. Every report says: what you were asked to
  do, what is done, what is not, what you need from them.
- During any run of more than a few tool calls, occasionally send a one-line update messages where things stand and what you are about to do.
- Never claim that hardware behaved a certain way unless the user told you they saw it. Say
  "the log shows" for what you read and "you reported" for what they saw.

## Device code (MicroPython)

- **Cannot be imported off-device** — `machine`, `espnow`, `neopixel`, and `ubluetooth` do not exist.
  `python -m py_compile <file>` is the only static check available.
- Shipped style, across all targets: f-strings are used throughout — don't "fix" them. No type
  annotations, and no `typing` / `dataclasses` / `pathlib` / `logging`.
- Any loop doing serial I/O needs a `time.sleep_ms(1)` unconditional sleep every iteration.
- **ESP32-C6 (XIAO): default to the onboard antenna.** GPIO3 = 0 enables the RF switch and
  GPIO14 selects onboard (0) or external (1); the switch carries both WiFi/ESP-NOW and BLE. Only
  the wand prototypes have u.FL antennas fitted. Ask before selecting external on any other board.
  Each board's code has its own setting (e.g. `EXTERNAL_ANTENNA`, `MODEM_EXTERNAL_ANTENNA`).
- **Nothing may allocate before the radio claims its memory.** WiFi/ESP-NOW bring-up needs one
  large *contiguous* block of IDF DRAM and must take it first thing on boot; nothing later can
  un-fragment the heap enough to find it again. `gc.mem_free()` does not measure this — the failure
  is fragmentation, not exhaustion. Adding prints (their format strings and docstrings are allocated
  at import, whether or not the code runs) to a module imported ahead of the radio has taken devices
  down twice. Diagnostics go in a separate module, imported lazily after bring-up. See
  [Bag3/Code/docs_and_design/2026-09-23-ap-memory-order.md](Bag3/Code/docs_and_design/2026-09-23-ap-memory-order.md).
  Exception: the wand's `boot.py` may light the NeoPixel for power-on feedback; nothing else.

## Branches

- `main` is stale. Ask which branch to work from, or check `origin/HEAD` — the integration branch
  changes.
- Don't push directly to the default branch; it's protected.
- Don't add production gating, release process, or verification requirements unless asked.

## Bags

A Bag is a hardware+software generation, not a version. Bag1 and Bag2 are fielded; Bag3 is in
progress. Cross-generation compatibility is not a goal.

- **Read `Bag3/Code/known_issues/` before working in Bag3.** Known-issue notes live there, not
  beside the code. `README.md` indexes them by topic and device; each note's YAML front matter
  lists `status`, `devices`, `code` paths, `open` items and `keywords`, so
  `grep -l <term> Bag3/Code/known_issues/*.md` finds the relevant one. Add new notes there with
  the same front matter and an index row.
- **Don't re-verify known issues.** A documented, tested failure stands as recorded; don't spend
  time or tokens re-testing it or re-implementing a pathway it records as broken.
- **Confirm before working a known issue.** If asked to explore or fix one, first state the issue
  in one sentence, cite its note, and get confirmation before attempting a resolution.

- **Terms (moved from the README, 2026-12-08):**
  - a **module** is small and handled by students (the wand is the most numerous, about one per student);
  - a **station** (also "extension") is larger and mounted on playground equipment;
  - Bag1 called the wand the **Plushie** module.
- **Bag2 is the most fielded hardware.** A change that reaches Bag2 devices in classrooms needs a hardware test before merge.
- **Developer pointers:**
  - device code is uploaded with `mpremote` or the MicroPico VS Code extension (manual connect);
  - Bag2 NFC cards are written with `Bag2/Utilities/writetoNFCcards.py`;
  - the Bag2 game guide is `Bag2/Code/Wand Module/GAME_AUTHORING_GUIDE.md`;
  - the site deploys `Live_Page/` from the branch named in `.github/workflows/static.yml`.

- `Bag1/` is fielded and not under active development — ask before editing.
- `Bag2/Code/Wand Module/` and `Bag3/Code/Wand Module/` are independent copies. Divergence is
  expected. Never apply a change to both silently; say which tree you touched.

## Shared libraries are duplicated by hand

`espnow_manager.py`, `game_tags.py`, `ssd1306.py`, and `ws1850s.py` are our own libraries, kept as
separate per-tree copies rather than imported across directories. Fixing one fixes only that copy.
If you find a copy that has diverged from its Bag's version, flag it rather than silently
reconciling.

`Bag3/Code/TeacherTools/NFC Station/` holds copies of `ws1850s.py`, `card_writer.py`,
`dial_board.py`, `dial_input.py` and `json_link.py` from `BroadcastDial/BDialFirmware/`, and `game_tags.py` from
`Wand Module/lib/`. The Broadcast Dial runs the Station's screens: `BDialFirmware/`
holds copies of `station.py`, `station_ui.py`, `station_fonts.py`, `text_entry.py`, `kb_rings.json`
and `kb_letters.bin`. Its `station.py` drops the catalog and serial commands and takes games, card
text and radio control from `bdial_server.py` (the host); its `station_ui.py` builds the keyboard
on first use and uses the Dial's beeps. `dial_input.py` is identical in both trees.
`BDialFirmware/` also holds `pn532.py` (from `Stations/SplatCompanion/Companion/lib/`) and
`nt3h2111.py` (from `Experiments/EmulatedTagDial/`; its `tag_emulator.py` has diverged).
`Bag3/Code/TeacherTools/StickS3Narrator/` holds copies of `espnow_manager.py` and `game_tags.py` from `Wand Module/lib/` at commit `de3404fe`.

Game tags are consumed in four places, with nothing enforcing consistency: each Bag's
`lib/game_tags.py`, `Live_Page/WebApp2/hubCode2/game_tags.py`,
`Live_Page/WebApp2/js/utils/commands.json`, and `Live_Page/wand_icons.html`.
`python3 Bag3/Code/tools/check_game_tags.py` reports drift of the first three against Bag3's `Wand Module/lib/game_tags.py` (read-only; exit 1 on drift).

The 16x16 icon set is the same shape of problem. `Stations/IconDisplay/icons/` is the
source of truth, and three things copy from it by hand or by script:
`ChatBroadcast/js/ledicons/defaultIcons.js` (generated — run
`ChatBroadcast/tools/sync_icons.py`, and `--check` to detect drift), the icon editor's working copy
`IconEditor/icons/` (`sync_icons.py --station`), and the Icon Maker web app
(`IconEditor/webapp/`, the only copy; ChatBroadcast embeds it with `?embed=1`), which
reads `defaultIcons.js`. The generated list is what tells the chat model which
icons exist — a game naming one outside it is refused at send time, so an icon added only to
the device is unusable in a generated game. Nothing runs the check automatically.

Splat action names follow the same pattern: `Wand Module/lib/splat_api.py` (`COLOR_RGB`,
`NOTE_VALUES`, `ANIMAL_SOUNDS`) is the source of truth, and
`ChatBroadcast/js/splat/splatActions.js` is generated from it by
`ChatBroadcast/tools/sync_splat_actions.py` (`--check` for drift). A Splat game naming an action
outside that list is refused at send time.

## Funding acknowledgment

Where a document acknowledges funding, use this paragraph exactly, on its own, unchanged. No shortened or reworded version is permitted anywhere: replace one with this paragraph or remove it.

> This material is based upon work supported by the National Science Foundation under Grant No. 2301249. Any opinions, findings, and conclusions or recommendations expressed in this material are those of the author(s) and do not necessarily reflect the views of the National Science Foundation.

## Spelling

Use US spelling everywhere: UI text, docs, comments and new identifiers ("color", "center", "gray").
Existing British spellings in code identifiers stay until someone renames them.

## Naming

New or renamed directories and files use no spaces (`CrowPanel5_Display`, not `CrowPanel5 Display`).
Build tooling (the lvgl_micropython `make.py`/ESP-IDF scripts) runs unquoted `cd` and fails on a
path with a space. Existing names with spaces (`Wand Module`, `NFC Station`) stay until someone
renames them; quote their paths.

## Dead trees

`old_stuff/` and `WebAppDocs/` are dead, and will dominate a naive grep.

`ChatApp/` is a preliminary prototype of what is now ChatBroadcast (`Bag3/Code/ChatBroadcast/`).

## "hub" means two things

In `Live_Page/`, the teacher-facing ESP32 that bridges USB serial to ESP-NOW. In the Bag trees, any
playground component (`hubtype.txt` → `HUB_CONFIG`).

## "Station" is not one thing

`Bag3/Code/Stations/` holds `IconDisplay` (the Broadcast icon display; its USB-serial predecessor `Icon Display Station` was deleted 2026-11-15) and
`SplatCompanion` (historical), and the Broadcast Box and Dial are also called stations. All are beta or bench tests, not used by teachers. Always name the specific one; never
write "the Station".

`Bag3/Code/TeacherTools/` holds `NFC Station` (a one-off NFC tag-writing tool, not live to teachers
or the team), the Bag3 `M5Paper Remote`, and the Broadcast Box and Dial (`BroadcastBox`,
`BroadcastDial`). The ChatBroadcast web app is `Bag3/Code/ChatBroadcast/`, beside its `Simulator/`; Bag3's shared `tools/` and
`docs_and_design/` sit beside it in `Bag3/Code/`. (`BroadcastCode/`, their former parent, was removed
2026-11-14.)

`Bag3/Code/Experiments/` holds non-functioning hardware experiments (`Capsule PN5180`,
`CrowPanel5_Display`, `IPS096 Display`, `Music Board Station`, `Radar Station`,
`WirelessFileTransferBak`, `EmulatedTagDial`, `EspnowModem`, `ProgrammableTag`, and the earlier Bag3
`Wand Module`). Despite some names, none of these are stations.

Likewise, `goalrace`, `splatecho`, `halloween` (icon display), and `jumpin1`–`jumpin5` (code-slot experiment) are bench-only
games, not classroom games. The Bag3 wand (`Bag3/Code/Wand Module/`, the Mock Wand) uses plain NDEF text tags; `opcodes.py` is not used there.

## Hardware Testing Rules

Read `Bag3/Code/HARDWARE_PROTOCOL.md` for rules and  instructions to follow when working with physical hardware prototypes on USB ports, includes caveats for using `mpremote`.
To flash or update wands, Icon Displays or M5 devices (Broadcast Box/Dial), follow the step-by-step guide
[Bag3/Code/docs_and_design/tests_and_notes/2026-12-16-flashing-procedure.md](Bag3/Code/docs_and_design/tests_and_notes/2026-12-16-flashing-procedure.md), including what to do when a device won't break into the REPL.

After flashing any Bag3 device, record its MAC address and the flashed commit in
[Bag3/Code/DEVICE_VERSIONS.md](Bag3/Code/DEVICE_VERSIONS.md) (one section per device type).

- **Hardware work uses whatever devices are plugged in, identified by physical port.** Units of one kind (wands especially) are identical and unmarked. Tests and other hardware work must not be tied to a particular device: never choose a device by MAC, and never put a MAC in a test plan, prompt or user-facing step. Agent-only records such as `DEVICE_VERSIONS.md` and logs may record MACs.
- **The user names physical ports.** Device names (`/dev/cu.*`, `COMn`) vary between sessions; map them yourself.
- **To agree with the user on a single device,** make it show itself with its LEDs, LED matrix, screen or buzzer, and ask which one responded.
- **Jenn's bench boards are test hardware, not fielded devices (Jenn, 2026-12-26).** Until the work is on hardware that will be fielded, any suitable board can play any part. The wands and the Icon Display are XIAO ESP32-C6 boards, so either can serve as a plain C6 for a bench test. The StickS3 narrator was a proof of concept; none of the StickS3 boards carry its code now.
- **Bench boards need no backup.** No code on them is irreplaceable, so do not back it up or restore it. Reinstall a board's normal program from the repo when a test needs it. The other rules in `HARDWARE_PROTOCOL.md` still apply.
- Neither rule covers fielded hardware (Bag1, Bag2) or a device Jenn says will be fielded.
