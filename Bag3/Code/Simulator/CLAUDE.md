# Simulator: what depends on this folder

Paths start at `Bag3/Code/`. ChatBroadcast's preview, CoderKit and the room test run this code.

- **Chatbot:** `ChatBroadcast/knowledge/simulator.md`
- **Docs:** `Simulator/README.md`
- `Simulator/vendor/` is copied from the device folders: never edit it by hand, run `Simulator/tools/sync_sources.py`.
- If you change `Simulator/py/`: check `ChatBroadcast/knowledge/simulator.md`, `DemoGames/tests/run.sh`
- If you change `Simulator/py/runtime.py`: check `Wand Module/main.py`
- If you change `Simulator/py/icon_host.py`: check `Stations/IconDisplay/main.py`, `ChatBroadcast/knowledge/devices/icon_display.md`
- If you change `Simulator/py/companion_host.py`: check `SplatCompanions/main.py`
- If you change `Simulator/js/`, `Simulator/sim-room.js`: check `ChatBroadcast/js/app.js`, `CoderKit/sim.js`
