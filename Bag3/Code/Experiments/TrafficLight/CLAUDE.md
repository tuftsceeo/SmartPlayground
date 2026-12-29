# Traffic light station: what depends on this folder

Paths start at `Bag3/Code/`. Experiment, hardware r22: first draft, simulated tests only, never run on a real board.

- Every number and default is in `Experiments/TrafficLight/lib/tl_config.py`. Only `Experiments/TrafficLight/lib/lights.py` may write to the LED chain: it holds the 2.4 A limit and the 3-flash limit.
- If you change `Experiments/TrafficLight/lib/lights.py`, `Experiments/TrafficLight/lib/buttons.py`: check `Experiments/TrafficLight/tests/test_lights.py`, `Experiments/TrafficLight/tests/test_buttons.py`
- If you change `Experiments/TrafficLight/lib/tl_config.py`, `Experiments/TrafficLight/lib/traffic.py`: check `Experiments/TrafficLight/tests/test_traffic.py`, `Experiments/TrafficLight/tools/render_states.py` (redraws `Experiments/TrafficLight/pictures/`)
