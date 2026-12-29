# Traffic light station: what depends on this folder

Paths start at `Bag3/Code/`. Experiment, hardware r22: first draft, simulated tests only, never run on a real board.

- Every number and default is in `Experiments/TrafficLight/lib/tl_config.py`. Only `Experiments/TrafficLight/lib/lights.py` may write to the LED chain: it holds the 2.4 A limit and the 3-flash limit.
- If you change `Experiments/TrafficLight/lib/lights.py`, `Experiments/TrafficLight/lib/tl_config.py`: check `Experiments/TrafficLight/tests/test_lights.py`
