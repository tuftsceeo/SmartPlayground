# hw_bench report, 2026-12-04 (local hardware agent)
Devices: wand B4:3A:45:8A:97:58 (port 101), wand B4:3A:45:8A:8F:D8 (port 1101), Dial 3C:DC:75:EE:50:94 (port 3101).
All scripts ran from RAM; nothing was written to a device. Details and logs: NOTES.md, logs/.
- **H1:** Dial = `dbb274ea` for every DIAL_FILES entry. Wands = `de3404fe` except local `lib/hubtype.py`; `lib/game_tags.py` is behind `dbb274ea` (expected).
- **H2 (IDF largest free block):** no device's boot log has a pre-radio figure: the wand's `MEM after-imports` line (172032 B) prints after main.py's radio prewarm (main.py:16-33). Wands after boot: 172032 B, unchanged after 50 resets. Dial: no pre-radio figure in its boot log; after boot its 240 KB DRAM region has 2236 B free, largest 1536 B (minfree 216).
- **H3 (75 min, 22500 pings/peer, 5 Hz):** wand 1101 lost 138 (0.61%), Dial lost 160 (0.71%); the log shows every loss in the first ~15 min (counts unchanged from t=900-1200 s) and no responder reset (both echo logs run to t=4500 s). Avg RTT 61 / 42 ms (includes test-loop overhead).
- **H4:** Dial 20/20 boots reached the main loop (3 resets took 62 s to break in). Wands 50/50 and 49/50: each log shows one boot with `NFC: RuntimeError: Bad ACK` (pn532 `_read_ack`), then a ROM banner (rst:0xc), then boot complete; the 1101 miss is an `mpremote reset` that failed (wand kept running). No beep lines.
- **H5:** skipped. Neither wand is the planned spare B4:3A:45:8A:9F:84 and no other spare was named.
- **End check:** all three devices hash-identical to their own H1 baseline; after reset each log shows heartbeats and no traceback.
- **For cloud to fold in:** the NFC Bad ACK at boot followed by a restart (wand, 1 in 50 quick resets on each) may be worth a known-issue note. The Dial's near-empty DRAM after boot and the 62 s break-ins are worth comparing with the AP memory-order note.
- **Test-setup lessons:** after Ctrl-C a RAM script must restore ESP-NOW rxbuf=4096 or loss is ~95%; and a status push that rebases the worktree replaces open log files, so long-running logs belong outside the worktree.
