# Game patterns: many players, many device types, or both

Read this whenever a game involves more than one wand, or a wand plus the icon display. The message rules it builds on are in the platform section ("Talking between devices").

## Facts that shape every multi-player game

- **Today, every wand gets the same game file.** The teacher hub currently serves one file per
  device type for each game, so different children cannot be sent different code. Anything that differs
  between wands (caller or player, green team or blue team) is chosen **while the game runs**.
  This is how distribution works now, not a design rule; it may change.
- **Choose roles with tags.** A child taps a role tag (`"caller"`, `"player"`) or a team tag
  (`"green"`, `"blue"`) after the game starts. Show the chosen role on the lights straight away
  (a color or a shape) so the teacher can see who is what. Give every wand a **default role** so a
  child who taps nothing can still play.
- **Exactly one device decides.** Every decision (who holds the potato, whose turn, who won, any
  `random` pick, when a round starts) is made by one device and broadcast; every other device
  copies it. Never let two devices each pick: they pick differently and two children get the
  potato. Teachers often switch on **two displays**, tap **two caller tags**, or start the game
  on **several Splats**, so always assume more than one device of the deciding kind is running
  and use the lowest-`src` rule (section "One decider among several" below). Within a round, the
  first decision heard wins; later ones are ignored until the next round.
- **A device does not hear its own broadcast.** Update your own state directly when you send.
- **Messages can be missed.** A device in charge that sets the state ("everyone freeze") should
  repeat that state about once a second, so a wand that missed it, or joined late, catches up.
- **Every file exits** on `"stop"` / `"start_game"`, whatever its role.
- **Games repeat.** Every game celebrates a win and then starts a new round, forever, until a
  stop message (`"stop"`, `"start_game"`, or an exit tag). Never
  return from `play()` because someone won.
- **Hold actions fill a light.** Game text for any hold (a button held to start or to trigger)
  says "hold until the light fills".
- **Say how many wands it is for.** A game played on more than one wand writes
  `[GAME_SETTINGS: {"wands": N}]` after the code (platform rules), N from 2 to 4, so the practice
  window starts with that many wands. A game with a splat file also gives `splats` (1-4).

## Designing the messages

Plan the messages before writing any file, and use exactly the same names in every file.

- **One message type per game**: the game's slug, e.g. `{"type": "frogs", ...}`. Never a reserved
  type (platform section).
- **Say who sent it and what happened**, in short keys:
  `{"type": "frogs", "from": "caller", "e": "go"}`,
  `{"type": "frogs", "from": "wand", "team": "green", "e": "goal"}`.
- **Role-specific messages** name who should act on them with a `"for"` key (`"for": "players"`),
  and each receiver ignores messages not meant for its role.
- **Send what the receiver needs**, as small plain values: an event name, a team name, a count, a
  color name or a short `[r, g, b]` list (size limit: platform section).
- The `mac` returned by `enow.poll()` identifies the sending device, if a game needs to tell wands
  apart (for example to count players). Most games only need the role or team.

