# Traffic light station: what depends on this folder

Paths start at `Bag3/Code/`. Experiment, hardware r22: first draft, simulated tests only, never run on a real board.

- Every number and default is in `Experiments/TrafficLight/lib/tl_config.py`. Only `Experiments/TrafficLight/lib/lights.py` may write to the LED chain: it holds the 2.4 A limit and the 3-flash limit.
- If you change `Experiments/TrafficLight/lib/lights.py`, `Experiments/TrafficLight/lib/buttons.py`: check `Experiments/TrafficLight/tests/test_lights.py`, `Experiments/TrafficLight/tests/test_buttons.py`
- If you change `Experiments/TrafficLight/lib/tl_config.py`, `Experiments/TrafficLight/lib/traffic.py`: check `Experiments/TrafficLight/tests/test_traffic.py`, `Experiments/TrafficLight/tools/render_states.py` (redraws `Experiments/TrafficLight/pictures/`)
- If you change `Experiments/TrafficLight/main.py`, `Experiments/TrafficLight/lib/cards.py`, `Experiments/TrafficLight/boot.py`: check `Experiments/TrafficLight/tests/test_station.py`, `Stations/IconDisplay/main.py` (same boot order and game contract)
- If you change `Experiments/TrafficLight/lib/light_msg.py`, `Experiments/TrafficLight/games/`: check `Experiments/TrafficLight/tests/test_messages.py`, `Experiments/TrafficLight/tests/test_games.py`
- If you change `Experiments/TrafficLight/bench/bench.py`: check `Experiments/TrafficLight/tests/test_bench.py`
- Status and the changes other devices need: `docs_and_design/2026-12-traffic-light/status.md`
- Hand copies from `Stations/IconDisplay/lib/`: espnow_manager, espnow_code, game_store, game_slots (its BUILTIN is empty here), device_cfg, nfc_reader, nfc_detect, pn532, fsinfo, hubtype (has a traffic_light entry here). The rest are identical.
