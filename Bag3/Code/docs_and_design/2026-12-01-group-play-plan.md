> **Status (2026-12-02): superseded** by [2026-12-01-joint-plan.md](2026-12-01-joint-plan.md). Kept for history; do not implement from this file.

> **Status (2026-12-01): partly superseded.** After this plan was written the user set a new direction: one game = one group (every wand and Splat playing a game is in its group; no group cards by default), and SplatCompanions store and run game files as silent group members instead of relay-only bridges. An oversight session is reconciling this plan with the SplatCompanions plan into a joint plan. The shared-state core (versioned state, 1 s rebroadcast, invisible same-instant tie-breaks) and the scope boundaries still stand.

# Plan: Bag3 group play — leaderless groups joined by card

## Context
Today's Bag3 multiplayer runs through `Wand Module/lib/lobby_game.py` (767 lines). One wand leads,
the others find it and join, and turn order follows join order. In the code:
- `find()` joins whichever host answers first;
- the first wand to tap becomes leader, and the higher MAC gives way when two lobbies meet;
- Relay Color's first holder and its turn order are join order;
- starting and ending need button holds (`known_issues/2026-11-14-hold-interactions-ux.md`).

Teachers and 5-year-olds find this confusing, and it breaks the user's new rule:

> **Important game behaviours (joining a group, who leads) are deterministic and intentional,
> set by an NFC tag, never by join order, timing or randomness. Every child in a group follows
> the same steps and sees the same screens, whether they tapped first or last, and whether or not
> a silent device is in the group.**

A parallel session is replacing host wands with one-to-one, relay-only **SplatCompanions**
(`~/.claude/plans/please-stop-asking-questions-binary-hopcroft.md`, new tree
`Bag3/Code/SplatCompanions/`, `sc_*` messages). This plan sits on top of that work and does not
change it.

**Outcome:** a new wand library, `lib/group.py`. A child taps a game card, then a group card
(`group_blue`), and is in. Every wand in the group holds the same small game state, and no wand is
in charge. A SplatCompanion assigned to the group is a silent member: it has no screen and the
children have no steps for it.

## Hard boundaries (all agents)
- **Out of scope; do not edit:**
  - the example games: every flat `.py` game in `Bag3/Code/Wand Module/` itself, such as
    `freeze_dance.py`, `goalrace.py`, `color_quest.py` and `cooking.py`. These are the stable
    ground truth;
  - the IconDisplay games;
  - `lib/lobby_game.py`, `lib/splat_host.py`, `lib/splatpair.py`, `lib/pwire.py`, until the user
    decides to retire the lobby.
- **In scope:** `Bag3/Code/Wand Module/games/*.py`. These are agent-made bench games, and they are
  expected to move to the group framework (phase 4b).
  - the `SplatCompanions/` tree (owned by the other session);
  - Bag1 and Bag2.
- New code sits beside the lobby. Retiring the lobby is the user's call, later.
- **No change lands without the user's explicit go-ahead for that phase.**
- MicroPython rules from AGENTS.md:
  - no type annotations; f-strings are fine; `python -m py_compile` is the only check that runs on
    device code;
  - `time.sleep_ms(1)` in every loop that does I/O;
  - **`group.py` is imported lazily, after the radio is up** (the memory-order rule). Nothing new
    goes into `boot.py` or any module imported before the radio.
- Work only in `Bag3/Code/Wand Module/` (not `Experiments/Wand Module/`), and say so in reports.
- Hardware only with the user's OK, following `Bag3/Code/HARDWARE_PROTOCOL.md` (skill
  `bag3-hardware-protocol`). Report results as "the log shows"; only the user reports what a device
  looked like.

## Design

### What the child does (identical for every child)
1. Tap the game card. The wand shows the **group-pick screen**: the game icon with a slow ring of
   the group colours. It is the same on every wand, and it is not a waiting or lobby screen.
2. Tap a group card (`group_red`, `group_blue`, `group_green`, `group_yellow`). The wand flashes the
   group colour, beeps, and from then on draws the game from the shared state.
   - If the game is already running, the wand joins it on the next state sync (≤1 s) and shows
     what everyone else shows.
   - Tapping another group card moves the wand to that group: one tap, same result every time.
