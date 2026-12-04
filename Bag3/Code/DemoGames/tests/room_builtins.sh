#!/bin/sh
# Room test over the wand built-ins (Simulator/vendor/games) and the Icon
# Display built-ins the Simulator's icon host can run. Not part of run.sh:
# a built-in that fails is listed for re-flashing, not fixed here.
HERE=$(cd "$(dirname "$0")" && pwd)
CODE="$HERE/../.."
ROOM="$CODE/Simulator/py/room.py"
G=$(ls "$CODE/Simulator/vendor/games/"*.py | xargs -n1 basename | sed 's/\.py$//' \
    | grep -v '^target$' | sed 's/^/builtin:/')
TMP=$(mktemp -d)
for g in relaycolor scoreboard; do       # display-only built-ins
  mkdir -p "$TMP/$g" && cp "$CODE/Stations/IconDisplay/games/$g.py" "$TMP/$g/${g}_icon.py"
done
python3 "$ROOM" --run-ms 15000 $G "$TMP/relaycolor" "$TMP/scoreboard"
rc=$?
rm -rf "$TMP"
exit $rc
