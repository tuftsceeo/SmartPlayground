# Rule Board: what depends on this folder

Paths start at `Bag3/Code/`. NOT TESTED ON HARDWARE. Read `DESIGN.md` first, `README.md` to run it.

- **Uses, unedited:** `gather.py` lists the shared files. If you change one there, run the tests in `README.md`.
- If you change `wand/`, `board/`, `fakes/` or `web/`: rebuild with `web/build.py`.
- If you change an input, output or range: check `board/rules.py`, `board/pictures.py`, `wand/ruleboard.py` and `web/template.html`.
- If you change a message or tag text: check `DESIGN.md` and `docs_and_design/2026-12-24-parallel/rule-board.md`.
- **Splats as an output:** wait for `SplatControlBar/SPEC.md` (branch `claude/splat-control-bar`).
