"""
py/companion_host.py: the Splat companion's Python side, running a
SPLATS_LOCAL = 1 game file against one simulated Splat (py/shims/splat_hub.py).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys

import pytest

COMP_MAC = "02:00:00:00:0e:01"
WAND_MAC = "02:00:00:00:0a:01"

GAME = '''
SPLATS_LOCAL = 1
import time
def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
    leds.fill((0, 40, 0))   # does nothing: the lights show the ID code
    while True:
        ev = splats.poll()
        if ev == ("press", 0):
            pad.color("turnred")
            enow.broadcast({"type": "hit"})
        msg_type, data, _mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        time.sleep_ms(5)
'''


@pytest.fixture
def host(tmp_path):
    for name in list(sys.modules):
        if name in ("sim_state", "machine", "neopixel", "_thread", "network", "espnow",
                    "micropython", "time_patch", "transform", "icon_host", "companion_host",
                    "splat_hub", "splat_api", "hubtype", "brightness", "leds",
                    "espnow_manager", "comp"):
            del sys.modules[name]
    cwd = os.getcwd()
    from companion_host import CompanionHost
    h = CompanionHost()
    prints, sent, writes, status = [], [], [], []
    h.set_print_callback(prints.append)
    h.set_status_callback(lambda j: status.append(json.loads(j)))
    h.bootstrap(workdir=str(tmp_path), mac=COMP_MAC)
    sys.modules["splat_hub"].set_write_callback(lambda mac, op, a: writes.append((mac, op, json.loads(a))))
    import time_patch
    time_patch.set_time_scale(20)
    h.sim_state.set_radio_tx(lambda src, dst, p: sent.append((src, dst, bytes.fromhex(p))) or 1)
    h.prints, h.sent, h.writes, h.status = prints, sent, writes, status
    yield h
    os.chdir(cwd)


async def _until(pred, timeout=3.0):
    for _ in range(int(timeout / 0.02)):
        if pred():
            return True
        await asyncio.sleep(0.02)
    return pred()


def _send(h, payload):
    h.sim_state.deliver_enow(WAND_MAC, json.dumps(payload).encode())


async def test_press_colors_splat_and_broadcasts(host):
    h = host
    h.set_game("comp", GAME)
    await h.start()
    try:
        assert await _until(lambda: any(op == "leds" for _, op, _ in h.writes))   # idle glow
        assert h.writes[0][0] == h.splat_mac == "5A:00:0E:01:00:00"
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: h.running_game == "comp")
        assert await _until(lambda: h.status and h.status[-1]["paired"])
        assert h.status[0] == {"code": ["RED", "YELLOW", "WHITE"], "paired": False}
        assert h.status[-1]["code"] == ["RED", "YELLOW", "WHITE"]   # the game's leds.fill changed nothing
        sys.modules["splat_hub"].press(h.splat_mac)
        assert await _until(lambda: any(b'"hit"' in p for _, _, p in h.sent))
        assert len([w for w in h.writes if w[1] in ("leds", "ledsIdx")]) >= 2
        n = len(h.writes)
        _send(h, {"type": "stop"})
        assert await _until(lambda: h.running_game is None)
        assert await _until(lambda: any(op == "leds" for _, op, _ in h.writes[n:]))   # glow again
    finally:
        await h.stop()


async def test_refuses_game_without_splats_local(host):
    h = host
    h.set_game("comp", GAME.replace("SPLATS_LOCAL = 1", "SPLAT_HOST = True"))
    await h.start()
    try:
        assert await _until(lambda: h.enow is not None)
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: any("[FAIL] game_load: comp" in p for p in h.prints))
        assert h.is_running()
    finally:
        await h.stop()


def test_id_code_formula():
    from companion_host import id_code
    # last 3 bytes as one number, 3 base-6 digits, lowest first (same cases as distribute_test.mjs)
    assert id_code("00:00:00:00:00:00") == ["RED", "YELLOW", "RED"]
    assert id_code("00:00:00:00:01:00") == ["RED", "YELLOW", "GREEN"]      # c2 and c3 step on
    assert id_code("AA:BB:CC:3A:0E:29") == ["GREEN", "YELLOW", "WHITE"]
    assert id_code("B4:3A:45:80:C0:20") == ["RED", "YELLOW", "RED"]


NOTE_GAME = GAME.replace('pad.color("turnred")', 'pad.note("note_c")')


async def test_note_on_every_press_and_stops_itself(host):
    """splat_api note(): each press plays (noteOn), and the note stops
    (noteOff only) within 1 s without the game stopping it."""
    h = host
    h.set_game("comp", NOTE_GAME)
    await h.start()
    try:
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: h.running_game == "comp")
        assert await _until(lambda: h.status and h.status[-1]["paired"])
        for k in (1, 2):
            sys.modules["splat_hub"].press(h.splat_mac)
            assert await _until(lambda: [op for _, op, _ in h.writes].count("noteOn") == k)
            assert await _until(lambda: [op for _, op, _ in h.writes].count("noteOff") == k)
            sys.modules["splat_hub"].release(h.splat_mac)
            await asyncio.sleep(0.05)
        notes = [op for _, op, _ in h.writes if op in ("noteOn", "noteOff")]
        assert notes == ["noteOn", "noteOff"] * 2
    finally:
        await h.stop()


HOLD_GAME = GAME.replace('pad.color("turnred")', 'pad.note("note_c", hold=True)')


async def test_game_end_stops_a_held_note_and_clears_the_lights(host):
    """main.py after_game(): the note stop goes out, then all LEDs off."""
    h = host
    h.set_game("comp", HOLD_GAME)
    await h.start()
    try:
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: h.running_game == "comp")
        assert await _until(lambda: h.status and h.status[-1]["paired"])
        sys.modules["splat_hub"].press(h.splat_mac)
        assert await _until(lambda: any(op == "noteOn" for _, op, _ in h.writes))
        n = len(h.writes)
        _send(h, {"type": "stop"})
        assert await _until(lambda: h.running_game is None)
        ops = [(op, a) for _, op, a in h.writes[n:]]
        assert ops[:2] == [("noteOff", [1, 4]), ("leds", [0, 0, 0])]
    finally:
        await h.stop()


async def test_a_held_note_follows_the_button_not_the_game(host):
    """readSwitches answers with the button's state: the note goes on past
    1 s, and stops at the release although the game ignores it."""
    h = host
    h.set_game("comp", HOLD_GAME)
    await h.start()
    try:
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: h.running_game == "comp")
        assert await _until(lambda: h.status and h.status[-1]["paired"])
        ops = lambda: [op for _, op, _ in h.writes if op in ("noteOn", "noteOff")]
        sys.modules["splat_hub"].press(h.splat_mac)
        assert await _until(lambda: ops() == ["noteOn"])
        await asyncio.sleep(0.3)        # 6 s at time scale 20
        assert ops() == ["noteOn"]
        sys.modules["splat_hub"].release(h.splat_mac)
        assert await _until(lambda: ops() == ["noteOn", "noteOff"])
    finally:
        await h.stop()


WAIT_GAME = GAME.replace('pad.color("turnred")', 'pad.color("turnred")\n            pad.waiting("turnblue")').replace(
    '    leds.fill((0, 40, 0))', '    pad.waiting("turnblue")')


async def test_waiting_spins_one_inner_led(host):
    """splat_api waiting(): one lit inner-ring LED steps around (ledsIdx
    writes through the shim) until the next color call."""
    h = host
    h.set_game("comp", WAIT_GAME)
    await h.start()
    try:
        _send(h, {"type": "start_game", "name": "comp"})
        assert await _until(lambda: h.running_game == "comp")
        lit = lambda: [a[0][0] for _, op, a in h.writes if op == "ledsIdx" and len(a[0]) == 1 and any(a[1:])]
        assert await _until(lambda: len(lit()) >= 3, timeout=6.0)
        steps = lit()
        assert all(i in (0, 2, 4, 6, 8, 10, 12) for i in steps)
        assert steps[:3] == [0, 2, 4]
    finally:
        await h.stop()
