"""Rule Board against code already in the repo, none of it edited (CPython):

    python3 -m pytest -q tests/test_with_repo_code.py

- the wand's real file receiver pulls the game from the Dial's real sender;
- the game runs in Bag3's Simulator.
"""

import asyncio
import importlib.util
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BAG3 = os.path.abspath(os.path.join(ROOT, "../.."))
GAME = os.path.join(ROOT, "wand", "ruleboard.py")

spec = importlib.util.spec_from_file_location(
    "sim_conftest", os.path.join(BAG3, "Simulator", "tests", "conftest.py"))
sim_conftest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sim_conftest)
runtime = sim_conftest.runtime

PULL = r"""
import os, sys, tempfile
sys.path[:0] = [r'%(bag3)s/Experiments/EspnowModem/tests', r'%(root)s/board']
import test_code_xfer as T
sys.path.insert(0, r'%(bag3)s/Wand Module/lib')
sys.path.insert(0, r'%(bag3)s/TeacherTools/BroadcastDial/BDialFirmware')
for m in ("espnow_code", "game_store", "code_sender"):
    sys.modules.pop(m, None)
import espnow_code, game_store, code_sender
from board_setup import install_game
from nfc_reader import split_prefixed
assert "Wand Module" in espnow_code.__file__ and "BDialFirmware" in code_sender.__file__
tmp = tempfile.mkdtemp()
games = os.path.join(tmp, "board")
game_store.GAMES_DIR = os.path.join(tmp, "wand")
import config
config.WAND["COUNT_OR_NUMBER"] = "count"
for _ in range(2):
    install_game(r'%(game)s', games, config.WAND)
air = T.Air()
air.loss, air.dup, air.reorder = 0.2, 0.05, 0.05
sender = code_sender.CodeSender(T.FakeMgr(air, T.HOST), games_dir=games, verbose=False, host_id="rule1")
loop = T.HostThread(T.FakeMgr(air, T.HOST), sender)
wand = T.FakeMgr(air, T.WAND)
kind, slug, host = split_prefixed("getcode:ruleboard@rule1")
assert kind == "getcode"
assert espnow_code.receive(wand, slug, "wand", verbose=False, host_id=host) is True
got = open(os.path.join(tmp, "wand", "ruleboard.py")).read()
was = open(r'%(game)s').read().split("\n")
diff = [(a, b) for a, b in zip(was, got.split("\n")) if a != b]
assert [d[1] for d in diff][:2] == ["HOST = 'rule1'", "COUNT_OR_NUMBER = 'count'"], diff
assert len(diff) == 3 and diff[2][1].startswith("FACES = ('face up', "), diff
compile(got, "ruleboard.py", "exec")
assert espnow_code.receive(wand, slug, "wand", verbose=False, host_id="other") is not True
loop.stop = True
print("pulled")
"""


def test_wand_receiver_pulls_the_game_from_the_dial_sender():
    r = subprocess.run([sys.executable, "-c",
                        PULL % {"bag3": BAG3, "root": ROOT, "game": GAME}],
                       capture_output=True, text=True, timeout=60)
    assert "pulled" in r.stdout, r.stdout + r.stderr


def test_messages_fit_the_radio():
    ends = {"i": "button", "x": [10, 10], "o": "number", "y": [25, 25]}
    for m in ({"type": "rb_rule", "h": "rule1", "n": 65535, "r": ends},
              {"type": "rb_ask", "h": "rule1", "n": 65535},
              {"type": "rb_pick", "h": "rule1", "p": "out", "v": "number", "e": [25, 25], "n": 1023}):
        assert len(json.dumps(m)) <= 240, m


async def until(rt, test, seconds=3):
    for _ in range(int(seconds / 0.01)):
        if test():
            return True
        await asyncio.sleep(0.01)
    return False


@pytest.mark.asyncio
async def test_runs_in_the_simulator(runtime):
    rt, st = runtime, runtime.sim_state
    sent = []
    rt.load_game(open(GAME).read().replace('HOST = ""', 'HOST = "rule1"', 1))
    st._enow_sent_cb = lambda *a: sent.append(a)
    st.set_accel(1, 0, 0)
    await rt.start()

    def asked():
        for a in sent:
            if "rb_ask" in str(a):
                return a
    assert await until(rt, asked), sent
    text = str(asked())
    n = int(text.split('"n":')[1].split("}")[0].split(",")[0])
    rule = {"i": "roll", "x": [10, 0], "o": "count", "y": [1, 25]}
    st.enqueue_enow("raw", json.dumps({"type": "rb_rule", "h": "rule1", "n": n, "r": rule}))

    def lit():
        return len([c for c in st.led_frame if any(c)])
    assert await until(rt, lambda: lit() == 1), lit()
    st.set_accel(-1, 0, 0)
    assert await until(rt, lambda: lit() == 25), lit()
    st.tap_nfc("stop")
    assert await until(rt, lambda: not rt.is_running())
    # Waits, because the Simulator plays its own "tag read" beep about now.
    assert await until(rt, lambda: rt.sim_state.pwm_duty == 0)


def test_gather_makes_a_complete_folder_for_each_panel(tmp_path):
    cmd = [sys.executable, os.path.join(ROOT, "gather.py"), str(tmp_path), "--id", "rule2"]
    subprocess.run(cmd, check=True, capture_output=True)
    for panel in ("in", "out"):
        names = os.listdir(tmp_path / panel)
        assert "main.py" in names and ("ruleboard_wand.py" in names) == (panel == "in")
        text = (tmp_path / panel / "config.py").read_text()
        assert f'\nPANEL = "{panel}"\n' in text and '\nBOARD_ID = "rule2"\n' in text
    assert subprocess.run(cmd, capture_output=True).returncode     # never overwrites
