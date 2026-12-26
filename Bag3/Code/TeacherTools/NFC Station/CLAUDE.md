# NFC Station: what depends on this folder

Paths start at `Bag3/Code/`. The chatbot is not taught about this device. `AGENTS.md` at the repo root lists the copies.

- **Docs:** `TeacherTools/NFC Station/README.md`
- If you change `TeacherTools/NFC Station/station.py`, `TeacherTools/NFC Station/station_ui.py`, `TeacherTools/NFC Station/text_entry.py`, `TeacherTools/NFC Station/dial_input.py`: check `TeacherTools/BroadcastDial/BDialFirmware/`
- If you change `TeacherTools/NFC Station/json_link.py`, `TeacherTools/NFC Station/main.py`: check `ChatBroadcast/js/device/nfcStationLink.js`, `ChatBroadcast/js/nfc.js`
- If you change `TeacherTools/NFC Station/game_tags.py`: check `tools/check_game_tags.py`
