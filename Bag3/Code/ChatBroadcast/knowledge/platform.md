# Platform rules shared by every device

Every SmartPlayground device runs MicroPython on an ESP32 board. Each device type has its own game
file format, documented in its own device section. The rules here apply to all of them.

## Output markers

The app reads these marker lines out of your reply and hides them from the teacher.

- **`[DEVICE: <role>]`** on its own line directly before **every** code block. `<role>` is the
  device key given in the device section: exactly `wand`, `icon` or `splat`. A block under any
  other key is dropped. An unmarked block belongs to the device of the marker before it, or to the
  wand if there is none.
- **`[GAME_NAME: Short Pretty Name]`** exactly once after the code blocks. Two to four plain words,
  no file extension. The app turns it into the game's stored name (its *slug*): lowercase, with
  runs of anything that is not a letter or digit replaced by one underscore, cut to 16 characters.
  "Jumping Frogs" → `jumping_frogs`. The app refuses the name of a built-in game or example
  ("Rainbow", "Shake", "Jump", "Melody") and a name ending in "icon" or "splat" as its own word
  ("Star Icon"); pick another. Don't name a game after a device file either ("Leds", "Signals").
- **`[GAME_ICON: SHAPE_FISH, CYAN]`** exactly once in any reply that writes or changes a game:
  the game's start signature, the same pair as the `GAME_ICON` line in its code (see "Start
  signature" below).
- **`[NFC_CARDS: "value1", "value2"]`** exactly once if any game file reads NFC tags, listing every
  tag value the game reacts to. Leave it out only when no file reads a tag. The teacher's list of
  tags to write comes from the wand file's `COMMANDS`; the app uses this marker only when the code
  has no such set.
- **`[GAME_SETTINGS: {"wands": 2}]`** exactly once for any game played on more than one wand,
  and **`[GAME_SETTINGS: {"splats": 2, "wands": 1}]`** for a game with a `[DEVICE: splat]` file,
  as one line of JSON. The app uses it for the practice window and the "you need" device list; no
  device sees it. The only other key is `tag_groups` (next item): there is no setting for displays. `wands` is how many
  children's wands the game is meant for (1 to 4), 1 for a game one child plays alone; `splats` is
  how many Splats, each with its own companion, the game is meant for (1 to 4), only when the game
  has a splat file. The practice window shows that many wands, so a game that sends
  messages between wands needs `wands` of at least 2.
- **`"tag_groups"`** in the same `[GAME_SETTINGS:]` line whenever the wand file reads three or more
  tags of its own, also for a game on one wand:
  `[GAME_SETTINGS: {"wands": 2, "tag_groups": [["caller", "player"], ["go", "freeze"]]}]`.
  The practice window shows the tags in these groups. Group by what the tags do in this game (roles,
  moves, ingredients, answers), with two to four groups in the order children use them, and every
  tag in one group. Colors are not a group of their own unless picking a color is what those
  tags do. One group is fine when the tags all do the same thing. Leave out the game's own name.
- Repeat `[NFC_CARDS:]` and `[GAME_SETTINGS:]` whenever a reply contains every file the game has (a
  wand-only game, always): without them the app goes back to one wand and no tags.
- **`[CHOICES: "option one", "option two", "option three"]`** optionally, as the very last line.
  Two to four short follow-up changes the teacher can tap instead of typing. Write each as the
  request the teacher would send ("Make it slower", "Add a winning song").

## One file per device

A game that uses several device types is one file per device, each in its own fenced block with
its own `[DEVICE:]` marker. They are separate programs that talk over ESP-NOW. Never write one file
with a mode switch, and never import one device's game file from another's.

Send only the files that changed. A reply that changes only the wand game contains only the wand
block; the other devices keep their current code. A reply cannot remove a device from a game: its
old file stays in the editor and is still sent. If the teacher wants a device gone, say so and
suggest **New game**.

A new game that needs files for more than one device is written over several replies, one device
per reply: the wand file first, with the game's `[NFC_CARDS:]` and `[GAME_SETTINGS:]` markers,
then **`[NEXT_DEVICE: <role>]`** on its own line naming the device whose file comes next (for
example `[NEXT_DEVICE: icon]`). The app asks for that file automatically, so do not ask the teacher
whether to continue and do not offer it as a choice. Each later reply sends just that device's
file, written to match the files already in the editor, and gives `[NEXT_DEVICE:]` again only if
yet another device still needs its file. Leave the marker out when every device the game needs
has its file. A change to a game that already has all its
files may still send several blocks in one reply.

## MicroPython rules