3. Roles come only from game cards (for example `potato` or `caller`). The wand that touches the
   card holds the role, and the role is part of the shared state, so every wand renders it the same
   way. Whoever taps last holds the role. Every screen is a function of `(state, my_id)`; there are
   no leader-only screens.
4. Stop or exit card: the wand leaves. The group is cleared when the game ends, so it is not
   remembered across games.

### Wire format (broadcast only; no peers, ACKs, roster or leader)
One message type, `gp`, sent through `ESPNowManager.broadcast()`. It arrives at games as `"raw"`;
nothing in `espnow_manager.py` changes.
```
{"type":"gp","g":<game slug>,"c":<group colour>,"v":<version int>,
 "a":<author id>,"s":<state dict>,"k":[<last event ids>]}
```
- The body is at most 200 bytes, the same as `lobby_game.MSG_MAX_BYTES`. `group.py` raises if
  `s` is too big, so games keep their state small.
- A wand ignores any `gp` whose `g` or `c` is not its own, so groups and games never mix in one
  room.
- `a` is the wand's id (MAC string). It is used **only** for invisible tie-breaks, never for roles.

### Shared state rules (in `group.py`)
- **A local event, such as a button press or a role card:**
  - `state = game.apply(state, event, my_id)`;
  - `v += 1`;
  - the event id `(my_id, seq)` is added to `k` (keep the last 4);
  - broadcast at once, 3 repeats, spaced 1 ms apart. Freeze Dance uses the same burst
    (`BTN_SEND_REPEATS`).
- **On receiving a `gp`:** adopt it if `(v, a)` is greater than your own.
- **Lost or overwritten events:**
  - If an adopted state drops your pending event (its id is not in `k`), re-apply the event on top
    of the adopted state and broadcast again.
  - Two children pressing in the same instant both count, and every wand ends in the same state.
- **Sync and late joiners:**
  - Every member rebroadcasts its state every 1000 ms ± 200 ms of jitter.
  - It skips the rebroadcast if it heard the same `(v, a)` within the last 500 ms, to keep the air
    quiet.
  - This repairs dropped frames and catches up late joiners. Join order cannot matter, because there
    is nothing to order.
- **New group:** a wand that hears nothing within 1.5 s of joining starts from `game.initial()` at
  `v=0`. Every first joiner does the same, so the result does not depend on who tapped first.
- **Presence:** `grp.members()` returns the ids heard in the last 3 s. It is for counting only:
  never for ordering and never for roles.

### Game contract
A game opts in with `GROUP_GAME = True`. It must not also declare `SPLATS_MIN`, `SPLAT_HOST` or
`PLAYERS_MIN`; `main.py` raises `ValueError` if it does. A game provides:
- `initial()` → a small state dict;
- `apply(state, event, my_id)` → the new state;
  - it must be pure and deterministic, with no `random` and no clocks;
  - events are `("press",)`, `("release",)`, `("card", name)`, `("splat", companion_id, "down")`;
- `render(leds, buz, state, my_id, prev_state)` → draws the screen. It may also be called every
  loop for animation.
- `play(nfc, leds, buz, accel, i2c, enow, batt=None, grp=None)` → the standard wand signature, with
  `grp` as the 8th argument. A template loop (`grp.run(...)`) handles polling, NFC, the button and
  sync. Most games then only need `initial`, `apply` and `render`.

### Silent members: SplatCompanions (depends on the other session)
The companion session owns the firmware, the `sc_*` protocol, and a wand-side client: the new file
`Wand Module/lib/sc_client.py`, with `who`, `assign`, `do` and `parse_press`, imported lazily.
`group.py` never writes `sc_*` frames itself. It calls `sc_client`, and decides **when** to.
Agreed protocol, from the companion session's review of 2026-12-01:
- **Assignment.** A `splat-<mac>` tag read on the group-pick screen or during a group game leads to
  `sc_client.who()`, then `sc_client.assign(g=<game slug>, c=<group colour>)`. The companion shows
  the group colour on the Splat, so every child can see which group it belongs to. When this
  assignment happens, and who does it, depends on **D-A**.
