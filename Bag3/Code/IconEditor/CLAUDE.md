# Icon Maker and icon tools: what depends on this folder

Paths start at `Bag3/Code/`. ChatBroadcast embeds `IconEditor/webapp/`.

- **Docs:** `IconEditor/README.md`, `IconEditor/webapp/README.md`
- If you change `IconEditor/webapp/`: check `ChatBroadcast/js/app.js`
- If you change `IconEditor/icons/`: check `Stations/IconDisplay/icons/`, `ChatBroadcast/tools/sync_icons.py`
- If an icon a game can name is added or removed: check `ChatBroadcast/js/ledicons/defaultIcons.js`, `ChatBroadcast/knowledge/devices/icon_display.md`
