#!/bin/sh
# Static checks, then the Simulator runs. Each pytest file runs in its own
# process: the wand, icon and companion hosts share module names.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
node "$HERE/check_games.mjs"
python3 "$HERE/hot_potato_multi.py"
# Room test (Simulator/py/room.py): every demo game as 2 wands, 2 displays,
# 3 Splats on one radio, against the shared rules.
ROOM="$HERE/../../Simulator/py/room.py"
FIX="$HERE/room_fixtures"
python3 "$ROOM" "$HERE/../hot_potato" "$HERE/../hotpotato" "$HERE/../splatgame" \
  "$HERE/../twodisplays" "$HERE/../vote"
# The same rules when each device misses 5% and 15% of the messages.
for loss in 0.05 0.15; do
  python3 "$ROOM" --loss $loss --seeds 8 "$HERE/../hot_potato" "$HERE/../hotpotato" \
    "$HERE/../splatgame" "$HERE/../twodisplays" "$HERE/../vote"
done
python3 "$ROOM" --splats 8 "$FIX/splat_piano_v2_radio_id.py"
# Known bad, must fail: the 12-04 rerun's KEYS[mac[-1] % 7], and the saved
# Splat Piano reply, whose machine.unique_id() is the same on every C6 board.
python3 "$ROOM" --splats 8 --expect-fail "$FIX/splat_piano_mac7.py" \
  "$HERE/../../Experiments/JointPlanHardwareRun/logs/2026-12-04-splat-piano-game-v2.py"
for t in test_wand.py test_displays.py test_companion.py; do
  (cd "$HERE" && python3 -m pytest -q -p no:cacheprovider -o asyncio_mode=auto \
     -o pythonpath="$HERE/../../Simulator/py" "$t")
done