- **Presses.** `sc_press` carries `id` (the companion's MAC), `n` (a per-companion sequence number),
  and `g` and `c` echoed back. It is sent 3 times. **Any** member that hears a press for its own
  `(g, c)` applies it as event id `(id, n)`. The `k` list plus `pwire.Dedupe` make repeats and
  multiple appliers harmless, so no single wand is responsible for presses.
- **Lighting.** `render` returns the Splat actions it wants for each companion MAC. One wand sends
  them with `sc_client.do(to=<companion MAC>, ...)`: the lowest id in `members()`, a choice the
  children never see. The send carries the `gp` version `v`, and the companion drops any `(g, c, v)`
  it has already applied, so a second sender during a membership change does no harm.
- **Names.** `c` always means the group colour and `id` means the companion's MAC. The companion's
  three-colour pattern is only a visible label and is never used as an address.

If a group has no companion, the game plays exactly the same way on the wands.

## Phases (each needs the user's go-ahead; agents report and stop at each gate)

| # | Work | Files | Parallel? |
|---|---|---|---|
| 1 | Design note for the team: rules, wire format and game contract (this plan's Design section, cleaned up) | new `Bag3/Code/docs_and_design/2026-11-30-group-play.md` | — |
| 2 | `group.py` and an off-device test | new `Wand Module/lib/group.py`; new `tools/devtests/test_group.py`, reusing `tools/devtests/wandsim.py` (`FakeRadio`/`Bus` with drop, duplicate and lost ACK; the real `ESPNowManager`; virtual time) | alone |
| 3 | `main.py` hook and group cards | `Wand Module/main.py`: a `_group_game()` check next to `_splat_limits` (~445); a branch in `_run_games` (~632-688) that lazily imports `group`, shows the group-pick screen, and passes `grp` as the 8th argument through `_start_play` (570-598). Group-card tags are new in `game_tags.py`, kept out of `EXIT_TAGS`. Add them to all four tag lists (AGENTS.md), then run `tools/sync_game_tags.py --check`. In a `GROUP_GAME`, and on its group-pick screen, a `splat-` tag goes to the group layer, **never** to `_pair_card`/`splatpair.on_card`: wand BLE pairing would fight the companion for the Splat's single connection. | after 2 |
| 4 | Pilot game: **Team Count**, a new game. Every press or companion press adds 1 to the group's shared count; every wand shows the same number, in its group colour. It needs no ordering decision. Hot Potato follows once D1 is decided. | new `Wand Module/games/group_teamcount.py` | after 3 |
| 4b | Move the bench games in `Wand Module/games/` to the group framework. Lobby games: `host_lobbytest`, `host_splattag`, `host_patternstomp`, and `host_relaycolor` (needs D1). For each, keep the same play idea but drop `SPLAT_HOST`/`SPLATS_MIN`/`PLAYERS_MIN`/`net`, and take Splats through companions (phase 5). The local-Splat games `colorpads` and `simonstomp` (`SPLATS_LOCAL`, wand BLE pairing) follow D-C. Check the others (`colorsays`, `echobeat`, `movemixer`, `picturemoves`) against the rule, and change only those that break it: for example, `colorsays` group-scoped so two classes don't mix. List the proposed per-game changes for the user before editing. Renames follow the no-spaces rule; the IconDisplay `relaycolor.py` stays as it is. | `Wand Module/games/*.py`; `Simulator/tools/sync_sources.py` `GAMES` list if names change; `ChatBroadcast/tools/prompt_eval.mjs` (uses `host_relaycolor.py`) | after 4; Splat games after 5 |
| 5 | Companion bridge in `group.py`, through `sc_client`: assignment on `splat-` tags, presses → events keyed `(id, n)`, and `do()` sends carrying `v` (see "Silent members") | `lib/group.py` | after the companion firmware, `sc_client.py` and its hardware check |
| 6 | Simulator support. One Python wand runs; the other wands are JS peers (`Simulator/js/peers.js`). Add a JS `gp` peer and vendor `group.py` through `tools/sync_sources.py` | `Simulator/js/peers.js`, `tools/sync_sources.py`, `vendor/MANIFEST.json` | parallel with 7, after 4 |
| 7 | ChatBroadcast: a "group game" type and its contract | `knowledge/game_types.md` (new row; types 7/9 left as they are, pending the user), new `knowledge/group_games.md`, `js/splat/splatGameCheck.js` (`GROUP_GAME` rules), its test `tools/splat_game_check_test.mjs` | parallel with 6, after 4 |

Phases 6 and 7 touch disjoint files and can run as separate sessions.

## Reuse (do not reinvent)
- `ESPNowManager.broadcast/poll` (`lib/espnow_manager.py:277, 403`);
- `pwire.Dedupe` for event ids;
- `NfcReader` and `exit_tags_excluding` (`game_tags.py`);
- `leds` shapes, colours and animations;
- `splatpair.WAND_RGB` for group colours: read-only use, no edits;
- Freeze Dance's 3–5× repeated broadcast pattern: copy the idea, do not touch the file;
- `wandsim.py` test harness.

## Open decisions (ask the user; do not guess)
- **D1, pass order for "next player" games** (Hot Potato). Join order is ruled out. Options:
  - a fixed wand number shown on the wand;
  - handing over by tapping a card on the receiver's wand;
  - "anyone but the holder".

  Team Count needs none of these, so Phase 4 is not blocked.
- **D2, group colours:** how many, and which. The draft uses 4 (red, blue, green, yellow); they
  must read clearly on a 5×5 matrix.
- **D-A, who assigns companions:**
  - the teacher, before the game, so every child's steps stay identical;
  - or a child, during the game.
- **D-B, how long an assignment lasts:**
  - cleared by every `stop`/`start_game`;
  - or kept until the companion is reassigned.
- **D-C, wand-to-Splat pairing:** retire the `splat-` pairing card and the `SPLATS_LOCAL` games
  (`colorpads`, `simonstomp`, ChatBroadcast type 2), or keep them with a different tag.
- **D-D:** is "whoever taps the role card last holds the role" allowed under the rule? If two taps
  land in the same instant, an invisible tie-break decides.
- **D3, cards:** whether the group cards are new printed cards, or the existing `turn*` colour
  cards reused as group cards inside group games.

## After phase 4b (the user decides)
Once no game in `games/` uses `net`, the lobby (`lobby_game.py`, the `_enter_lobby` path in `main.py`,
the Simulator's JS lobby peers, and ChatBroadcast types 7/9) has no users. Retiring it is a separate
go/no-go for the user, coordinated with the companion session's "Retiring the Splat host role".

## Verification
1. `python -m py_compile` on every new or edited `.py`.
2. `python3 tools/devtests/test_group.py` covers:
   - 2–8 wands joining in every order, each reaching an identical state and render input;
   - a late joiner catches up within 1.2 s;
   - simultaneous presses from two wands are both counted on all wands;
   - 20% frame drops and duplicates converge;
   - two groups and two games in one room never mix;
   - a group-card switch mid-game;
   - stop and exit cards;
   - phase 5:
     - an `sc_press` heard by several wands, or repeated 3 times, is counted exactly once;
     - one missed by some wands is still counted;
     - two `do()` senders cause one action on the companion (using `sc_client` fakes);
   - an import-order check: `group` is not imported before the radio comes up.
3. Extend `tools/devtests/boot_wand_lobby_game.py` style checks, in a new
   `boot_wand_group_game.py`:
   - the real `main.py` launches a `GROUP_GAME` with an 8-argument `play()`;
   - it rejects a mix of `GROUP_GAME` and lobby declarations;
   - **the lobby tests still pass unchanged.**
4. `tools/sync_game_tags.py --check` and `ChatBroadcast/tools/*_test.mjs` (Phase 7) pass.
5. Hardware, with the user's OK: 3+ wands on Team Count, joined in different orders. The user
   confirms that the screens match. Then add a SplatCompanion once Phase 5 lands.
