"""py/room.py: each room rule passes a game that keeps it and fails one that
breaks it. Short runs; every device is its own process."""

import os
import sys

import pytest

PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "py")
if PY not in sys.path:
    sys.path.insert(0, PY)

import room  # noqa: E402

SPLAT_HEAD = '''import time
SPLATS_LOCAL = 1


def play(nfc, leds, buz, accel, i2c, enow, batt=None, splats=None):
    pad = splats.unit(0)
'''

ICON_HEAD = '''import time
import random
try:
    from espnow_manager import get_unique_id
except ImportError:
    from machine import unique_id as get_unique_id


def play(nfc, panel, enow):
    me = int.from_bytes(get_unique_id()[-3:], "big") + 1
    lead, lead_at, n = me, 0, 0
'''

ICON_LOOP = '''    while True:
        msg_type, data, mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        now = time.ticks_ms()
        if msg_type == "raw" and isinstance(data, dict) and data.get("src", 0) < me:
            lead, lead_at = data.get("src"), now
        n += 1
        if n % 25 == 0 and COND:
            enow.broadcast({"type": "pick", "h": random.randint(1, 9), "src": me})
        time.sleep_ms(40)
'''


def rules(files, **counts):
    r = room.Room("roomt", files, {"wand": 0, "icon": 0, "splat": 0, **counts}, run_ms=6000).run()
    return dict(room.check(r))


def test_lowest_src_display_passes_one_decider():
    good = ICON_HEAD + ICON_LOOP.replace("COND", "not (lead < me and time.ticks_diff(now, lead_at) < 2000)")
    out = rules({"icon": good}, icon=2)
    assert out["one decider"] == [] and out["game errors"] == [] and out["exits on stop"] == []


def test_two_deciding_displays_fail_one_decider():
    out = rules({"icon": ICON_HEAD + ICON_LOOP.replace("COND", "True")}, icon=2)
    assert out["one decider"]


def test_splat_rules_pass_a_well_behaved_splat():
    good = SPLAT_HEAD + '''    pad.waiting("turnblue")
    while True:
        msg_type, data, mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev and ev[0] == "press":
            pad.note("note_c")
        time.sleep_ms(20)
'''
    out = rules({"splat": good}, splat=1)
    for name in ("game errors", "notes off", "notes play", "splat lit", "exits on stop"):
        assert out[name] == [], name
    assert out["one decider"] is None       # one copy: nothing to compare


def test_splat_rules_catch_mute_dark_held_note_and_no_exit():
    bad = SPLAT_HEAD + '''    link = pad.link
    while True:
        ev = splats.poll()
        if ev and ev[0] == "press":
            link.noteOn(0, 100, 4, 0)
            link.soundOff()
        time.sleep_ms(20)
'''
    out = rules({"splat": bad}, splat=1)
    assert out["notes off"] and out["notes play"] and out["splat lit"] and out["exits on stop"]


def test_a_crash_is_a_game_error():
    out = rules({"splat": SPLAT_HEAD + "    1 / 0\n"}, splat=1)
    assert out["game errors"]


def test_reply_parsing_and_roles():
    reply = ("Here.\n[DEVICE: wand]\n```python\ndef play(nfc, leds, buz, accel, i2c, enow, batt=None):\n"
             "    pass\n```\n[DEVICE: splat]\n```python\nSPLATS_LOCAL = 1\n```\n")
    files = room.parse_reply(reply)
    assert sorted(files) == ["splat", "wand"]
    assert room.role_of("x.py", "def play(nfc, panel, enow):\n") == "icon"
    assert room.role_of("x.py", "SPLATS_LOCAL = 1\n") == "splat"


# ── The lossy radio ─────────────────────────────────────────────────

LOWEST = ICON_HEAD + ICON_LOOP.replace("COND", "not (lead < me and time.ticks_diff(now, lead_at) < 2000)")


def icon_room(src=LOWEST, icon=2, run_ms=8000, **radio):
    return room.Room("roomt", {"icon": src}, {"icon": icon}, run_ms=run_ms, **radio).run()


def test_a_seed_repeats_exactly_and_another_differs():
    a, b, c = (icon_room(seed=s, loss=0.3, delay=30, dup=0.1) for s in (4, 4, 5))
    assert a.events == b.events and a.air == b.air
    assert a.air != c.air


def test_no_loss_by_default():
    r = icon_room()
    assert r.air and {fate for _t, _s, _d, fate, _p in r.air} == {"ok"}


def test_loss_is_per_receiver():
    r = icon_room(icon=3, loss="icon1=1")
    fates = {}
    for _t, _src, dst, fate, _p in r.air:
        fates.setdefault(dst, set()).add(fate)
    assert fates["icon1"] == {"LOST"} and fates["icon2"] == {"ok"}


def _fates(n=20000, step=20, **kw):
    radio, dev = room.Radio(seed=1, **kw), room.Device(0, "icon", "b4:3a:45:80:20:30", 0)
    return [radio.frame("wand0", dev, i * step) for i in range(n)]


def test_loss_burst_delay_and_dup_rates():
    def lost(out):
        return sum(not d for d in out) / len(out)

    def longest(out):
        best = run = 0
        for d in out:
            run = 0 if d else run + 1
            best = max(best, run)
        return best

    single, burst = _fates(loss=0.15), _fates(loss=0.15, burst=400)
    assert abs(lost(single) - 0.15) < 0.02 and abs(lost(burst) - 0.15) < 0.05
    assert longest(burst) > 3 * longest(single)
    late = [d[0] for d in _fates(delay=100)]
    assert 0 <= min(late) < 5 and 95 < max(late) <= 100
    assert abs(sum(len(d) == 2 for d in _fates(dup=0.2)) / 20000 - 0.2) < 0.02


def test_late_and_leave():
    r = icon_room(late="icon1=4000", leave="icon0=5000", run_ms=12000)
    first = {d.label: d.started_at for d in r.devices}
    assert first["icon0"] < 1000 and 4000 < first["icon1"] < 5000
    assert not [t for t, src, dst, _f, _p in r.air if "icon0" in (src, dst) and t > 5000 + room.STEP_MS]
    assert r.rule_exits() == []                      # a device switched off cannot exit
    assert 0 < r.takeover_ms()[0] < 4000


def test_unknown_device_is_refused():
    for bad in ("icno0=1", "icon7=1"):
        with pytest.raises(ValueError):
            icon_room(late=bad)


HOLD = '''import time
# room test: one holder = mine


def play(nfc, leds, buz, accel, i2c, enow, batt=None):
    n = 0
    mine = False
    while True:
        msg_type, data, mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        n += 1
        mine = WHEN
        time.sleep_ms(50)
'''


def test_one_holder():
    # both hold it for about 2 s: time to sort out a lost message
    assert rules({"wand": HOLD.replace("WHEN", "n < 40")}, wand=2)["one holder"] == []
    # both hold it to the end
    bad = rules({"wand": HOLD.replace("WHEN", "True")}, wand=2)["one holder"]
    assert len(bad) == 1 and "wand0 and wand1" in bad[0]
    # not declared, or one wand: not applicable
    assert rules({"wand": HOLD.replace("# room test", "#")}, wand=2)["one holder"] is None
    assert rules({"wand": HOLD}, wand=1)["one holder"] is None
