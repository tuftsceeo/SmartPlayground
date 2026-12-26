# Wand Game Simulator

Browser-based Pyodide simulator that runs unmodified wand game modules against
fake MicroPython hardware. Ships as a `<wand-sim>` custom element (shadow DOM)
laying out the wand — drawn in CSS, with a live 5x5 LED matrix, speaker and
button — on a tilt/press pad, beside a capability-filtered control panel, with
four pop-ups available over the whole panel.

The panel follows the "Wand Simulator v4", "Wand v4" and "Wand Sim Overlays"
design artboards in
`Bag3/Code/TeacherTools/BroadcastBox/docs_and_design/simlution v4/`.

Games: `jump`, `shake`, `shake_rainbow`, `sound`, `rainbow`, `jumpin`,
`nfc_sound`, `gestures`, `simpleicecream`, `melody`, `cooking`,
`multiicecream`, `freeze_dance`, `goalrace`, `color_quest`, `finddevice`,
`splatecho`, `colorsays`, `echobeat`, `movemixer` and `picturemoves`
(`target.py` is vendored beside them for `color_quest`). Lobby, Splat host
and wand Splat games are gone: the wand refuses a game declaring
`SPLAT_HOST`, `SPLATS_MIN`, `PLAYERS_MIN` or `SPLATS_LOCAL`, as
`Wand Module/main.py` does.

## `<sim-room>`

`sim-room.js` wraps `<wand-sim>` (unchanged) with output panels on one
virtual ESP-NOW bus (`js/bus.js`) and clock (`js/clock.js`). `index.html`
uses it. The wand runs the real `espnow_manager.py` over a bus-backed
`espnow` shim (`py/shims/espnow.py`), so dicts go out as JSON and are
classified as on the device; each device gets its own MAC through
`network.WLAN().config('mac')`.

Panels appear from the loaded game's capabilities (`get_capabilities()`:
`uses_display`, `uses_radio`, `has_display_file`). New panels register with `SimRoom.registerPanel(id,
{slot, title, wants, create, update, hide})`.

The room re-dispatches `<wand-sim>`'s events and passes through its
`autostart`, `profile`, `start()`, `stop()`, `restart()`, `showOverlay()`
and `hideOverlay()`, so a host can use it in place of `<wand-sim>`;
ChatBroadcast's preview and example detail view do. Each icon display's
prints arrive as `display-print` and each Splat companion's as
`companion-print` (`detail` is `{ text, mac }`, composed, bubbling).

The simulator draws no log, console, serial or radio text. Every such line
leaves as an event (`sim-log`, `sim-error`, `display-print`, `room-radio`,
`sim-enow-sent`) for the host to show; ChatBroadcast shows them in its
Developer mode footer, and `index.html` in a `<pre>` under the room.

- **Icon displays:** devices of their own beside the wand, each with its
  own MAC (`02:00:00:00:0d:01` up), up to 4. A game with a display file
  starts one; "+ Add a display" starts another at once. Each boots its own Pyodide running
  `py/icon_host.py` (IconDisplay/main.py's idle loop, without `main()`),
  drawn as a 16x16 grid of square cells. A game with a display file
  (`vendor/display/games/<game>.py`, or the `displaySource` property)
  wakes every display, adding one if there are none, and the room unicasts
  `start_game` to each; a game without one takes away the display it added
  and sends `stop` to the rest. The all-wands overlay adds displays and
  shows them; advanced mode takes them away; simple mode shows them only while
  the game uses them.
  Lit cells use the icon editor's LED color model (`ledSwatchHex` in
  `IconEditor/webapp/js/pipeline/ledGamut.js`, copied
  into `js/panels/display.js`): the color the LED emits at full duty, not
  dimmed by the game's intensity. Off cells are dark gray on a black
  diffuser inside a charcoal case.

