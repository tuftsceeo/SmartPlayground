import asyncio, json, os, sys
import pytest
DG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WAND = "02:00:00:00:0a:01"


async def until(pred, timeout=4.0):
    for _ in range(int(timeout / 0.02)):
        if pred():
            return True
        await asyncio.sleep(0.02)
    return pred()


async def test_splatgame_splat(tmp_path):
    cwd = os.getcwd()
    from companion_host import CompanionHost
    h = CompanionHost()
    prints, sent, writes = [], [], []
    h.set_print_callback(prints.append)
    h.bootstrap(workdir=str(tmp_path), mac="02:00:00:00:0e:01")
    hub = sys.modules["splat_hub"]
    import time
    hub.set_write_callback(lambda mac, op, a: writes.append((time.monotonic(), op, json.loads(a))))
    import time_patch
    time_patch.set_time_scale(20)
    h.sim_state.set_radio_tx(lambda s, d, p: sent.append(bytes.fromhex(p)) or 1)
    with open(os.path.join(DG, "splatgame/splatgame_splat.py")) as f:
        h.set_game("splatgame", f.read())
    send = lambda p: h.sim_state.deliver_enow(WAND, json.dumps(p).encode())
    await h.start()
    try:
        assert await until(lambda: h.enow is not None)
        send({"type": "start_game", "name": "splatgame"})
        assert await until(lambda: h.running_game == "splatgame")
        await asyncio.sleep(0.3)
        send({"type": "splatgame", "from": "wand", "e": "color", "c": "red"})
        await asyncio.sleep(0.2)
        n = len(writes)
        hub.press(h.splat_mac)
        assert await until(lambda: any(b'"press"' in p for p in sent))
        assert await until(lambda: any(op == "noteOn" for _, op, _ in writes[n:]))
        t_on = [t for t, op, _ in writes[n:] if op == "noteOn"][0]
        assert await until(lambda: any(op == "noteOff" for _, op, _ in writes[n:]))
        t_off = [t for t, op, _ in writes[n:] if op == "noteOff"][0]
        # 400 ms game time at 20x scale: real gap well under 1 s / 20
        assert (t_off - t_on) * 20 < 1.0, (t_off - t_on) * 20
        ops = [op for _, op, _ in writes[n:]]
        # win: a short high note, also stopped
        m = len(writes)
        send({"type": "splatgame", "from": "wand", "e": "win"})
        assert await until(lambda: [op for _, op, _ in writes[m:]].count("noteOff") >= 1)
        send({"type": "stop"})
        assert await until(lambda: h.running_game is None)
        assert not [p for p in prints if "FAIL" in p or "ERR" in p], prints
    finally:
        await h.stop()
        os.chdir(cwd)
