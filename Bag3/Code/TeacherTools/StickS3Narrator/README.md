# StickS3 Narrator (Bag3)

Port of `Bag2/Code/StickS3 Narrator/` for a Bag3 wand. An M5Stack StickS3 that listens on ESP-NOW, shows a label and plays a WAV clip. It never sends.

## Files to copy to the StickS3 (UIFlow2 firmware)

| Local | On device |
|---|---|
| `main.py`, `boot.py`, `phrases.py`, `narrator_ui.py`, `espnow_manager.py`, `game_tags.py` | `/flash/` |
| `assets/speech/*.wav` | `/flash/assets/speech/` |

`assets/_generate_phrases.py` and `_simulate_text_fit.py` are desktop tools; don't copy them.

`espnow_manager.py` and `game_tags.py` are copies of `Bag3/Code/Wand Module/lib/` at commit `de3404fe`. On the StickS3 (ESP32-S3) the C6 antenna code is a no-op.

## Wand to pair

Pair it with any Bag3 wand running `de3404fe`. No pairing step is needed: the narrator hears broadcasts and does not filter by classroom (`cls` is unset).

## What it says

| Game | Wand broadcast (de3404fe) | Narrator says |
|---|---|---|
| Freeze Dance (caller wand) | raw `FD_GO` / `FD_FREEZE` / `FD_DANCE` | "Go" / "Freeze" / "Dance" |
| Freeze Dance (caller exits on a tag) | raw `stop` + JSON `{"type":"stop"}` | "Stopped" |
| Melody | JSON `{"type":"song",...}`, sent only when a Music Board (`musicbox@<id>`) tag is scanned | "Melody" |
| Cooking | nothing | nothing |
| Any app, Box or Dial `start_game` / `stop` | JSON | game name / "Stopped" (as in Bag2) |
| Boot | — | "Narrator ready" |

## Limits

- **The wand doesn't announce its own game start.** Scanning a game tag (melody, cooking, freezedance) puts nothing on air. Only a `start_game` from the app, Box or Dial gets a game name.
- **Ingredient and note scans are not broadcast.** Cooking (`milk`, `flour`, ...) and melody (`note_c`, `rest`, `erase`, `backspace`, ...) are local to the wand. The narrator would need a wand change to speak them; none was made.
- **Freeze Dance needs a caller.** Only a wand in caller role broadcasts calls; players are silent.
- **No clips for** `goalrace`, `splatecho` or the example games. `validate_phrases()` prints a warning for the first two at boot.
- **Untested on hardware.** The code was only checked with `py_compile`.
