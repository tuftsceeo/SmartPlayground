"""Headless Simulator runs of Bag3/Code/DemoGames (wand runtime, icon host, companion host)."""
import asyncio, json, os, sys
import pytest

DG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Stations/IconDisplay/icons")
OTHER = "02:00:00:00:0a:02"


def src(p):
    with open(os.path.join(DG, p)) as f:
        return f.read()


async def until(pred, timeout=4.0):
    for _ in range(int(timeout / 0.02)):
        if pred():
            return True
        await asyncio.sleep(0.02)
    return pred()


def msgs(sent, typ):
    out = []
    for _s, _d, p in sent:
        try:
            m = json.loads(p)
        except Exception:
            continue
        if isinstance(m, dict) and m.get("type") == typ:
            out.append(m)
    return out


def wand_setup(rt, game):
    sent, frames = [], []
    rt.sim_state.set_own_mac("02:00:00:00:0a:01")
    rt.sim_state.set_radio_tx(lambda s, d, p: sent.append((s, d, bytes.fromhex(p))) or 1)
    rt.sim_state.set_led_callback(lambda px: frames.append([tuple(c) for c in px]))
    rt.load_game(src(game))
    return sent, frames


def deliver(sim_state, mac, payload):
    sim_state.deliver_enow(mac, json.dumps(payload).encode())


def lit(frame):
    return sum(1 for c in frame if any(c))


async def tap(rt, cmd, uid):
    rt.sim_state.tap_nfc(cmd, uid=uid, dwell_ms=900)
    await asyncio.sleep(0.12)
    rt.sim_state.tap_nfc(None)
    await asyncio.sleep(0.06)


# ---------------- hotpotato ----------------
async def test_hotpotato(runtime):
    rt = runtime
    sent, frames = wand_setup(rt, "hotpotato/hotpotato.py")
    await rt.start()
    await asyncio.sleep(0.2)
    await tap(rt, "potato", "card1")
    assert await until(lambda: any(m.get("n") == 1 for m in msgs(sent, "hotpotato")))
    m = msgs(sent, "hotpotato")[0]
    src = m.pop("src")
    assert src and m == {"type": "hotpotato", "e": "got", "n": 1, "r": 0}
    # holding: flame lit, yellow
    assert await until(lambda: frames and lit(frames[-1]) > 3)
    # another wand catches it with n=2 -> this wand drops (hand shape)
    hold_frame = frames[-1]
    deliver(rt.sim_state, OTHER, {"type": "hotpotato", "e": "got", "n": 2, "r": 0})
    assert await until(lambda: frames[-1] != hold_frame and lit(frames[-1]) > 3)
    # a stale repeat (n=1) is ignored, n=8 cooks -> celebration then next round
    deliver(rt.sim_state, OTHER, {"type": "hotpotato", "e": "got", "n": 8, "r": 0})
    await asyncio.sleep(0.5)
    n0 = len(msgs(sent, "hotpotato"))
    await tap(rt, "potato", "card1")
    assert await until(lambda: len(msgs(sent, "hotpotato")) > n0)
    assert msgs(sent, "hotpotato")[n0] == {"type": "hotpotato", "e": "got", "n": 1, "r": 1, "src": src}
    # holder repeats its state
    assert await until(lambda: len(msgs(sent, "hotpotato")) >= n0 + 2, 3)
    # tapping again while holding does not count a pass
    assert all(m["n"] == 1 for m in msgs(sent, "hotpotato")[n0:])
    deliver(rt.sim_state, OTHER, {"type": "stop"})
    assert await until(lambda: not rt.is_running())
    assert lit(frames[-1]) == 0


