# TeacherApp: what depends on this folder

Paths start at `Bag3/Code/`. Beta, started as a copy of ChatBroadcast. No other folder loads it. It loads the Simulator and Icon Maker in place.

- **Docs:** `TeacherApp/README.md`, `TeacherApp/REPLY_HANDLING.md`
- `TeacherApp/knowledge/`, `TeacherApp/js/prompt/`, `TeacherApp/js/roles.js` and `TeacherApp/js/upload.js` are copied from ChatBroadcast: never edit them here, run `TeacherApp/tools/copy_knowledge.py`.
- If you change `ChatBroadcast/knowledge/`, `ChatBroadcast/js/prompt/`, `ChatBroadcast/js/roles.js`, `ChatBroadcast/js/upload.js`: check `TeacherApp/tools/copy_knowledge.py`
- If you change another file that ChatBroadcast also has: check whether the change belongs in both. Some differ on purpose.
- If you change `TeacherApp/js/hubConnection.js`, `TeacherApp/js/play.js`, `TeacherApp/js/distribute.js`, `TeacherApp/js/tagMaker.js`, `TeacherApp/js/device/`: check `TeacherTools/BroadcastDial/BDialFirmware/bdial_server.py`, `TeacherTools/BroadcastBox/BBoxFirmware/bbox_server.py`
- If you change `Simulator/sim-room.js`, `IconEditor/webapp/`: check `TeacherApp/js/app.js`
- If you change `Stations/IconDisplay/icons/`: check `TeacherApp/tools/sync_icons.py`
- If you change `Wand Module/lib/splat_api.py`: check `TeacherApp/tools/sync_splat_actions.py`
- If a wand game or module is added or renamed: check `TeacherApp/js/builtinGames.js`, `TeacherApp/js/gameName.js`