In the reply, give each role its own short action step under **How to play** ("Caller presses to
start the music.").

## Pattern A — many wands, same game, each on its own

Every wand plays the same game independently (a shake counter, a color hunt). No messages are
needed. This is the simplest multi-player game: each child holds a wand running the same file.

## Pattern B — role tags

One wand leads and the others follow (Freeze Dance: the caller starts and freezes; players dance
or hold still), or wands play on teams. **Roles come from tags, never from join order or a
lobby**: whoever taps the `"caller"` tag is the caller, and every other wand stays a player.
A second caller tag makes a second caller; the callers use the lowest-`src` rule (section
"One decider among several") so only one of them leads at a time.

```python
# Inside the wand's play(): the role is chosen by tag, with a default.
role, state, sent_at = "player", "freeze", 0     # default role
...
now = time.ticks_ms()
if cmd == "caller":
    role = "caller"; leds.show_shape(SHAPE_STAR, YELLOW)
elif cmd == "player":
    role = "player"; leds.show_shape(SHAPE_HAPPY_FACE, GREEN)

# Caller: announce, and repeat the state once a second (me: see "One decider among several")
if role == "caller" and time.ticks_diff(now, sent_at) >= 1000:
    sent_at = now
    enow.broadcast({"type": "frogs", "from": "caller", "for": "players", "src": me, "e": state})

# Player: act only on messages for players
if (role == "player" and msg_type == "raw" and isinstance(data, dict)
        and data.get("type") == "frogs" and data.get("for") == "players"):
    state = data.get("e")
```

Role and team tags go in `COMMANDS` and in `[NFC_CARDS: ...]`.

## Pattern C — wands with other device types

Each device type gets its own complete file under its own `[DEVICE:]` marker. Decide, for each
thing that happens, which device notices it and broadcasts, and which devices react.

Worked example — the wand and the display echo each other:

- Wand: button pressed → `enow.broadcast({"type": "<slug>", "from": "wand", "rgb": [r, g, b]})`.
- Display: `"raw"` message with `type == "<slug>"` and `from == "wand"` → show an icon in that color.
- Display: after drawing → `enow.broadcast({"type": "<slug>", "from": "icon", "shown": True})`.
- Wand: that message → a short `buz.confirm()`.

## Pattern D — many wands on teams, plus other devices

The icon display usually acts as **referee and scoreboard**: the wands report, the display
decides, and everyone reacts to the display. Based on the built-in Team Goal Race (which predates
the slug-as-type rule and uses the types `"goal"` and `"winner"`; new games use their slug):

- Wand: tap a team tag to join (the built-in uses `"teamgreen"` / `"teamblue"`), shown on the
  lights.
- Wand: tap the `"goal"` tag → `{"type": "<slug>", "from": "wand", "e": "goal", "team": "green", "n": 7}`,
  sent three times with the same `n`, so a missed message does not lose the goal.
- Display: the **first** goal message of a round wins; it shows the team's picture and broadcasts
  `{"type": "<slug>", "from": "icon", "src": me, "e": "winner", "team": "green"}` once a second for
  about 6 seconds, then opens the next round by itself.
- Wands: on the winner message, the winning team celebrates and the others show a friendly
  "next round" color. Nobody is out.

Two displays running this game is normal; the section below keeps them from both refereeing.

## One decider among several (every game with a deciding device)

Applies whenever a device decides (Pattern B caller, Pattern D referee, a Splat or display that
picks, a wand that makes the round's `random` pick in Pattern E). Write it into every file that
decides and every file that obeys, even if the teacher asked for only one display or one caller.

- Every message a deciding device sends carries `"src"`:
  `int.from_bytes(get_unique_id()[-3:], "big") + 1`, with `get_unique_id` imported as in the
  code below. Never use `machine.unique_id()` alone: on many boards it is the same on every device.
- **Every** device that could decide sends one message a second: its state when it is in charge,
  `"e": "here"` when it is not. Without this the lowest one cannot know the others exist (Splat Piano
  does this).
- A deciding device that heard a lower `src` in the last 3 s decides nothing: it keeps sending
  only its "here" message and copies that device's state onto its own lights or screen. If the
  lower one goes quiet for 3 s, it takes over and decides again.
- Devices that obey act only on the lowest `src` heard in the last 3 s and ignore the others.
- Use the clock (`time.ticks_ms()`) for these times, never a count of loops: loops take a different
  time on each device, and longer whenever a tag is read or a sound plays.
- Compare `src` only among devices that can decide: check `"from"`. A wand's reports have no `src`.

```python
# Deciding device (display, caller wand, Splat): stand down while a lower src is in charge
try:
    from espnow_manager import get_unique_id    # the radio address
except ImportError:
    from machine import unique_id as get_unique_id   # devices not yet updated
me = int.from_bytes(get_unique_id()[-3:], "big") + 1
lead, lead_at, sent_at, state = me, 0, 0, "go"
...
now = time.ticks_ms()
if (msg_type == "raw" and isinstance(data, dict) and data.get("type") == "<slug>"
        and data.get("from") == "<device>"):         # only devices that can decide
    s = data.get("src", 0)
    if s and s < me and (s <= lead or time.ticks_diff(now, lead_at) >= 3000):
        lead, lead_at = s, now
        if data.get("e") != "here":
            state = data.get("e")                    # copy its state onto this device
following = lead < me and time.ticks_diff(now, lead_at) < 3000
if not following:
    lead = me                                        # in charge: change state here (random picks too)
if time.ticks_diff(now, sent_at) >= 1000:
    sent_at = now
    enow.broadcast({"type": "<slug>", "from": "<device>", "src": me,
                    "e": "here" if following else state})
```

```python
# Device that obeys (wand): act on one decider only
lead, lead_at, state = None, 0, None
...
now = time.ticks_ms()
if (msg_type == "raw" and isinstance(data, dict) and data.get("type") == "<slug>"
        and data.get("from") == "<device>"):         # the deciding kind of device
    s = data.get("src", 0)
    if s and (lead is None or s <= lead or time.ticks_diff(now, lead_at) >= 3000):
        lead, lead_at = s, now                       # this device decides
        if data.get("e") != "here":
            state = data.get("e")                    # act on it
```

### Different jobs for several displays or Splats

Every display gets the same file, and so does every Splat, and neither has a role tag. When they need
different jobs (left and right, team A and team B), they share them out over the air:

- each sends `{"type": "<slug>", "from": "<device>", "src": me, "e": "here"}` once a second;
- the one with the lowest `src` gives each `src` it heard in the last 3 s a job, in order of `src`, and
  repeats once a second: `{"type": "<slug>", "from": "<device>", "src": me, "for": s, "job": 1}`;
- each takes only the job whose `"for"` is its own `src`, and shows it (a color, a picture) so the
  teacher can see which is which. Alone, a device takes the first job.

For turns, the one in charge names whose turn it is the same way, and moves on when that device has
not been heard for 3 s. If a game needs N displays or Splats, count their `src` values as Pattern E
counts wands.

### Splats: one note per Splat

When each Splat gets its own note, every Splat sends its "here" message about once a second
(above), and the Splat with the lowest `src` (`src` from `get_unique_id()`) hands the notes out and the others play the note it gives them. It deals
from all eight notes in order: `note_c`, `note_d`, `note_e`, `note_f`, `note_g`, `note_a`,
`note_b`, `note_c_high`, one per `src` it has heard, lowest first, and repeats the list about once
a second. Never pick a note from a MAC or ID byte modulo N (`KEYS[mac[-1] % 7]`): the last MAC
byte is a multiple of 4 on these boards, so several Splats get the same note.

```python
NOTES = ["note_c", "note_d", "note_e", "note_f", "note_g", "note_a", "note_b", "note_c_high"]
# Every Splat, about once a second: enow.broadcast({"type": "<slug>", "from": "splat", "src": me, "e": "here"})
# Decider: srcs = sorted set of every src heard in the last 3 s, plus me
# enow.broadcast({"type": "<slug>", "src": me, "notes": {str(s): NOTES[i % 8] for i, s in enumerate(srcs)}})
# Every Splat: my_note = data["notes"].get(str(me), my_note)
```

## Pattern E — waiting screen for N players

Use only when the game cannot start with fewer than N wands (a pass-the-ball game needs 2).
There is no lobby and no host: every wand runs the same rule, so they all start together.

- Every wand broadcasts `{"type": "<slug>", "e": "here"}` about once a second.
- Each wand remembers the `mac` of every wand it heard in the last 3 seconds, and counts itself.
- While fewer than N are present, **every** wand shows the same waiting screen (an hourglass),
  and buttons and motion do nothing.
- As soon as N are present, every wand starts the round. If the count drops below N later, go
  back to the waiting screen; never end the game.
- If the round needs a choice (who starts, a `random` pick), only one wand makes it: the
  lowest-`src` rule (section "One decider among several"). The others wait for its message.

```python
NEED = 2                               # wands this game needs
seen, sent_at = {}, 0                  # seen: mac -> last time heard
...
now = time.ticks_ms()
if time.ticks_diff(now, sent_at) >= 1000:
    sent_at = now
    enow.broadcast({"type": "pass", "e": "here"})
if (msg_type == "raw" and isinstance(data, dict) and data.get("type") == "pass"
        and data.get("e") == "here"):
    seen[mac] = now
for m in list(seen):
    if time.ticks_diff(now, seen[m]) > 3000:
        del seen[m]
waiting = len(seen) + 1 < NEED         # + 1: a wand does not hear itself
if waiting:
    leds.show_shape(SHAPE_HOURGLASS, WHITE)   # buttons and motion ignored
else:
    pass                               # the round: read buttons, motion, tags
```

With other classes nearby, their wands count too unless the game declares `CLASS_ONLY = True`
(platform section).

## For young children

- **The teacher holds the leading wand** in role games, and tells the class what each light means.
- **Role and team tags should carry a picture or color**, since children cannot read the names.
- **Everyone stays in.** Being caught or losing a round shows a short, friendly signal, then the
  wand is back in the game.
