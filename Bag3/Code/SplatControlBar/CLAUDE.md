# Splat control bar: what depends on this folder

- The design: `SPEC.md`. If you change behavior here, change it there.
- Changes the bar needs in wands, hubs and ChatBroadcast: `CHANGES_NEEDED.md`. Knowledge Sync and Teacher App read it.
- How to write a bar game: `GAMES.md`. Bar games follow `games/template_bar.py`.
- `wand/splat_bar.py` is the wand's end of `lib/bar_relay.py`: change both together. It is a draft for `../Wand Module/lib/`.
- Shared code used from here, not copied: `../SplatCompanions/lib/`. After a change there, run `tests/test_*.py` here.
- The programs: `boards/main/main.py` and `boards/bluetooth/main.py` go to `/main.py`. `tests/test_boards.py` (seconds) and `tests/test_hour.py SEED` (minutes) run both together. The sharing rules one by one: `tests/test_rules.py`. In MicroPython on a computer: `tests/upy_boards.py`.
- Every setting: `lib/bar_config.py`. Both boards and the bench scripts load it.
- Bench scripts and their results: `bench/README.md`, `bench/LINK_LIMIT.md`.
- Custom firmware: `BUILD_FIRMWARE.md` and `firmware/`.
- Status and open needs: `../docs_and_design/2026-12-24-parallel/splat-bar.md`.