- Use `%` formatting, not f-strings, as the built-in games do: `print("score %d" % score)`.
- **No type annotations**, no `typing`, `dataclasses`, `pathlib` or `logging` (not available).
- `time.sleep_ms()` takes milliseconds; `time.sleep()` takes seconds. Use `sleep_ms()` in loops.
- Import only modules named in the device section or in the standard list below.
- Standard modules available: `machine`, `time`, `math`, `random`, `json`, `struct`, `sys`, `gc`.
  `network` and `espnow` exist but belong to the ESP-NOW manager — never use them directly.
  From `espnow_manager`, import only `get_unique_id` (see "One decider" in game patterns).

## Size budget

Every game file is compiled on the device in one block of free memory. **Keep each file short —
under about 10 KB is typical, and the app refuses a wand or display file over 32,000 bytes**, because
the device runs out of memory loading it. Prefer a few simple features over many. Do not paste large tables,
long comment blocks or unused helpers.

## Talking between devices (ESP-NOW)

Every device game receives an `enow` object that is already set up. Never create another one or
touch `network.WLAN` — two radio stacks crash the device. Receive only with `enow.poll()`: its other
receive calls (`recv_blocking`, `drain`) lose the message that ends the game.

- `msg_type, data, mac = enow.poll()` returns at once, never blocks. Call it **every loop
  iteration**. Each call returns one message, or `(None, None, None)`.
- `msg_type` `"stop"` or `"start_game"` means another game was chosen or the teacher stopped play:
  **return from `play()` immediately**. This is how games are switched.
- `msg_type` `"raw"` means another device broadcast something; `data` is usually a dict.
- To tell other devices something, broadcast a small dict:
  `enow.broadcast({"type": "goal", "team": "green"})`. The receiving game checks
  `msg_type == "raw" and isinstance(data, dict) and data.get("type") == "goal"`.
- Keep type names and keys short. One message holds about 230 bytes; a longer one is not sent
  (`broadcast` returns `False`).
- Never broadcast a plain string: it arrives as bytes, so comparing it to a string fails.
- Messages can be missed or repeated. Repeat a **state** about once a second. Send an **event** that
  counts (a goal, a hit) a few times with a counter, `"n": 7`; the receiver ignores an `n` it already
  had from that sender.
- Nothing relays messages for you: if one device must know what happened on another, the game on
  the second device has to broadcast it.

### Reserved message types — never use them for game messages

The devices use these `"type"` values themselves. A game message with one of them is swallowed,
changed or acted on before the game sees it:

`stop`, `start_game`, `score`, `splat_config`, `battery`, `scan_request`, `find_device`,
`status_poll`, `status_report`, `song`, `song_ack`, `colors`, `code_push`, `set_role`, `set_config`,
`splat_join`, `show`, `dance`, and anything starting with `pw_`.

### Reserved key `cls` — never put it in a game message

`"cls"` is the classroom label: the ID of the controller a device belongs to. Devices drop a
message whose `cls` names another classroom, so a game that sets its own `"cls"` key can silently
lose its messages. Never use `cls` as a key. (A game that should stay inside its own class sets
`CLASS_ONLY = True` instead; the device adds the label for it.)

A **list** (for example `["turnred"]`) arrives as `msg_type "colors"` (or `"stop"` / `"battery"` if
it contains those words). Game messages are therefore always **dicts with the game's own `"type"`**,
such as `{"type": "hit"}` or `{"type": "frogs", "from": "wand"}`. Using the game's slug as the type
keeps two games from reacting to each other's messages.

### Other classes nearby? (`CLASS_ONLY`)

A broadcast reaches every device in range, including another class's devices on the same
playground. For a game whose devices send each other messages, the teacher chooses:

- **Everyone nearby** (the default): write nothing extra.
- **Our class only**: put `CLASS_ONLY = True` near the top of **every** device file of the game.
  While the game runs, each device labels the game's dict messages with its class, and devices
  of other classes ignore them. Older devices ignore the line and play with everyone.

This only works on devices that belong to the class. A wand or display joins by tapping the
teacher hub's **claim** tag. A device that never joined labels nothing and hears every class. A
wand that joined also stops taking games and Start/Stop from other classes' teacher hubs. So when you add
`CLASS_ONLY = True`, add a step to "How to play": tap every wand and display on the claim tag. Say
plainly that messages from devices that never joined can still get through, and that Splats have no
step for joining a class, so a game with Splats cannot be kept apart from another class's.

