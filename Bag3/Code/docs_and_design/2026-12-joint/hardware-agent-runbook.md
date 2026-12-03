# Hardware agent runbook — joint plan (final phase)

For the **local** Claude Code session on the user's computer, which has USB access to the devices.
Run order, who does each part, and USB port use: [hardware-run-plan.md](hardware-run-plan.md).
Use it together with [hardware-run.md](hardware-run.md) (the user's 13 steps) and
[hardware-run-companion.md](hardware-run-companion.md) (the companion steps).

## Your role
You assist the user through the hardware run of staging branch `joint-claim-splat`. You flash,
deploy, capture serial logs, run bench scripts, and record results. **The user handles the devices
and reports what they see.** You report what logs show.

Why this run matters: classroom testing on 11-18 showed three problems:
- teachers could not identify devices (the device list showed 12, then 2, then 5 devices);
- Find Me ended children's games;
- lobbies and the Splat host role confused everyone.
Every fix has passed off-device tests only. This run is the first time any of it meets hardware.

## Rules
1. **Before any USB step**, read `Bag3/Code/HARDWARE_PROTOCOL.md` and load the
   `bag3-hardware-protocol` skill.
   - Every `mpremote` call uses `resume`.
   - M5 boards (Dial, Box) write under `/flash/`.
   - Ask the user which port is which device before opening it.
2. **Report what you read as "the log shows" and what the user saw as "you reported."** Never claim
   a device did something the user didn't report.
3. **The user is busy.** Give one step at a time, in a few words. Say where you are ("step 6 of
   13"). Don't hand them long text.
4. **Record everything** under `Bag3/Code/Experiments/JointPlanHardwareRun/` (the Bag3 rule for
   test results):
   - `results.md`: each step's outcome and the user's notes;
   - `logs/`: raw serial logs, with the device and step in each file name;
   - any bench scripts you write.
   Commit and push to a new branch, `joint-hw-run`, made from `joint-claim-splat`. Never push to
   `joint-claim-splat` or `Chat_to_Tap_Doggle`.
5. **Diagnose; don't patch the design.**
   - On a failure, collect the evidence below and classify it.
   - With the user's OK you may make a small, clearly local fix on `joint-hw-run`, for example a
     wrong pin or a typo, and re-test.
   - Anything touching message formats, the claim or classroom rules, or more than one tree goes
     to the oversight session (session `session_014nmW9kwgyGouF7rfbCkBXr`) through the user, with
     your evidence. Oversight routes it to the session that owns the code.
6. **Keep going when a step fails**, unless it blocks the steps after it (see each step). Mark it
   FAIL, note it, and move on.
7. **Save the account's usage.** It is near its weekly limit. Don't re-read large files you've
   already read, and prefer short commands.

## Setup (before step 1)
1. `git fetch origin && git checkout joint-claim-splat && git pull`. Record the commit hash in
   `results.md`.
2. Serve the repo locally so ChatBroadcast and the Flasher run from staging, not the hosted copies:
   `python3 -m http.server 8000` from the repo root. Then open:
   - ChatBroadcast: `http://localhost:8000/Bag3/Code/ChatBroadcast/index.html`
   - Flasher: `http://localhost:8000/Live_Page/Flasher/index.html`
   Web Serial works on `localhost` in Chrome.
3. Record each XIAO board's MicroPython version (wands, Icon Display, companion):
   `mpremote connect <port> resume exec "import os; print(os.uname())"`. Corrected 2026-12-03:
   - **v1.27 or v1.28: go ahead.** `wand_main.mpy` is bytecode-only (`.mpy` version 6, no native
     code), which both load. A failed load shows as `incompatible .mpy` in the boot log.
   - **v1.29 on a wand or the Icon Display: go ahead, after a backup.** The v1.29 failure was
     Bluetooth to several Splats (`known_issues/2026-11-12-splat-host-v129-firmware.md`), and wands
     no longer use Bluetooth. Before copying, save the board's current files under `backups/<label>/`
     so it can be restored. If the boot log shows `incompatible .mpy`, record FAIL, restore the backup
     and tell oversight. Record the version either way: v1.29 wands are in use.
   - **v1.29 or later on the companion: stop and ask the user** (it uses Splat Bluetooth).
   - **Companion on v1.27:** its one-Splat Bluetooth link was proven only on v1.28. Go ahead; if the
     Splat won't link, the version is the first suspect.
   - The controllers (Dial, Box) run UIFlow2 builds from `.py` source; their version doesn't matter.
   - Flashing MicroPython itself is the user's call.
4. Ask the user the two open questions in hardware-run.md ("Questions to settle") and record the
   answers.

## Visual check of the web pages (do this during setup; no hardware needed)
The cloud sessions couldn't see these views (behind the app's login, or never rendered). With the
user logged in to ChatBroadcast, take screenshots and check them against the rest of the app:
- the device list's **Mine / Not assigned / Other controller** headings, the edit pop-up (any
  shape, 12 colours), and a "Needs update" row;
