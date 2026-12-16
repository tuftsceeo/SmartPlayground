# Flashing Bag3 devices over USB: step by step

Written 2026-12-16 from the wand, Broadcast Box and Icon Display flashing rounds of
2026-11-10 to 2026-12-16. Read `Bag3/Code/HARDWARE_PROTOCOL.md` first; this note adds the
practical steps that worked and the traps that cost time.

Run every command from `Bag3/Code/`.

## 1. Before touching a port

1. **Get the code.** Ask which branch, then pull it. If there are uncommitted edits (often
   `DEVICE_VERSIONS.md`), keep them with `git stash`, `git pull --ff-only`, then `git stash pop`.
   - Run each git command separately and check the result before the next one. Chaining
     `git checkout X | tail && git pull` once ran the pull on the wrong branch, because the pipe
     hid the failed checkout.
2. **List the ports:** `ls /dev/cu.usbmodem*`. The user names ports by number (101, 1101, 3101),
   and those numbers stay fixed while the user swaps devices on them.
3. **Check that nothing else holds a port:** `lsof /dev/cu.usbmodem*`, then
   `ps -o pid,command -p <PID>` for each holder.
   - **Thonny** (`thonny/plugins/esp/esp_back.py`) reconnects on its own. The user must quit it
     fully with Cmd-Q; closing its window is not enough.
   - **Google Chrome** holding a port is the web Flasher or a serial page. Ask the user to close
     that tab.
   - **Another Claude session** (its scratchpad path shows in the command line). Never kill it.
     Tell the user, because two sessions driving the same devices make each other's deploys fail.
4. **Wands only:** check the bundle with `python3 tools/build_wand_bundle.py --check`.
5. **Dry run** to confirm the file list:
   `python3 tools/deploy.py <port> --type <wand|icon|box|dial> --dry-run`.

## 2. Flash

`deploy.py` does three steps: a reset, one batched `mpremote` copy, then a reset.

```bash
python3 tools/deploy.py /dev/cu.usbmodemXXX --type wand -y 2>&1 | grep -vE "^\s+(\\$|/|File)|^\s{4}" | tail -4
```

- To flash several ports in parallel, run one deploy per port in the background, prefix each
  output line with the port, and `wait`. Report each port as soon as it finishes: the user swaps
  the next device onto that port right away.
- `--type icon --code-only` skips `icons/` when they are already on the Icon Display.
- **Broadcast Box (M5/UIFlow): don't use `deploy.py`.** Its first reset made both Boxes drop off
  USB (Errno 6). Instead, copy into the running Box with one `resume` call, writing to
  `:/flash/...`, then do a plain reset:
  `python3 -m mpremote connect $P resume fs cp f1 :/flash/f1 + fs cp f2 :/flash/f2 ...`, then
  `python3 -m mpremote connect $P reset`.
- Every manual `mpremote` `fs` or `exec` call needs `resume`, or mpremote soft-resets the board
  and the app starts up again.

## 3. When it fails with "could not enter raw repl"

The device is running a program that ignores Ctrl-C. On wands this is the old PlaygroundV5
firmware, which prints `{"type": "heartbeat"}` lines.

1. **Don't write your own break-in script.** The user has told agents to stop.
2. Ask the user to delete `main.py` in Thonny, and `boot.py` too if it starts the app. Then they
   quit Thonny with Cmd-Q.
3. **Deleting the file doesn't stop the program that is already running.** The device needs a
   reset (`mpremote connect $P reset`) before a fresh deploy can get in. Check this with a short
   boot capture: `python3 tools/serial_monitor.py <port> 10`. If the PlaygroundV5 banner still
   appears, the deletion didn't take.
4. If the user asks for a break-in, use only the official one:
   `python3 tools/wand_breakin.py <port> --rm main.py`. It exits 2 on failure. It does not work
   on the old firmware, which has no boot countdown.
5. **Guru Meditation Error** at boot means the device crashes before Python runs, so no copy can
   succeed. Stop and report it. It may need its MicroPython firmware reflashed.

## 4. After each device

1. Read the MAC:
   `python3 -m mpremote connect $P resume exec "import network;print(network.WLAN().config('mac').hex(':'))"`.
   If heartbeat lines come back instead, the old program is still running (see section 3).
2. Optionally capture a boot log with `tools/serial_monitor.py`. Report what the log shows, never
   that the device "works".
3. **Record the device in `DEVICE_VERSIONS.md`**, in its type's section. Use one row per MAC and
   update an existing row instead of adding a second one. Fill in the commit, the date, and the
   config for wands: `deploy.py` copies the repo `hubtype.py` (black diffuser). If the hardware
   type is unknown, mark it unconfirmed.
4. MACs belong only in `DEVICE_VERSIONS.md` and logs, never in steps written for the user.
   Identify devices by port.

## 5. Reporting to the user

- One line per port: done, or failed with the error line from the log.
- Say what is waiting on the user (delete `main.py`, quit Thonny, close a Chrome tab), and say
  what you did not check (for example, no boot log was captured).
