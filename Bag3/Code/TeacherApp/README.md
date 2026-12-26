# TeacherApp

The merged teacher app: make, send and run Bag3 games in one place. Beta; not used by teachers.

- **Started as a copy** of `ChatBroadcast/` at design-2 `16d69238`. ChatBroadcast is unchanged and still works. Left out of the copy: `bak/`, the Illustrator (`.ai`) sources and `design-2-progress.md`.
- **Plan and status:** `docs_and_design/2026-12-24-parallel/teacher-app-plan.md` and `teacher-app.md`.
- **Hub connection:** `js/hubConnection.js` owns the port and its state; screens subscribe with `app.hub.on()` and never open a port. Refresh, unplug, replug and a second tab recover. Tested with a pretend hub only.

- **Play page:** `js/play.js` starts and stops games on chosen devices through the teacher hub. It lists games on the hub, games devices already hold, and the wand's built-in games (`js/builtinGames.js`; `tools/play_test.mjs` checks them against `Wand Module/main.py`).
- **App version:** `js/version.js`, a date set by hand, shown in the "..." menu.

## Open it

Serve `Bag3/Code/` (the app loads the Simulator and Icon Maker from beside this folder), then open the page in Chrome or Edge:

```bash
cd Bag3/Code && python3 -m http.server 8000
```

http://localhost:8000/TeacherApp/

## Two copies to keep in step

`knowledge/`, `js/prompt/`, `js/roles.js` and `js/upload.js` are unedited copies of ChatBroadcast's. Knowledge Sync changes them there. Do not edit them here. After its branch is merged, copy them again from `Bag3/Code/`:

```bash
python3 TeacherApp/tools/copy_knowledge.py
```

`--check` lists differences and changes nothing.

The Icon Maker and the Simulator still read ChatBroadcast's icon list and send checks, not this folder's.

## Tests

From `TeacherApp/`, one script at a time: `node tools/<name>_test.mjs`. All use a pretend hub; none touch hardware. Run these too, they do not end in `_test`: `tag_maker_screens.mjs`, `distribute_screens.mjs`, `preview_no_wand.mjs`, `chat_ui_smoke.mjs`, `check_tags.mjs`.
