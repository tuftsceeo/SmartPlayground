# Demo games (2026-12 demo)

Four games written the way ChatBroadcast generates them (`knowledge/platform.md` and
`knowledge/devices/*.md`): `<slug>.py` for the wand, `<slug>_icon.py` for the icon display,
`<slug>_splat.py` for each Splat companion. Tag-based and deterministic; no lobby.

| Slug | Devices | Cards |
|---|---|---|
| `hotpotato` | wands | `potato` |
| `twodisplays` | wand + 2 icon displays | `day`, `night` |
| `splatgame` | wand + Splats | `red`, `green`, `blue` |
| `vote` | wands + 1 icon display | `apple`, `banana`, `newvote` |

Checked with `python -m py_compile`, ChatBroadcast's `validateGameCode` (Splat/lobby checks,
`unknownSplatActionsIn`), icon names against `js/ledicons/defaultIcons.js`, and headless runs in
the Simulator's CPython harness (wand runtime, icon host, companion host). Not run on hardware.

Run all checks: `sh Bag3/Code/DemoGames/tests/run.sh` (needs node and pytest-asyncio).
