# Traffic light station: what depends on this folder

Paths start at `Bag3/Code/`. Experiment, hardware r22: first draft, simulated tests only, never run on a real board.

- Every number and default is in `Experiments/TrafficLight/lib/tl_config.py`. Only `Experiments/TrafficLight/lib/lights.py` may write to the LED chain: it holds the 2.4 A limit and the 3-flash limit.
- If you change `Experiments/TrafficLight/lib/lights.py`, `Experiments/TrafficLight/lib/buttons.py`: check `Experiments/TrafficLight/tests/test_lights.py`, `Experiments/TrafficLight/tests/test_buttons.py`
- If you change `Experiments/TrafficLight/lib/tl_config.py`, `Experiments/TrafficLight/lib/traffic.py`: check `Experiments/TrafficLight/tests/test_traffic.py`, `Experiments/TrafficLight/tools/render_states.py` (redraws `Experiments/TrafficLight/pictures/`)
- If you change `Experiments/TrafficLight/main.py`, `Experiments/TrafficLight/lib/cards.py`, `Experiments/TrafficLight/boot.py`: check `Experiments/TrafficLight/tests/test_station.py`, `Stations/IconDisplay/main.py` (same boot order and game contract)
- Copies from `Stations/IconDisplay/lib/`, unchanged except `game_slots.py` (`BUILTIN`) and `hubtype.py` (the `traffic_light` entry): `espnow_manager.py`, `espnow_code.py`, `game_store.py`, `game_slots.py`, `device_cfg.py`, `nfc_reader.py`, `nfc_detect.py`, `pn532.py`, `fsinfo.py`, `hubtype.py`