- the code drawer's new **Splat code** tab, next to Wand code and Display code;
- the "Other classes nearby?" choice chips during game creation (step 12);
- the Simulator's companion panel, when a game has a Splat file;
- the Flasher's **Splat Companion** card (the cloud check looked fine).

Note anything that breaks the app's look: fonts, colours, spacing, button styles, or text over 5
words per instruction.

## Failure playbook
Work in the order of hardware-run-plan.md; its R and C tags are the step numbers used here. For each step: the likely failures, what to collect, and what
to do.

### Steps 1–2: flashing
| Likely failure | Collect | Do |
|---|---|---|
| Dial or Box deploy fails with `Errno 6 Device not configured` | the command and its output | Re-run with `resume` and `/flash/` paths (HARDWARE_PROTOCOL.md). |
| Box or Dial boot loop, or `WiFi Out of Memory` at boot | boot serial log | Most likely the memory-order rule broken by new module-scope content. `git diff Chat_to_Tap_Doggle -- <tree>/code_link.py` should be empty. **Blocks.** Send to oversight. |
| Wand fails at boot with `ImportError` or `incompatible .mpy` | boot log | Check the boot log for `incompatible .mpy`, and that `device_cfg.py` reached the board (`fs ls`). Missing file: Flasher manifest issue, send to oversight. Version mismatch: ask the user. **Blocks** that wand. |
| Wand boot shows `ESP-NOW init failed` or no radio | boot log | Memory order: `device_cfg` must be imported after `enow.init()`. **Blocks.** Send to oversight. |
| The Flasher shows no Splat Companion card | screenshot | ChatBroadcast or the Flasher was opened from the hosted page instead of `localhost`. |

### Step 3: write claim tags
| Likely failure | Collect | Do |
|---|---|---|
| No "claim" entry in Utility Tags | controller serial log | Check the deploy copied `bbox_server.py` / `bdial_server.py`. |
| Write fails | the log | Try another tag type. NTAG21x is the known-good type. Note the tag type. |
| Dial with the NFC Tag 2 Click: "write" loads the Click instead of a tag | — | Expected (emulated tag). For the claim, the device taps the Dial itself. |

### Step 4: claim devices
| Likely failure | Collect | Do |
|---|---|---|
| No check mark or beep on the wand | wand serial log while tapping | The log should show `Claimed by controller xxxx`. If the tag reads but nothing happens, read the tag text with the controller's Read function (it should be `claim@<4 hex digits>`). If the text is right, it's a firmware bug: send to oversight. |
| The claim doesn't survive a restart | `mpremote resume exec "print(open('/device.json').read())"` | Write failure: send to oversight. |

