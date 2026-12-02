"""Splat companion off-device test: the real main.py on a fake radio and a
fake Splat (compboot.py over tools/devtests/wandsim.py).

Run: python3 Bag3/Code/SplatCompanions/tests/test_companion.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compboot  # noqa: E402
from compboot import SPLAT_A, boot  # noqa: E402
import wandsim  # noqa: E402

check = wandsim.Checker()

LOBBY = "SPLATS_MIN = 2\n\ndef play(nfc, leds, buz, accel, i2c, enow, batt=None, net=None):\n    pass\n"


# ── Boot order: radio prewarm before anything else ──
b = boot()
order = b.order
radio = [n for n in ("network", "espnow", "machine", "ubluetooth") if n in order]
first_flash = min(i for i, n in enumerate(order) if n not in ("network", "espnow", "machine", "ubluetooth"))
check("boot: prewarm modules imported first", order[:len(radio)] == radio, str(order[:6]))
check("boot: ubluetooth before any tree module", order.index("ubluetooth") < first_flash, str(order[:8]))
check("boot: mini_splat imported after enow.init",
      order.index("<enow.init>") < order.index("mini_splat"), str(order))

# ── Splat link ──
check("splat: fake Splat connected", b.m.splat.connected)
check("identity line emitted", len(b.emitted("identity")) == 1)

# ── Status reply ──
b.bcast({"type": "status_poll"})
b.run(4000)
reps = b.reports()
check("status: replies to status_poll", len(reps) >= 1, str(reps))
check("status: battery reported", reps and reps[0].get("battery") == 80, str(reps[:1]))

# ── Start a built-in game, Splat in hand ──
b.send({"type": "start_game", "name": "jumpin"})
b.run(500)
check("start_game: jumpin started", [e["slug"] for e in b.emitted("game_start")] == ["jumpin"],
      str(b.emitted("game_start")))
b.bcast({"type": "stop"})
b.run(500)
check("stop: jumpin ended", len(b.emitted("game_end")) == 1)

# ── A lobby game is refused, not run ──
b = boot(games={"lobbyg": LOBBY})
b.send({"type": "start_game", "name": "lobbyg"})
b.run(1500)
errs = b.emitted("error")
check("lobby game refused cleanly", errs and errs[0]["slug"] == "lobbyg" and not b.emitted("game_start"),
      str(errs))
check("companion thread still alive", not b.thread.done)

check.finish("companion tests passed")