async def test_hotpotato_holder_cooks(runtime):
    rt = runtime
    sent, frames = wand_setup(rt, "hotpotato/hotpotato.py")
    await rt.start()
    await asyncio.sleep(0.2)
    deliver(rt.sim_state, OTHER, {"type": "hotpotato", "e": "got", "n": 7, "r": 0})
    await asyncio.sleep(0.1)
    await tap(rt, "potato", "card9")
    assert await until(lambda: any(m.get("n") == 8 for m in msgs(sent, "hotpotato")))
    # after the win it repeats n=8 for 3 s, for wands that missed it, then stops
    await asyncio.sleep(5.5)
    k = len(msgs(sent, "hotpotato"))
    assert k >= 4 and all(m["n"] == 8 for m in msgs(sent, "hotpotato"))
    await asyncio.sleep(0.6)
    assert len(msgs(sent, "hotpotato")) == k
    await rt.stop()


# ---------------- twodisplays (wand) ----------------
async def test_twodisplays_wand(runtime):
    rt = runtime
    sent, frames = wand_setup(rt, "twodisplays/twodisplays.py")
    await rt.start()
    await asyncio.sleep(0.2)
    await tap(rt, "day", "d1")
    assert await until(lambda: msgs(sent, "twodisplays"))
    assert msgs(sent, "twodisplays")[0] == {"type": "twodisplays", "from": "wand", "e": "pick", "side": "day", "k": 1}
    await tap(rt, "night", "n1")
    assert await until(lambda: msgs(sent, "twodisplays")[-1]["side"] == "night")
    # each pick is repeated for about 2 s under its own number, then stops
    await asyncio.sleep(3.0)
    k = len(msgs(sent, "twodisplays"))
    assert {(m["side"], m["k"]) for m in msgs(sent, "twodisplays")} == {("day", 1), ("night", 2)}
    await asyncio.sleep(0.6)
    assert len(msgs(sent, "twodisplays")) == k
    await rt.stop()


# ---------------- splatgame (wand) ----------------
async def test_splatgame_wand(runtime):
    rt = runtime
    sent, frames = wand_setup(rt, "splatgame/splatgame.py")
    await rt.start()
    assert await until(lambda: any(m.get("c") == "green" for m in msgs(sent, "splatgame")))
    await tap(rt, "red", "r1")
    assert await until(lambda: msgs(sent, "splatgame")[-1].get("c") == "red")
    # a repeated press counts once; a lost one (4) is made up by the next total
    for k in (1, 2, 2, 3):
        deliver(rt.sim_state, "02:00:00:00:0e:01", {"type": "splatgame", "from": "splat", "e": "press", "k": k})
        await asyncio.sleep(0.15)
    assert await until(lambda: msgs(sent, "splatgame")[-1].get("h") == 3)
    deliver(rt.sim_state, "02:00:00:00:0e:01", {"type": "splatgame", "from": "splat", "e": "press", "k": 5})
    assert await until(lambda: any(m.get("w") == 1 for m in msgs(sent, "splatgame")))
    await rt.stop()


# ---------------- vote (wand) ----------------
async def test_vote_wand(runtime):
    rt = runtime
    sent, frames = wand_setup(rt, "vote/vote.py")
    await rt.start()
    await asyncio.sleep(0.2)
    await tap(rt, "apple", "a1")
    assert await until(lambda: msgs(sent, "vote"))
    assert msgs(sent, "vote")[0] == {"type": "vote", "from": "wand", "e": "vote", "c": "apple", "r": 0}
    await tap(rt, "banana", "b1")
    await asyncio.sleep(1.2)
    assert all(m["c"] == "apple" for m in msgs(sent, "vote") if m["e"] == "vote")   # one vote each
    deliver(rt.sim_state, "02:00:00:00:0d:01", {"type": "vote", "from": "icon", "e": "round", "r": 1})
    await asyncio.sleep(0.3)
    await tap(rt, "banana", "b2")
    assert await until(lambda: msgs(sent, "vote")[-1] == {"type": "vote", "from": "wand", "e": "vote", "c": "banana", "r": 1})
    await tap(rt, "newvote", "nv")
    assert await until(lambda: any(m.get("e") == "round" and m.get("r") == 2 for m in msgs(sent, "vote")))
    await rt.stop()
