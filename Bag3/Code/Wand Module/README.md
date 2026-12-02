# Mock Wand — Bag3 wand copy for Broadcast Box/Dial tap-to-pull

Copy of the earlier Bag3 wand (now `Bag3/Code/Experiments/Wand Module/`) plus `lib/espnow_code.py` for end-to-end
testing of game pulls from the Box and Dial. Same C6 hardware and pin map as the fielded Bag3 wand.

## lib/ copies

`lib/opcodes.py` and `lib/game_tags.py` are **further uncoordinated copies** of
the tag vocabulary (alongside each Bag's `lib/`, `hubCode2/game_tags.py`,
`commands.json`, and `wand_icons.html`).

**`getcode` must match** `BBoxFirmware/opcodes.py` byte-for-byte. After editing
either file, `diff` the two copies.

**`lib/splat_api.py`** is not shipped to the wand; it stays here as the source of
truth for Splat action names (`ChatBroadcast/tools/sync_splat_actions.py`).

## getcode flow

1. The Box or Dial writes a `getcode:<slug>@<id>` card (`<id>` is the sender's
   4-hex `HOST_ID`, shown on its SERVE screen).
2. The wand taps the card in its idle loop.
3. `lib/espnow_code.receive()` runs on the ESP-NOW link the wand already has
   up: it broadcasts `code_req` (with `"host":<id>` when the card carries
   one, so only that sender answers), then pulls the file in windows of
   `WINDOW` (8) chunks, checks size, sha256 and `compile()`, and promotes it
   atomically, keeping `.bak`. No WiFi join, no radio switch, no reset.
4. The wand launches the new game.

On failure the existing file on flash is untouched.

`lib/espnow_code.py` has three hand-kept copies: this one,
`EspnowModem/MockWandEUM/lib/espnow_code.py` and
`IconDisplay/lib/espnow_code.py`. This wand does not pass `icon_dir`, so the
icon leg of `receive()` is unused here. The sender side is
`BroadcastBox/BBoxFirmware/code_sender.py` and the Dial's copy; the message
set is in `BroadcastDial/README.md`, "Serving over ESP-NOW".

## Boot grace

`GRACE_S` seconds of countdown (2) at the top of `main()` before NFC/ESP-NOW
init. Ctrl-C during the window reaches the REPL. The main loop also answers
Ctrl-C, because it drains stdin (`lib/stdin_drain.py`); never send Ctrl-C
during `_boot()` itself (see `known_issues/2026-11-17-wand-ctrlc-boot-crash.md`).

## Driving the pull path without a person

`espnow_code.receive(enow, slug, hubtype="wand", host_id=None)` can be called
from the REPL on a wand with ESP-NOW up while a Box or Dial is in SERVE.

Tag-text parsing can be driven the same way: call
`NfcReader._match_prefixed()` / `is_valid_slug()` on-device against
synthetic strings. This does not exercise the NDEF decode path — a real
card read is a separate check.

## Wand tree invariants

On-device layout: `/lib` for libraries, flash root for `main.py` and the
built-in games, `/games/<slug>.py` for pulled games. `/games` is appended to
`sys.path` by `main.py`. Pulled games must never land in the root — root
precedes `/games` on the path and would shadow the new copy with a stale one.

Load-bearing, must survive any future edit:

- The pull runs on the one ESP-NOW link `ESPNowManager` brought up at boot;
  it never changes radio mode and never resets.
- `ESPNowManager.init()` sets `ESPNOW_RXBUF` (4096 B) so a window of 8 frames
  fits the driver buffer.
- **Nothing allocates ahead of the radio.** See below — this one is easy to
  break by adding a print.

## Radio memory order — do not add prints ahead of the radio

`esp_wifi_init()`/`esp_wifi_start()` need one large **contiguous** block of
internal IDF heap, and the radio has to take it early: MicroPython's GC heap
is carved out of that same heap in splits that are never returned, so nothing
later can un-fragment it enough to find the block again. `gc.mem_free()` does
not measure this. The failure is **fragmentation, not exhaustion**, and it
reads as a comfortable free-heap number sitting next to
`OSError: WiFi Out of Memory`.

`lib/memprobe.py` exists because of exactly this failure at `enow.init()`.
Its `_idf_free()` returns total free **and largest free block** for that
reason — the second number is the one that decides.