- **Splat companions:** see "Splat companions" below.
- **View Multiple Device Simulation** (both modes): one button, shown for a
  game that sends on the radio (`enow.broadcast` / `send_to`), has a display
  file or a splat file, or has a `wands` setting above 1. It opens every
  wand and display side by side. "+ Add a wand" and "+ Add a display" are
  in that overlay only. The main screen runs this one wand alone; opening
  and closing the overlay restart the game.

Not simulated: heap and fragmentation, compile size, radio timing and BLE
pacing.

### Settings

`<sim-room>`'s `settings` property carries what the game code does not:
`{ wands, splats }`. `wands` (1–4, default 1) is how many wands the game is
for; `splats` (0–4, default 1) is how many Splat companions run the splat
file. ChatBroadcast reads them from the chat model's `[GAME_SETTINGS: {...}]`
marker and hides it from the chat. Set them before `source`. The firmware
reads neither.

Other wands: a game has none unless `wands` is more than 1 or the overlay's
"+ Add a wand" adds one. The wands `wands` calls for wait as slots, running
nothing, until the overlay opens; then each starts another `<wand-sim>`
running the same game on the room's bus and clock with its own MAC
(`02:00:00:00:0A:02` on) and its own Pyodide.

## Splat companions

A game's `splat` file (`SPLATS_LOCAL = 1`, set as `<sim-room>.splatSource`
before `source`) runs on `settings.splats` companions (default 1), one per
Splat, each its own Pyodide device on the bus like an icon display
(`js/panels/companion.js`, `py/companion_host.py`). Each copies
`SplatCompanions/main.py`'s idle loop and calls
`play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None)`: `nfc`, `buz`
and `accel` do nothing, `leds` is the 3 status lights (`fill` / `off`),
`enow` is the vendored `espnow_manager` (the wand's copy, not
SplatCompanions'), and `splats` is one Splat (`unit(0)`, `poll()` returning
`("press", 0)`, `("release", 0)` or None) over the vendored `splat_api`.
`py/shims/splat_hub.py` stands in for BLE; writes are drawn on the Splat and
a click presses it (held at least 250 ms). Companion MACs are
`02:00:00:00:0e:01` up; the room unicasts `start_game` to each.

In a room the wand's ticks mirror the room clock
(`time_patch.set_clock_anchor`, re-synced every second by `js/pyboot.js`
`attachWand`) rather than calling into JS on every `ticks_ms()`.

Pyodide loads with WebAssembly's JSPI hidden (`js/pyboot.js`
`loadPyodideNoJspi`), the path it takes under Node. With JSPI, Pyodide
0.27.0 on Chrome 152 stops with a fatal "function signature mismatch" or
"invalid address in funcref table" after about a minute of play.

## Room test

`py/room.py` runs one game (folder, file, saved chat reply or `builtin:NAME`) as many wands,
icon displays and Splat companions, one process each (`py/room_device.py`), on one fake radio
and clock, and checks the rules every game keeps: one decider at a time, one
holder at a time (for a game whose wand file has the line `# room test: one holder = <variable>`),
every Splat noteOn
off within 1 s, no `soundOff` / `allTasksOff`, a Splat lit within 2 s of its game starting,
every device out of its game within 1 s of `stop`, no game errors, and ChatBroadcast's send
checks. Every board reports the same `machine.unique_id()`, as ESP32-C6 boards do. The rules
and their limits are in the module docstring; `tests/test_room.py` tests each rule.

The clock is virtual: devices move along it together, so a run takes about a second of real time
per virtual minute and the same `--seed` gives the same run. The radio is perfect by default.
`--loss`, `--burst`, `--delay` and `--dup` make it lossy, `--late` and `--leave` switch a device on
later or off, `--seeds N` runs N seeds and prints how many failed, and `--log FILE` writes every
delivery and loss:

```bash
python3 py/room.py ../DemoGames/vote --loss 0.15 --run-ms 60000 --seeds 30
python3 py/room.py ../DemoGames/vote --loss 0.15 --run-ms 60000 --seed 1 --log /tmp/vote.log
```

