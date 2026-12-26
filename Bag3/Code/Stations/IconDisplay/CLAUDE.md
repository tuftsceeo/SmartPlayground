# Icon display: what depends on this folder

Paths start at `Bag3/Code/`. Update this note and `ChatBroadcast/knowledge/PENDING.md` in the same commit as a behavior change.

- **Chatbot:** `ChatBroadcast/knowledge/devices/icon_display.md`, `ChatBroadcast/knowledge/game_patterns.md`, `ChatBroadcast/knowledge/troubleshooting.md`
- **Docs:** `Stations/IconDisplay/README.md`, `DEVICE_VERSIONS.md`, `known_issues/README.md`
- If you change `Stations/IconDisplay/main.py`: check `ChatBroadcast/knowledge/devices/icon_display.md`, `ChatBroadcast/knowledge/troubleshooting.md`, `ChatBroadcast/js/roles.js`, `ChatBroadcast/js/upload.js`, `Simulator/py/icon_host.py`
- If you change `Stations/IconDisplay/lib/idle_fx.py`, `Stations/IconDisplay/lib/espnow_code.py`: check `ChatBroadcast/knowledge/troubleshooting.md`, `Wand Module/lib/espnow_code.py`
- If you change `Stations/IconDisplay/lib/display_station.py`: check `ChatBroadcast/knowledge/devices/icon_display.md`, `ChatBroadcast/js/upload.js`
- If you change `Stations/IconDisplay/lib/draw16.py`, `Stations/IconDisplay/lib/chart16.py`, `Stations/IconDisplay/lib/shapes.py`, `Stations/IconDisplay/icon_matrix.py`: check `ChatBroadcast/knowledge/devices/icon_display.md`, `Simulator/tools/sync_sources.py`
- If you change `Stations/IconDisplay/lib/display_tags.py`: check `Wand Module/lib/game_tags.py`, `ChatBroadcast/knowledge/platform.md`
- If you change `Stations/IconDisplay/icons/`: check `ChatBroadcast/tools/sync_icons.py`, `IconEditor/README.md`
- If you change `Stations/IconDisplay/lib/espnow_manager.py`: check `Wand Module/lib/espnow_manager.py`, `ChatBroadcast/knowledge/platform.md`
