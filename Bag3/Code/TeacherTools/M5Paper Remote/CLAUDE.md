# M5Paper Remote: what depends on this folder

Paths start at `Bag3/Code/`. The chatbot is not taught about this device.

- **Docs:** `TeacherTools/M5Paper Remote/README.md`, `DEVICE_VERSIONS.md`
- If you change `TeacherTools/M5Paper Remote/espnow_manager.py`: check `Wand Module/lib/espnow_manager.py`
- If you change `TeacherTools/M5Paper Remote/game_tags.py`, `TeacherTools/M5Paper Remote/config.py`: check `Wand Module/lib/game_tags.py`
- If you change `TeacherTools/M5Paper Remote/remote_games.py`: check `TeacherTools/BroadcastDial/BDialFirmware/fleet.py`