Simulated loss is random, not measured in a classroom.

## Run locally

From the repo root:

```bash
cd Bag3/Code/Simulator
python3 -m http.server 8000
```

Open [http://localhost:8000/index.html](http://localhost:8000/index.html).

Pyodide loads from jsDelivr (pinned version, see `PYODIDE_VERSION` in
`wand-sim.js`) — this requires outbound network access to
`cdn.jsdelivr.net`. Asset URLs resolve from `import.meta.url`, so the element
works when embedded on another origin path as long as this directory tree
is served intact.

`index.html`'s "Load file…" button reads a local `.py` file and runs it
through `wand-sim.source` instead of the dropdown's built-in games, for
testing a game under development without re-vendoring it.

## Sync vendored sources

Games and verbatim libs are copied into `vendor/` from
`Bag3/Code/Wand Module` and its `lib/`, since Pyodide can't read
the real filesystem live and `vendor/` is what it actually imports:

```bash
python3 tools/sync_sources.py          # refresh vendor/ + MANIFEST.json
python3 tools/sync_sources.py --check  # exit 1 if vendor drifted
```

A pre-commit hook at `.githooks/pre-commit` runs `--check`. Enable with:

```bash
git config core.hooksPath Bag3/Code/Simulator/.githooks
```

(or copy the hook into `.git/hooks`).

## Tests

```bash
cd Bag3/Code/Simulator
python3 -m pytest
```

- `test_transform.py` — pure AST sync→async transform (no Pyodide).
- `test_radio.py` / `test_icon_host.py` / `test_companion_host.py` — the
  radio stack and capabilities, the display host running IconDisplay's
  goalrace, and the Splat companion host.
- `node --test tests/js/*.test.mjs` — bus, clock and payload helpers, and
  the Splat model against `splat_api.py`.
- `node tools/room_smoke.mjs` — Playwright: goalrace in `<sim-room>`, an
  icon display is added and reacts to `goal`; two Splat companions run a
  splat file and answer a press. Serves `Bag3/Code/`; Pyodide
  is answered from a local copy of its npm package (see the script header).
- `test_golden_frames.py` / `test_new_games.py` / `test_capabilities.py` —
  CPython asyncio harness that loads shims + devices + transformed games and
  asserts LED frames, capabilities, and audio/motor output under scripted
  input. This is the harness to reach for when checking any of the fixes
  below without a browser.

## Accelerometer axis convention

`js/motion.js`'s `POSES` table was verified against the on-hand wand
hardware with a live per-orientation test (each of 6 poses reads
`accel.read()` and lights a distinct LED color; a real tap in each
orientation was matched against which color/axis/sign lit up).
`ChatApp/knowledge/knowledge.py` §9 documented a different (wrong) table
before this — corrected there too, to match — see the docstring at the top
of `motion.js` for the exact table and history of the correction.

Every game exercises this same convention, since the pad is the only way to
change orientation and it reports these vectors; `simpleicecream.py`'s
Upright/Upside-down state machine, for one, checks the `x` axis.

## NFC tag feedback

None of the 12 games write to the vibration motor. The only place in the
wand codebase that does is `main.py`'s `on_scan_complete()` (a beep, then
the vibration motor) — the hub/boot loop, not a per-game file, so the
simulator (which only loads individual games) never ran it. `sim_state.py`'s
`tap_nfc()` fires the same beep-then-buzz sequence itself so every tag tap
gets it, but skips the beep if the loaded game already made its own sound in
response within a short window (`melody.py`/`cooking.py`/`nfc_sound.py` all
do) — see `_nfc_confirm_pulse()`'s docstring for the exact timing and why.

## ESP-NOW

The wand runs the vendored `vendor/lib/espnow_manager.py` (transformed like
the other libs) over `py/shims/espnow.py`. Without a bus (plain
`<wand-sim>`) the radio is two halves that don't meet; inside `<sim-room>`
both halves go over the room's bus.

