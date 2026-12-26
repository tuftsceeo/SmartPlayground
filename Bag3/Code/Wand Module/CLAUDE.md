# Wand: what depends on this folder

Paths start at `Bag3/Code/`. Update this note and `ChatBroadcast/knowledge/PENDING.md` in the same commit as a behavior change.

- **Chatbot:** `ChatBroadcast/knowledge/devices/wand.md`, `ChatBroadcast/knowledge/platform.md`, `ChatBroadcast/knowledge/game_patterns.md`, `ChatBroadcast/knowledge/game_types.md`, `ChatBroadcast/knowledge/troubleshooting.md`
- **Docs:** `Wand Module/README.md`, `DEVICE_VERSIONS.md`, `known_issues/README.md`
- If you change `Wand Module/main.py`: check `ChatBroadcast/knowledge/devices/wand.md`, `ChatBroadcast/knowledge/platform.md`, `ChatBroadcast/knowledge/troubleshooting.md`, `ChatBroadcast/js/roles.js`, `ChatBroadcast/js/upload.js`, `Simulator/py/runtime.py`, `ChatBroadcast/tools/sync_shapes5.py`
- If you change `Wand Module/lib/espnow_manager.py`: check `ChatBroadcast/knowledge/platform.md`, `Stations/IconDisplay/lib/espnow_manager.py`, `SplatCompanions/lib/espnow_manager.py`, `TeacherTools/StickS3Narrator/espnow_manager.py`, `Simulator/tools/sync_sources.py`
- If you change `Wand Module/lib/espnow_code.py`, `Wand Module/lib/game_slots.py`: check `ChatBroadcast/knowledge/troubleshooting.md`, `Stations/IconDisplay/lib/espnow_code.py`, `SplatCompanions/lib/espnow_code.py`
- If you change `Wand Module/lib/game_tags.py`: check `tools/check_game_tags.py`, `ChatBroadcast/js/gameName.js`, `ChatBroadcast/knowledge/platform.md`
- If you change `Wand Module/lib/nfc_reader.py`: check `ChatBroadcast/knowledge/devices/wand.md`, `Simulator/py/devices/nfc_reader.py`
- If you change `Wand Module/lib/leds.py`, `Wand Module/lib/brightness.py`, `Wand Module/lib/buzzer.py`, `Wand Module/lib/signals.py`: check `ChatBroadcast/knowledge/devices/wand.md`, `ChatBroadcast/knowledge/troubleshooting.md`, `ChatBroadcast/tools/sync_shapes5.py`, `Simulator/tools/sync_sources.py`
- If you change `Wand Module/lib/splat_api.py`: check `ChatBroadcast/tools/sync_splat_actions.py`, `SplatCompanions/lib/splat_api.py`