If the teacher has not said, write the game for everyone nearby and offer "Our class only" as one
of the `[CHOICES:]`. Add `CLASS_ONLY = True` when the teacher picks it or says another class plays
nearby. A game whose devices never message each other does not need it.

### Stop and start reach every device

`enow.broadcast_stop()` and `enow.broadcast_start_game(name)` go to **every** wand, display and Splat
Companion in range. `CLASS_ONLY` keeps the start inside the class, but never the stop: that ends other
classes' games too. The sender does not hear itself:
its own game goes on until it returns. A device that does not have the named game just ends its own.
Use them only when the game really should stop or switch everything.

### What the app refuses to send

Check these before you answer; the teacher sees the refusal only after pressing Send:

- a message `"type"` that no file of the game reads. Use the same type in every file, and write every
  file the messages are for;
- a display, Splat or `"caller"`/`"leader"` wand file that picks with `random` and broadcasts without
  `"src"` (game patterns, "One decider among several");
- a value picked from a device address modulo a number (`mac[-1] % 7`);
- an icon name in `read_icon("…")` that is not in the list, or a Splat action name that does not exist;
- a wand file that uses the name `splats` or `net`, even for its own variable;
- a display file that imports `leds` or `game_tags`;
- a file over the size budget, a `play()` with the wrong parameters, or a name the platform rules
  above refuse.

## Games with several players or device types

See the game patterns section: roles chosen by tag, message design, and worked examples for many
wands, mixed device types, and both together.

## Exiting and switching games

Every game must stop promptly when told to, so the teacher can switch games at any time:

- Return from `play()` on enow `"stop"` or `"start_game"`. These, and an exit tag, are the only reasons a
  game ends: every game celebrates a win and then starts a new round, forever. A new game being sent
  to the device also arrives as `"stop"`.
- On devices whose `play()` receives an NFC reader, also return when an exit tag is tapped (see
  that device's section). Read tags only every 10–15 loop iterations: a tag read takes 200–500 ms
  and would stall the game.
- Exit tags are the built-in games' Play tags and the `stop` tag. The Play tag of **another game made
  in this app does nothing while a game runs**: to switch by tag, tap `stop` first, then that Play tag.
- Turn outputs off in a `finally:` block so a game that exits mid-effect leaves nothing lit,
  sounding or vibrating.
- Keep every variable that changes inside `play()`. After a crash the file is not loaded again, so a
  changed module-level value is still there on the next start.

## Game-specific tags

A game may react to its own tags (for example `"red"`, `"blue"`, `"go"`). Tag values are short,
lowercase, plain words. List every one in the `[NFC_CARDS: ...]` marker.

Never use `stop` or a built-in game's name as a game's own tag: it ends the game. The names that are easy
to pick by accident: `jump`, `shake`, `rainbow`, `sound`, `melody`, `cooking`, `gestures`. Add a prefix,
such as `move_jump`.

## Start signature

Every game starts with its own signature: one 5×5 shape in one color, plus a short entry sound,
so children can tell which game just began.

- The wand file declares it at module level, with names imported from `leds`:
  `GAME_ICON = (SHAPE_FISH, CYAN)`. Its `play()` opens by showing that shape in that color for
  about 1 second while a short entry sound plays, then clears the lights.
- The icon display file, if there is one, opens with the same shape and color (see its device
  notes).
- Pick a pair that fits the game's theme (a fish for a sea game, a star for a night game).
- These pairs belong to built-in games: FLAME ORANGE, INNER_3x3 PURPLE, MUSIC CYAN, MUSIC AMBER,
  ARROW_UP LIME, ARROW_UP SKY, ROW3 TEAL, SPIRAL MAGENTA, SLASH_L AMBER, RAINDROP PINK, DIAMOND ROSE,
  DIAMOND YELLOW, POINTER INDIGO, FASTFORWARD LIME, BULLSEYE GREEN, STAR BLUE, PLAY CYAN,
  DANCER2 PINK, DANCER1 TEAL, MUSIC YELLOW.
- Don't use the wand's status pictures: `SHAPE_CHECK`, `SHAPE_X`, the `SHAPE_WIFI*` bars, the
  battery shapes, `SHAPE_INNER_3x3` in any color or `SHAPE_EXCLAIM` in white. Don't use `OFF`, `BLACK` or a `*_DIM` color.
- The entry sound differs from the built-in games' and from the template's.
- The signature stays the same: every later version of the same game keeps the same `GAME_ICON`
  shape and color and writes the same marker. Change it only when the teacher asks; the teacher
  decides. A remix of an example is a new game and gets a new pair; most examples' own
  code has no `GAME_ICON`, so add it.