**Outgoing.** Every frame goes through `sim_state.radio_send()`, which
reports it through `sim_state.emit_enow_sent()` (kind `broadcast` or
`send`; the element emits it as `sim-enow-sent`) and, when a host set `sim_state.set_radio_tx()`,
hands it to the bus. Unicast needs the peer added first, as on the device.

**Incoming.** The advanced block's "Heard from the caller" buttons call
`sim_state.enqueue_enow()`, which encodes the message as the hub would send
it (`sim_state.encode_panel_message()`: a word `w` becomes `{"type": w}`,
`start_game` carries the loaded game's name, JSON text goes out as is, a
`raw` message keeps its bytes) and delivers it from `PANEL_MAC`, over the
bus when there is one. A game reading a raw payload needs real bytes
(`freeze_dance.py` compares against `MSG_GO = b"FD_GO"`), so `wand-sim.js`
builds a hex-escaped Python bytes literal rather than passing a JS string.
The vocabulary per game is `RADIO_BY_GAME` in `js/controls.js`.

`emit_log` and `emit_error` are deliberately separate channels. A send is
routine traffic and must not reach the error channel — while they shared
one callback, a Freeze Dance caller's every broadcast surfaced in the host
as a crash (and, once the panel grew pop-ups, as "Can't simulate").
`tests/test_espnow_channels.py` guards that.

## Freeze Dance roles

`freeze_dance.py` picks its role from the `caller` and `player` NFC tags, so
they appear among the tag chips like any other tag — no special affordance.
It is the one vendored game that names its tag set `GAME_COMMANDS` rather
than the `COMMANDS` that `Wand Module/main.py` documents;
`get_capabilities()` reads either, or the game would offer no tags at all
and its role-select step would be unreachable. The naming divergence is in
the Bag trees, not here, and has been left alone.

## Design notes

- **Verbatim**: `leds.py`, `brightness.py`, `hubtype.py`, `game_tags.py`,
  `actions.py`, `battery.py`, `buzzer.py` (AST-transformed sync→async),
  synced from MockWand/lib.
- **Verbatim, transformed**: `espnow_manager.py` (from MockWand/lib).
- **Faked wholesale**: `lis2dw12`, `max17048`, `opt3002`, `pn532`,
  `nfc_reader`.
- **Platform shims**: `machine`, `neopixel`, `time.sleep_ms` / `ticks_*`,
  `_thread`, `network`, `espnow`, `ubluetooth`, `micropython`.
- Stop = cancel the `play()` asyncio task; games' `try/finally: leds.off()`
  still runs.
- LED colors: incoming bytes are the wand's actual NeoPixel duty cycle
  (linear), converted through the same linear→sRGB curve
  `IconEditor/webapp/js/pipeline/ledcolor.js` uses before
  being set as a CSS color, or the color renders far dimmer than the real
  LED looks.
- The wand is built in CSS by `js/renderer.js`, which also owns the wand's
  own stylesheet (`WAND_STYLE`, concatenated into the shadow root's `<style>`
  by `wand-sim.js`). `assets/wand/WAND_FRONT.svg` and
  `assets/wand/WandGestures/*.svg` are no longer rendered — an earlier pass
  inlined the SVG and drove its named layers — but are left in place; the
  design system under `docs_and_design/` copies from them.
- Buzzer and motor state show on the wand itself (the speaker cone takes the
  note's color and emits a ring per note; the motor raises a "BUZZ" badge and
  a repeating burst of agitrons), not on separate indicator chips. The raw
  Hz / on-off readout lives in the advanced block.
- No per-game "how to play" text: the panel's readers are mostly
  pre-readers, so `_TEACHER_TABLE` carries only the button kind and motion
  vocabulary that drive which controls are shown.
- Icons are inline SVG in `js/icons.js`, copied from
  `ChatBroadcast/js/icons.js` rather than imported — ChatBroadcast depends on
  this directory, so the dependency must not run both ways.
