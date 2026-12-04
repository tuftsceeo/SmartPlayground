#!/bin/sh
# Static checks, then the Simulator runs. Each pytest file runs in its own
# process: the wand, icon and companion hosts share module names.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
node "$HERE/check_games.mjs"
python3 "$HERE/hot_potato_multi.py"
for t in test_wand.py test_displays.py test_companion.py; do
  (cd "$HERE" && python3 -m pytest -q -p no:cacheprovider -o asyncio_mode=auto \
     -o pythonpath="$HERE/../../Simulator/py" "$t")
done
