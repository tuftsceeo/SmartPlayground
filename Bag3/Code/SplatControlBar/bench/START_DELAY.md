# Splat Bar bench: does a busy bar hold up the Start button? (D1)

**NOT VERIFIED ON HARDWARE.** Run only against a made-up wand so far (`tests/test_start.py`).

**Question:** the bar repeats every press to all wands in range. An idle wand that is awake reads only about 2 messages a second. Does the Dial's Start then come late, or never?

**What it decides:** whether every wand near a bar needs new firmware (Bug Review, D1).

## You need

- **One wand** with its usual firmware and the Rainbow game. All other wands off.
- **One spare ESP32-C6 or S3** with MicroPython and no `main.py` of its own. It needs no antenna; add `--external-antenna` only if one is fitted. Not an M5 device.
- **No Splats, no Dial.** The spare board sends the same Start message as the Dial, and the wand cannot tell them apart.
- A Mac with `python3 -m pip install mpremote`. Quit Thonny and ChatBroadcast.

## Do

Plug both boards into the Mac, about 1 m apart.

```bash
python3 -m mpremote connect list
python3 start_delay.py --spare PORT1 --wand PORT2     # 6 to 12 minutes, touch nothing
```

The wand starts and stops its Rainbow game about 20 times. That also keeps it awake: a wand reads slowly for 30 s after it was moved or used, which is the case to test. The script only listens to the wand's USB port. It saves nothing on either board.

**To check with the real Dial,** claim the wand in ChatBroadcast and add `--dial --tries 4`. You then press Start for Rainbow in the app and Enter in the terminal together, 8 times.

## What a result means

It tries Start 10 times without messages and 10 times with 7 a second, which is a bar with three busy groups.

| Result | Means |
|---|---|
| **PASS:** none lost, slowest under 5 s, typically at most 1 s slower | The bar can work with today's wands |
| **FAIL** | Wands near a bar need the firmware change, or the bar must send less. Next, `--rates 0 1 2 4` shows how much a wand can take |
| **NO RESULT** | Start was already slow without messages: something else is wrong |

The limits are my choice, at the top of `start_delay.py`.

Results: `runs/<date>_<time>_start/`: `summary.md`, `results.json` (each try) and `raw.txt` (every line from both boards).
