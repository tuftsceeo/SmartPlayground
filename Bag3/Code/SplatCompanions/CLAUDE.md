# Splat Companion: what depends on this folder

Paths start at `Bag3/Code/`. Update this note and `ChatBroadcast/knowledge/PENDING.md` in the same commit as a behavior change.

- **Planned (Jenn, 2026-12-29):** the Splat control bar (12 Splats) replaces the Splat companion, both this one-Splat version and the older four-Splat `Stations/SplatCompanion/`, once the bar has been tested. Until then this is the current companion. The bar is on branch claude/splat-control-bar, not merged.
- **Chatbot:** `ChatBroadcast/knowledge/devices/splat.md`, `ChatBroadcast/knowledge/game_patterns.md`, `ChatBroadcast/knowledge/game_types.md`
- **Docs:** `SplatCompanions/README.md`, `DEVICE_VERSIONS.md`, `known_issues/README.md`
- If you change `SplatCompanions/main.py`, `SplatCompanions/mini_splat.py`: check `ChatBroadcast/knowledge/devices/splat.md`, `ChatBroadcast/knowledge/troubleshooting.md`, `ChatBroadcast/js/roles.js`, `ChatBroadcast/js/splat/splatGameCheck.js`, `Simulator/py/companion_host.py`
- If you change `SplatCompanions/lib/splat_api.py`: check `ChatBroadcast/knowledge/devices/splat.md`, `Wand Module/lib/splat_api.py`, `ChatBroadcast/js/splat/splatActionCheck.js`, `ChatBroadcast/tools/sync_splat_actions.py`, `Simulator/tools/sync_sources.py`
- If you change `SplatCompanions/lib/ble_splat.py`, `SplatCompanions/lib/splat_link.py`, `SplatCompanions/lib/splat_hub.py`: check `ChatBroadcast/knowledge/devices/splat.md`, `lib/ble_splat.py`, `Simulator/py/shims/splat_hub.py`
- If you change `SplatCompanions/splat_piano.py`: check `ChatBroadcast/examples/splat_piano.py`, `ChatBroadcast/js/examples.js`, `ChatBroadcast/knowledge/game_patterns.md`
- If you change `SplatCompanions/lib/espnow_manager.py`: check `ChatBroadcast/knowledge/platform.md`, `Wand Module/lib/espnow_manager.py`
