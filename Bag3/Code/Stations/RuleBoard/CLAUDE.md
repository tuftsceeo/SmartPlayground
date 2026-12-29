# Rule Board: what depends on this folder

Paths start at `Bag3/Code/`. NOT TESTED ON HARDWARE. Read `DESIGN.md` first, `README.md` to run it.

- **Uses, unedited:** `gather.py` lists the shared files. If you change one there, run the tests in `README.md`.
- **Archived:** `archive/html_prototype/`. Do not update it; the firmware tests use its `web/vendor/`.
- If you change an input, output or range: check `board/config.py`, `board/rules.py`, `board/pictures.py` and `wand/ruleboard.py`.
- If you change a message or tag text: check `DESIGN.md` and `docs_and_design/2026-12-24-parallel/rule-board.md`.
- **Splats as an output:** wait for `SplatControlBar/SPEC.md` (branch `claude/splat-control-bar`).