`ESPNowManager.init()` claims the block. `main.py` imports roughly fifteen
modules at module scope before `main()` runs, and every game module it pulls
in costs heap before the radio gets its turn. A new built-in game is not
free. `lib/espnow_code.py` is imported after bring-up.

So: anything logged about the boot itself — `reset_cause()`, battery — prints
after `enow.init()`, not before it.

The same constraint bit the Dial and Box on 2026-09-23, from the server side:
[`docs_and_design/2026-09-23-ap-memory-order.md`](../docs_and_design/2026-09-23-ap-memory-order.md)
has the numbers and the rules for both ends.

## Slugs are module names

A slug is the filename on both devices and a MicroPython module name, since
`_load_play()` does `__import__(slug)`. Must be a legal identifier:
lowercase, leading letter, `[a-z0-9_]`, max 16 chars. Hyphens are invalid —
any surviving hyphenated game must be renamed on flash along with its
`index.json` key.

Three places enforce this and must agree:

- `ChatBroadcast/js/gameName.js` — `slugify()` / `isValidSlug()`, plus the
  reserved list (Python keywords, module names, wand built-in game tags).
- `MockWand/lib/nfc_reader.py` — `is_valid_slug()`, what a card may say.
- `MockWand/lib/game_store.py` — what is allowed on flash.

## Direct-USB push (no Box in the loop)

ChatBroadcast's connect overlay also takes a wand plugged straight into USB
— `ChatBroadcast/js/device/wandDeviceLink.js` and `wandGameInstaller.js`.
The Box is transport only; the payload is wand source
(`def play(nfc, leds, buz, accel, i2c, enow)`), so this path writes the
identical bytes directly to `/games/<slug>.py` over the raw REPL instead of
routing through `/flash/games/<slug>.py` and a getcode pull.

```
raw REPL: verify hubtype.txt == "wand", os.mkdir('/games') if needed,
          write /games/<slug>.py, game_store.set_last_pulled('<slug>')
exit raw REPL, Ctrl-D (soft reset)
```

`set_last_pulled()` reuses the auto-launch path a real ESP-NOW pull uses
(`MockWand/lib/game_store.py`, `MockWand/main.py`'s "Auto-launch a
just-pulled game") — the wand plays the game on the next boot, no card
involved.

The wand has no command listener. `MockWand/main.py` prints one JSON line
per event (`_emit()`), never reads one. Shapes mirror the Box's
`identity`/`heartbeat` so `bboxLink.js`'s NDJSON reader parses either device
unchanged:

```
{"type":"identity","device":"wand","version":<str>,"hub":<HUB_TYPE>,"games":[<slug>,...]}   — once, after boot completes
{"type":"heartbeat","up":<ticks_ms>}                                                        — every 5s, idle loop only
{"type":"game_start","slug":<slug>}  /  {"type":"game_end","slug":<slug>}                   — around _launch_game()'s body
{"type":"error","where":"game_load","slug":<slug>,"err":<str>}                              — from _game_load_failed()
```

`heartbeat` is idle-loop-only — a running game blocks the wand's main loop
for its duration, same as Box `SERVE` mode. ChatBroadcast's
`game_start`/`game_end` handlers raise and lower the silence watchdog the
same way its Box `mode`/`armed` handlers do for `SERVE`.

## Sleep, power LED and brightness

After `NFC_SLEEP_MS` (30 s) idle, and only if the accelerometer came up, the wand sleeps: the PN532
is powered down (`PN532.power_down()`), the matrix is off and the power LED blips every 4 s.
Movement or the button wakes it; any sleep exit calls `_nfc_wake()`. The power LED is driven by
`lib/power_led.py` (PWM, scaled from `brightness.MULTIPLIER`, patterns for ready, asleep, low and
critical battery, game, pull and boot failure). The wand config's `"diffuser"` (`"black"` or
`"white"`) sets the matrix brightness gain in `lib/brightness.py`. States, test evidence and
remaining power work: `Bag3/Code/known_issues/2026-10-28-mockwand-idle-power.md`.

## Splats, lobby and pairing: removed

