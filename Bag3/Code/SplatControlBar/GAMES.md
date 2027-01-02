# Writing a bar game

**DRAFT, not verified on hardware.** `bar` is `lib/bar_game.py`; `tests/fake_bar.py` is a stand-in for trying a game on a computer. Start from [games/template_bar.py](games/template_bar.py). [games/popup_bar.py](games/popup_bar.py) is a short game without wands.

A game is one file, `<slug>_bar.py`, with `play(bar)`. It gets exactly the number of Splats it asks for. `bar` is all it gets: no LEDs, radio or serial link.

**How many it needs:** put `BAR_SPLATS = 4` in the file, 1 to 12, on a line of its own. The bar reads the line before it loads the game, so write a plain number, not a sum or a name. With too few Splats, or without the line, the game doesn't start and the arms pulse red twice.

**Splats have numbers,** from 0 to `BAR_SPLATS` - 1. They are not the bar's lights: number 0 may be at light 5.

## Events

`bar.tick()` waits 20 ms and returns what happened as `(kind, who, data)`:

| Kind | `who` | Meaning |
|---|---|---|
| `press`, `release` | Splat number | `release` also comes when a pressed Splat is lost |
| `joined`, `left` | Splat number | `left`: its Splat is lost or was taken away. `joined`: the number has a Splat again, the same one or another. Presses made while the game loaded never arrive |
| `wand_joined`, `wand_left` | Wand | A wand started this game, or was silent for 6 s |
| `wand` | Wand | `data` is the dict that wand sent |

## Calls

| Call | Does |
|---|---|
| `splats()`, `pressed(number)` | Numbers that have a connected Splat; is this one held down |
| `color(splats, name, part=None)` | `part`: inner, outer, left, right. The color stays with the number: the bar sends it again after a dropout, also to another Splat |
| `sound(splats, name)`, `note(splats, name, hold=False)`, `note_off(splats)` | Names as in `splat_api.py` |
| `wait(ms)` | A pause. Presses in it are dropped; releases and all other events are kept, so a `release` can come without its `press` |
| `ms()` | The clock |
| `wands()`, `role(wand)` | Who is here, in order of arrival |
| `deal(wand, roles)`, `set_role(wand, role)` | Evens out teams; or you choose. A wand keeps its role if it restarts |
| `share(dict)` | State for every wand, at most 140 bytes. Sent now and every second |
| `tell(wand, dict)` | A one-time message to one wand. It can get lost: use `share()` for anything that matters |

`splats` is one number or a list.

## Rules

- **Never stop yourself.** `tick()` and `wait()` end the game when the teacher stops or switches it. The bar then clears every Splat. Don't write a bare `except:`.
- **Call `tick()` or `wait()` at least once a second.** Never `time.sleep_ms()`. After 8 s without either, the bar restarts.
- **Work with fewer Splats than you asked for,** down to none: some may be lost. Handle `joined` and `left`, and read `splats()` each time.
- **Stay under 20 commands a second per Splat.** Set colors when they change, not every loop.
- **The bar decides** scores, turns and winners. Wands send what they did and show what `share()` says.
- **Stay under 20 KB**, best under 10 KB.
- **An error in the game** ends it: all arms pulse red twice, then the bar is idle and free. It does not restart.
