# D1 / D2 determination run — 2026-12-05 (times UTC)

- **App served from:** `sp-sept` worktree, detached at `origin/September_2026` **915e92de9e2b0ab7762b9c86c64b3873f48d1f2e**, `python3 -m http.server 8000`, URL `http://localhost:8000/Live_Page/ChatBroadcast/`.
- **Report checkout:** `hw-send-hang-1205` at 0cdeec2f (before this commit).
- **Devices:** Dial 10:51:DB:56:00:4C on 3101 (`code_sender.py` 7d456803, unchanged), wand B4:3A:45:8A:96:94 on 1101, wand B4:3A:45:8A:36:F4 on 101. Ports confirmed by the user.
- **Method (as C-R):** DOM clicks from `javascript_tool`; reboot through the app's own BboxLink instance (capture-only wrap of `BboxLink.prototype._emit`); serial pane lines accumulated by polling `#serial-log-text` every 200 ms; sends via Teacher hub → Games → Distribute.
- **Wand logs:** read-only `serial_monitor.py` captures `D_wand_1101.txt`, `D_wand_101.txt`, started 17:40:23 (offsets in those files are seconds from 17:40:23, ±1 s).

**Deviations:**
- **Stale wand captures:** two `serial_monitor.py` captures from 14:36:39, still holding 1101 and 101, were stopped with the user's OK before the run.
- **Server:** the http.server on 8000 was restarted from `sp-sept` on the user's instruction. The first URL served the stale Nov-18 `Live_Page/ChatBroadcast`.
- **Game B upload:** game B = gallery example **Rainbow**, uploaded unchanged ("Use as-is → send") as `my_rainbow` (4627 B) at 17:45:46, before the D1 reboot. Send-check passed. Each D1 send is then a Distribute of a game already on the Dial.
- **Tab B:** tab B was opened only for D2, so it could not touch the port during D1. That meant asking the user for a second unlock.
- **Tab B console:** tab B's load-time console lines were not captured (extension tracking showed none for the load).

## D1

Boot 1: hard reboot 17:46:32.767 (`bye`), identity 17:46:40.091, heartbeat 17:46:50.145 `up` 16147. Tab came back live with no reload.

| Send | Game | Send clicked | 96:94 bar | 36:F4 bar | 96:94 `pull` | 36:F4 `pull` | NO_MEM | Traceback / queue full | Max HB gap | Overlay |
|---|---|---|---|---|---|---|---|---|---|---|
| D1a (first since boot) | glow_shake | 17:47:37.532 | dbar-failed 100% "Failed" (title `stalled at chunk 0/8`) at 17:48:04 | dbar-failed 100% "Failed" (title `timeout`) at 17:48:11 | `result False`, why `stalled at chunk 0/8` (~17:47:43) | `result nohost`, why `null` (~17:47:44) | 24 | none | 6.21 s (17:47:53.326→17:47:59.535) | not closed by itself; up ≥ 90 s (to 17:49:07); X closed it 17:49:35, no console error |
| D1b (same game, no reboot) | glow_shake | 17:49:48.484 | dbar-done 100% "Ready" at 17:49:52 | dbar-done 100% "Ready" at 17:49:55 | `True`, why `""` (~17:49:50) | `True`, why `""` (~17:49:54) | 0 | none | 5.23 s | not closed by itself; up ≥ 90 s (to 17:51:18); X closed it 17:51:23, no error |
| D1c (different game) | my_rainbow | 17:51:31.766 → slot picker; slot 1 chosen 17:52:06.768 | dbar-done 100% "Ready" at 17:52:09 | dbar-done 100% "Ready" at 17:52:12 | `True`, why `""` (~17:52:08) | `True`, why `""` (~17:52:11) | 0 | none | 5.02 s | not closed by itself; up ≥ 60 s (still up 17:53:12); X closed it 17:53:18, no error |

- **D1c slot picker:** the app showed "2 wands are full — Each wand holds 3 games. Pick a slot to clear for My Rainbow." Slot 1 (oldest, removes Quiet Test on both) was chosen.
- **Steps not run:** D1d/D1e were not run (D1c green), and the boot was not repeated (D1a failed).
- **NO_MEM count:** counts `DROP  # code_link send failed: (-12391, 'ESP_ERR_ESPNOW_NO_MEM')` lines in the pane. The first was at 17:47:41.161 and the last at 17:49:04.712.
- **Wand 96:94 excerpt (D1a):** `[ENX] FAIL glow_shake.py: 1797 B total 5172 ms (offer 223, body 4906, verify 10) 0.4 KB/s body, gets=12 frames=0`.
- **Wand 36:F4 excerpt (D1a):** `[ENX] no sender answered code_req for 'glow_shake' (host '004c')`.
- **User reported:** on D1a, a red X and the red Wi‑Fi icon on the wands. Also, verbatim: "does not seem to freeze as much with fewer wands in the room (vs 30)".

**D1c: green.**

## D2

| Step | Time | lsof 3101 | Tab A | Tab B | Notes |
|---|---|---|---|---|---|
| Control: pre | 17:53:19 | Google 22951 fd 293u | Teacher hub ready | — | one tab |
| Control: hard reboot | 17:53:22.253 | — | — | — | identity 17:53:28.912, heartbeat 17:53:33.942 `up` 10456 |
| Control: +15 s | 17:53:39 | Google 22951 fd 204u | Teacher hub ready (live) | — | no reload needed |
| Test: B loaded | 17:53:52 | Google 22951 fd 204u | Teacher hub ready | pill "Device" (not connected) | load console not captured |
| Test: B unlocked | 17:54:45 | Google 22951 fd 204u | live, heartbeat 17:54:44 | "Device", no unlock prompt | never connected |
| Test: hard reboot from A | 17:54:56.586 | — | — | — | identity 17:55:03.071, heartbeat 17:55:08.100 |
| Test: +15 s | 17:55:15 | Google 22951 fd 299u | Teacher hub ready (live) | "Device" | see tab B lines below |
| Probe from A | 17:55:22.280 | — | — | — | `getPorts()` → 1 port `{usbProductId:33245, usbVendorId:12346}` readable=true; `open({baudRate:115200})` → `InvalidStateError: Failed to execute 'open' on 'SerialPort': The port is already open.` |
| Reload tab A | 17:55:24.401 | empty at 17:55:43 | lock screen | "Device" | see restore result below |
| Close tab B | 17:55:54 | empty at 17:55:59 | lock screen | closed | — |

- **Tab B lines after the reboot.** Pane: `WARN navigator.serial 'disconnect' event -- device went away`, `INFO navigator.serial 'connect' event`. Console 17:55:00: `[serial:info] navigator.serial 'connect' event`, `[WandCoder] +74509ms [device] navigator.serial connect event fired`. No `tryAutoReconnect` or `reopen` line.
- **Tab A restore after reload:** the page came up on "Welcome! Enter the magic code to get started. Unlock", with pill "Device" and no port open. No error text: neither "Teacher hub" nor "Broadcast Device" appeared. Not unlocked again by the agent; tab A left locked.

**D2: tab B didn't take the port.**