Joint plan section 7 (2026-12): the wand no longer pairs with Splats, hosts Splats or runs lobby games.
`lobby_game`, `splat_host`, `splatpair`, `pairing`, `ble_splat`, `splat_hub`, `splat_link`, `pwire`, the
`host_*`, `colorpads` and `simonstomp` games, and the `unpair`, `splathost` and `player` cards are gone.
A Splat sticker (`splat-<addr>`) tapped idle or in a game broadcasts `splat_join` for the Splat companion
(`docs_and_design/2026-12-joint/message-format.md`). A pulled game declaring `SPLAT_HOST`, `SPLATS_MIN`,
`PLAYERS_MIN` or `SPLATS_LOCAL` is refused with the load-failure X (`main.py` `_LOBBY_KEYS`). Leftover
`/pairing.json` and `/role.txt` files on a wand are ignored.

### Built-in examples (`games/`)

The built-in example games (`Experiments/SplatAuthoringRows/game_design/builtin_games_spec.md`), shipped by
`manifest.js` to `/games/<slug>.py`. Their tags are `EXAMPLE_TAGS` in `lib/game_tags.py` (part of `EXIT_TAGS`), not
`GAME_TAGS`, so `main.py` (compiled before the radio prewarm runs) needs no new entries. All use `lib/signals.py`, the
shared cue set: white pulse + `info()` = your turn, green tick + `confirm()` = right, dim amber + one soft low beep =
wrong, sparkle + `success()` = level up, rainbow + `celebrate()` = win.

| Card / file | Type | Game |
|---|---|---|
| `echobeat` | 1 | Shake back a beeped rhythm of short and long beats (2-6) |
| `movemixer` | 3 | Build a dance from `move_*` cards, preview on the button, `share` to the icon display (station mode `dance`) |
| `colorsays` | 4 | The `caller` wand taps `turnblue`/`turnyellow`/`turnpurple`/`turnwhite`; every wand shows color, shape and note |
| `picturemoves` | 5 | Wand half: chime and shape when the icon display's animal changes (`IconDisplay/games/picturemoves.py`) |

Code Breakers (type 8) is display-only: `Stations/IconDisplay/games/codebreakers.py`.

## Tests (off-device)

STALE: the devtests predate the game-mode split and slot policy and are not maintained during the prototype
(see `docs_and_design/2026-11-13-splat-host-completion-plan.md`, "Stale tests"). Check syntax with
`python -m py_compile`.

From `Bag3/Code/`: `tools/devtests/compile_check.sh`, then
`python3 tools/devtests/<name>.py` for `test_wand_copies`, `test_wand_cards`, `test_wand_pairing_store`,
`boot_wand_idle`, `test_joint_wand`, `test_status_timing`. These target the Wand Module and `tools/devtests`. The experiment's own tests, from the experiment root, are `python3 -m unittest discover -s tests` and `node js/splat_game_check_test.mjs`. `wandsim.py` is the shared
harness (virtual-time wand threads, fake ESP-NOW with loss / lost ACKs / duplicates, fake BLE Splats);
`wandboot.py` boots the real `main.py` under the stubs. These do not exercise hardware.

## Deploy

`tools/deploy.py` is only for a very stale device or freshly re-flashed blank firmware; for routine updates reset, then copy the changed files in one `mpremote` call (HARDWARE_PROTOCOL.md, "Routine updates"). `python3 tools/deploy.py --type wand <port>` copies the files listed in `manifest.js` (`WAND_FILES`)
to the wand's flash root, keeping `lib/`. Test and bench-only games (`games/`, `goalrace`,
`splatecho`, `jumpin`, `import_bench`) are not listed and do not ship; add a new example game to
`manifest.js` or it will not reach the wands. `main.py` is not copied as source: deploy compiles
it with `mpy-cross` (`pip install --user mpy-cross==1.28.0.post2`, matching the wands'
MicroPython) to `/wand_main.mpy` and writes a one-line `/main.py` that imports it. Compiling
`main.py` on the wand at boot can fragment the IDF block the radio needs (see
`docs_and_design/2026-10-07-splat-pairing/RESULTS-PartB.md`). Copying the source `main.py` by
hand still runs, without that protection.

`--changed` hashes every file on the wand in one call and copies only those that differ (including
`/wand_main.mpy`); if the hash call fails it deploys everything.

`--skip-lib` leaves `lib/` out (25 of the 54 files) when only top-level files changed.
