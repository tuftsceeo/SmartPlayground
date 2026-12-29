# Super splat companion: what depends on this folder

Paths start at `Bag3/Code/`. Experiment: a design study, simulations and bench tests of the Splat driver. No device firmware is here, and nothing here is taught to the chatbot.

- **Planned (Jenn, 2026-12-29):** the Splat control bar (12 Splats) replaces the old Splat companion once it has been tested. This folder is the study behind that bar, not the old companion, which is `SplatCompanions/`. The bar is on branch claude/splat-control-bar, not merged and not yet through its hardware test.
- **Docs:** `Experiments/SuperSplatCompanion/README.md`, `Experiments/SuperSplatCompanion/DRIVER_FIX_PLAN.md`, `Experiments/SuperSplatCompanion/bench/README.md`, `known_issues/2026-12-22-splat-driver-missed-input.md`
- The driver under test is `SplatCompanions/lib/`, never a copy here. `Experiments/SuperSplatCompanion/bench/ab_test.py` takes its old and new versions from git.
- If you change `SplatCompanions/lib/ble_splat.py`, `SplatCompanions/lib/splat_link.py`, `SplatCompanions/lib/splat_api.py`, `SplatCompanions/lib/splat_hub.py`: check `Experiments/SuperSplatCompanion/bench/splat_bench.py`, `Experiments/SuperSplatCompanion/bench/c6_tester.py`, `Experiments/SuperSplatCompanion/bench/ab_test.py`, `Experiments/SuperSplatCompanion/tools/tapsim.py`, `Experiments/SuperSplatCompanion/tools/loopsim.py`
- If you change `Experiments/SuperSplatCompanion/bench/`: run `Experiments/SuperSplatCompanion/bench/run_tests.py`
- `Experiments/SuperSplatCompanion/bench/runs/` holds records of past runs: never edit them.
