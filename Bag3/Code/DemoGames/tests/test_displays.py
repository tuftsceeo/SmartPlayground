import asyncio, json, os, sys
import pytest

DG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Stations/IconDisplay/icons")
WAND = "02:00:00:00:0a:01"


def src(p):
    with open(os.path.join(DG, p)) as f:
        return f.read()


def icon_bytes(name):
    vals = []
    with open(os.path.join(ICONS, name + ".py")) as f:
        for line in f:
            line = line.strip()
            if line.startswith("("):
                for grp in line.split("),"):
                    grp = grp.replace("(", "").replace(")", "").strip().strip(",")
                    if grp:
                        vals.extend(int(v) for v in grp.split(","))
    return bytes(vals)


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


def send(h, mac, payload):
    h.sim_state.deliver_enow(mac, json.dumps(payload).encode())


def icon_host(tmp_path, mac, slug, icon_names):
    for name in list(sys.modules):
        if name in ("sim_state", "machine", "neopixel", "_thread", "network", "espnow",
                    "micropython", "time_patch", "transform", "icon_host", "icon_matrix",
                    "icon_store", "shapes", "display_tags", "espnow_manager", "draw16", "chart16", slug):
            del sys.modules[name]
    from icon_host import IconHost
    h = IconHost()
    frames, prints, sent = [], [], []
    h.set_frame_callback(lambda s, i: frames.append((bytes.fromhex(s), i)))
    h.set_print_callback(prints.append)
    h.bootstrap(workdir=str(tmp_path), mac=mac)
    import time_patch
    time_patch.set_time_scale(20)
    h.sim_state.set_radio_tx(lambda s, d, p: sent.append((s, d, bytes.fromhex(p))) or 1)
    h.set_game(slug, src("%s/%s_icon.py" % (slug, slug)))
    icons = {}
    for n in icon_names:
        with open(os.path.join(ICONS, n + ".py")) as f:
            icons[n] = f.read()
    h.set_icons(slug, icons)
    h.frames, h.prints, h.sent = frames, prints, sent
    return h


STORY = ["sun", "chicken", "flower", "butterfly", "moon", "owl", "bat", "star"]


@pytest.mark.parametrize("own,peer,side", [
    ("02:00:00:00:0d:01", "02:00:00:00:0d:02", "day"),
    ("02:00:00:00:0d:03", "02:00:00:00:0d:02", "night"),
])
async def test_twodisplays_icon(tmp_path, own, peer, side):
    cwd = os.getcwd()
    h = icon_host(tmp_path, own, "twodisplays", STORY)
    await h.start()
    try:
        assert await until(lambda: h.panel is not None)
        send(h, WAND, {"type": "start_game", "name": "twodisplays"})
        assert await until(lambda: any(f == icon_bytes("sun") for f, _ in h.frames))
        assert await until(lambda: any(m.get("e") == "here" for m in msgs(h.sent, "twodisplays")))
        # the other display says hello; this one echoes its MAC back
        send(h, peer, {"type": "twodisplays", "from": "icon", "e": "here"})
        assert await until(lambda: any(m.get("e") == "seen" for m in msgs(h.sent, "twodisplays")))
        seen = [m for m in msgs(h.sent, "twodisplays") if m["e"] == "seen"][0]
        assert seen["m"].lower() == peer
        # the other display echoes ours: roles settle by MAC order
        send(h, peer, {"type": "twodisplays", "from": "icon", "e": "seen", "m": h.sim_state.mac_to_str(own)})
        first = "sun" if side == "day" else "moon"
        second = "chicken" if side == "day" else "owl"
        await asyncio.sleep(0.3)
        assert h.frames[-1][0] == icon_bytes(first)
        # a wand picks this side: the next picture, bright
        send(h, WAND, {"type": "twodisplays", "from": "wand", "e": "pick", "side": side, "k": 1})
        assert await until(lambda: h.frames[-1][0] == icon_bytes(second))
        assert h.frames[-1][1] == pytest.approx(0.30)
        # the other side is picked: this display rests, dim
        other = "night" if side == "day" else "day"
        send(h, WAND, {"type": "twodisplays", "from": "wand", "e": "pick", "side": other})
        assert await until(lambda: h.frames[-1][1] == pytest.approx(0.05))
        assert h.frames[-1][0] == icon_bytes(second)
        send(h, WAND, {"type": "stop"})
        assert await until(lambda: h.running_game is None)
        assert not [p for p in h.prints if "FAIL" in p or "error" in p], h.prints
    finally:
        await h.stop()
        os.chdir(cwd)


def px(frame, row, col):
    i = (row * 16 + col) * 3
    return tuple(frame[i:i + 3])


async def test_vote_icon(tmp_path):
    cwd = os.getcwd()
    h = icon_host(tmp_path, "02:00:00:00:0d:01", "vote", [])
    await h.start()
    try:
        assert await until(lambda: h.panel is not None)
        send(h, WAND, {"type": "start_game", "name": "vote"})
        assert await until(lambda: h.running_game == "vote")
        await asyncio.sleep(0.4)
        empty = (80, 110, 65)
        assert await until(lambda: px(h.frames[-1][0], 15, 3) == empty)
        send(h, "02:00:00:00:0a:01", {"type": "vote", "from": "wand", "e": "vote", "c": "apple", "r": 0})
        send(h, "02:00:00:00:0a:02", {"type": "vote", "from": "wand", "e": "vote", "c": "apple", "r": 0})
        send(h, "02:00:00:00:0a:03", {"type": "vote", "from": "wand", "e": "vote", "c": "banana", "r": 0})
        send(h, "02:00:00:00:0a:03", {"type": "vote", "from": "wand", "e": "vote", "c": "banana", "r": 0})  # repeat
        send(h, "02:00:00:00:0a:01", {"type": "vote", "from": "wand", "e": "vote", "c": "banana", "r": 0})  # second vote ignored
        await asyncio.sleep(0.4)
        f = h.frames[-1][0]
        assert px(f, 15, 3) == (255, 0, 0) and px(f, 14, 3) == (255, 0, 0) and px(f, 13, 3) == empty
        assert px(f, 15, 12) == (255, 150, 0) and px(f, 14, 12) == empty
        assert any(m.get("e") == "round" and m.get("r") == 0 for m in msgs(h.sent, "vote"))
        send(h, "02:00:00:00:0a:02", {"type": "vote", "from": "wand", "e": "round", "r": 1})
        await asyncio.sleep(0.3)
        f = h.frames[-1][0]
        assert px(f, 15, 3) == empty and px(f, 15, 12) == empty
        assert await until(lambda: any(m.get("r") == 1 for m in msgs(h.sent, "vote")))
        assert not [p for p in h.prints if "FAIL" in p or "error" in p], h.prints
    finally:
        await h.stop()
        os.chdir(cwd)