### Steps 5–6: device list and rescan storm (the 11-18 problem)
| Likely failure | Collect | Do |
|---|---|---|
| A device missing from the list | that device's log while scanning | Look for `broadcast err`: a status reply over 250 bytes. Check the controller's serial JSON for the `status_report`. Send to oversight with the device's game list (`g`). |
| A device under the wrong heading | the `status_report` line (`cls`) and the controller's `identity` `host_id` | Must match exactly (4 lowercase hex). A case mismatch is an app bug. |
| Old wand not marked "Needs update" | screenshot | Its status reply has no `v`, so it should be marked. If not, it's an app bug: send to oversight, not blocking. Expected: a wand on current pre-plan firmware is still selectable; only firmware from before game slots (no game list in its reply) is greyed out, because its downloaded games fail to start. |
| Storm drops devices | run the 11-18 bench script against controller A: `docs_and_design/2026-11-18-multi-controller-bench/runner.py`, then `analyze.py` (its slot column uses the old formula and is now meaningless; the per-window device counts still apply) | Off-device, 17 of 17 devices answered with 8 pollers. Record min/median/max devices per window. **Pass** if the median is all devices and the minimum is at most one short. Otherwise, collect logs from two missing devices and send to oversight. Radio collisions weren't simulated. |

### Steps 7–8: Find Me and edit
| Likely failure | Collect | Do |
|---|---|---|
| The game doesn't come back after Find Me | wand log | Look for a `start_game` arriving during Find Me: it is deliberately allowed to win. Otherwise send to oversight. |
| Find Me restarts 3 times | wand log | The repeat-copy guard failed: send to oversight. |
| Find Me offered for another controller's device | screenshot | App bug: send to oversight. |
| Edit not applied | wand log (`set_config refused`) and controller log (`acked`) | Refused: compare the `cls` in the message and on the device. Not acked: the unicast failed, so retry once, then send to oversight. |
| Nickname or shape unreadable on the 5×5 | what the user reported | UX note. Not a failure. |

### Step 9: Splat companion
Follow hardware-run-companion.md. Extra likely failures:

| Likely failure | Collect | Do |
|---|---|---|
| No Splat link (light 2 keeps blinking amber) | companion log | Check the MicroPython version (proven on v1.28.0) and the Splat's power. The first Splat found is saved to `/splat_mac.txt`; delete the file to re-pair. |
| Lights wrong or dark | log | Unconfirmed hardware assumptions: 3 NeoPixels on GPIO20, battery gauge at I2C 0x36. Ask the user what's fitted. You may fix pin numbers on `joint-hw-run` with their OK. |
| A wand's sticker tap does nothing | wand log (3 `splat_join` sends) and companion log | Check the sticker's text is `splat-<12 hex>` and matches the companion's saved Splat. If the companion never logs it, check range: Bluetooth and ESP-NOW share one radio. |
| Step 8 game download | — | Copy `SplatCompanions/tests/games/splatping.py` and `splatping_splat.py` to controller A's `/flash/games/` with mpremote (`resume`), then restart A. This is S2's open request to the user. |

### Step 10: old wand still works
| Likely failure | Collect | Do |
|---|---|---|
| The old wand ignores a game card or Distribute | old wand log | It should ignore unknown keys (`cls`). If a `code_push` with `cls` is dropped, it's a compatibility bug. **High priority:** send to oversight. |
| Find Me on the old wand ends its game | — | Expected: old firmware. Not a failure. |

### Steps 11–13: card start, class-only, controller start
| Likely failure | Collect | Do |
|---|---|---|
| No red X for an uninstalled game | wand log | Note the card text; built-in names behave differently from pulled slugs. Send to oversight. |
| ChatBroadcast doesn't ask "Other classes nearby?" | screenshot | It asks only when devices message each other. Ask for a game where wands signal each other. |
| Class-only game leaks between classes | the generated code (does it contain `CLASS_ONLY = True`?) and both wands' logs | Line missing: a prompt issue, send to oversight. Line present but leaking: a firmware bug, send to oversight. |
| "Start on N" starts nothing | controller reply (`acked` list) and wand log | The game must be installed on the wand. Unacked: a unicast problem. |

## Reporting
- **During the run:** one line per step to the user: PASS or FAIL, plus three words.
- **At the end:** a short summary for the user to paste to oversight:
  - the commit tested;
  - steps passed and failed;
  - for each failure: the evidence file, your classification (firmware, app, hardware assumption,
    or test step), and whether it blocks sign-off;
  - the visual-check notes with screenshot paths;
  - the `joint-hw-run` branch name.