- The pad feeds free-form tilt (`js/motion.js`'s `setPadTilt`) while the
  pointer moves, then snaps to the named pose its position reads as once the
  pointer settles, so an orientation-reading game sees the exact gravity
  vector from the `POSES` table rather than an in-between one. The mapping is
  in `setPadTilt`'s docstring: screen-up is up, the pad's center is the
  wand upright facing the viewer, top/bottom tip its face up/down, and the
  wand rolls up to 90° toward the pointer's side: clockwise to Right Up on
  the right, counterclockwise to Left Up on the left. "Turn over" turns
  it upside down in the screen plane. When the pointer leaves the pad the
  wand drifts back to upright. The wand keeps one size, chosen from the
  pad's width so it stays inside the pad in every pose. A game that never
  reads the accelerometer gets a wand locked upright: the pad only presses
  the button. The pad's hint shows until the pointer first enters the pad,
  and again when a game loads.
- A game with no `_TEACHER_TABLE` entry (every generated game) shows the
  motion controls only when its code reads the accelerometer.
- Gesture animations run for the duration `fireMove()` reports, not a fixed
  design value, so the wand stops moving when the accelerometer does.
- `<wand-sim>` attributes: `game`, `autostart`, `controls`,
  `source`, `muted`, `advanced` (shows the axis readout, the custom tag /
  radio message drawer and the hardware dials; off by default, so an
  embedding host opts in explicitly).
  Property `pyodide` (after `sim-ready`).
  Events: `sim-ready`, `sim-loaded` (`detail.capabilities`), `sim-frame`, `sim-print`, `sim-log` (`detail.text`, one console line), `sim-error` (`detail.phase`
  is `"boot"`, `"load"`, or `"run"`), `sim-stopped`, `sim-overlay-action`
  (`detail` is `{ kind, action }`), `sim-enow-sent` (`detail` is
  `{ kind, data, mac }`).
- Pop-ups: `showOverlay(kind, opts)` / `hideOverlay()`, where `kind` is
  `"game-over"`, `"cant-simulate"`, `"welcome"` or `"paused"` (a
  bottom-anchored banner; the rest are centered cards over a scrim). `opts`
  can override `title`, `message` and `buttons`. Every button dispatches
  `sim-overlay-action` and closes the pop-up. `"cant-simulate"` is the one
  the element raises by itself, on a boot or load failure; the host triggers
  the others. `index.html` has a button per kind for exercising them.
- The panel lays out in two panes above 420px of its own width and one below
  it (container queries in `js/controls.js`). Its design width is 500px. The left pane is the
  pad (the drawn wand, no box) and the game's NFC tags as chips under it,
  in the game's groups with a line between them; tapping a chip touches that
  tag to the wand. The groups come from the chat (`tag_groups` in
  `[GAME_SETTINGS:]`), an example's `simProfile.tagGroups` or
  `py/runtime.py`'s table; without any, the tags are one group in the order the
  game's code names them (`js/tag_groups.js`). A game's own tag shows only
  where play uses it, and says "reset" where it starts the game over. In advanced mode the status line and Turn over sit under
  the pad, and the right pane has the toolbar, Jump, Spin and Shake in one
  row, the shake strength (Gentle, Strong, Intense), then whatever the host
  slots in (the icon display). In simple mode Flip (Turn over), Jump and
  Shake sit under the wand, each only when the game reads it, and the right
  pane holds only the icon display, sized to the wand's height and centered
  beside it; with no display it is not drawn. Below 420px the display moves
  under the wand. A "Wand" label shows above the
  wand while a display stands beside it.
- ChatBroadcast (`Bag3/Code/TeacherTools/BroadcastBox/ChatBroadcast/`) embeds this
  element directly from `../../Simulator/wand-sim.js`, so both trees must be
  served from a common root (`Bag3/Code/`) rather than from ChatBroadcast's
  own directory.
