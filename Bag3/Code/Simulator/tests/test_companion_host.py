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
        assert h.status[0] == {"code": ["RED", "YELLOW", "RED"], "paired": False}
        assert h.status[-1]["code"] == ["RED", "YELLOW", "RED"]   # the game's leds.fill changed nothing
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
    # b[-3]=0x3a=58%12=10 PINK, b[-2]=0x0e=14%12=2 YELLOW, b[-1]=0x29>>2=10 PINK
    assert id_code("AA:BB:CC:3A:0E:29") == ["PINK", "YELLOW", "PINK"]
    # c2 == c1 steps on: 0x0c%12=0, 0x18%12=0 -> 1; c3 = 0x04>>2 = 1 == c2 -> 2
    assert id_code("00:00:00:0C:18:04") == ["RED", "ORANGE", "YELLOW"]
    # wraps: 0x0b=11, 0x17=23%12=11 -> 0; c3 = 0x00 -> 0 == c2 -> 1
    assert id_code("00:00:00:0b:17:00") == ["WHITE", "RED", "ORANGE"]
