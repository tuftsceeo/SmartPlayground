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


HOLD_LOOP = '''    pad.waiting("turnblue")
    while True:
        msg_type, data, mac = enow.poll()
        if msg_type in ("stop", "start_game"):
            return
        ev = splats.poll()
        if ev and ev[0] == "press":
            n += 1
            if n == 2:
                NOTE
        time.sleep_ms(20)
'''


def test_a_held_note_passes_while_the_splat_is_pressed():
    # The room's second press lasts 1.5 s. The game ignores the release: the
    # driver stops the note.
    game = SPLAT_HEAD + "    n = 0\n" + HOLD_LOOP
    out = rules({"splat": game.replace("NOTE", 'pad.note("note_c", hold=True)')}, splat=1)
    assert out["game errors"] == [] and out["notes off"] == []
    # The driver never stops this one, and it is not marked as held.
    out = rules({"splat": game.replace("NOTE", "pad.link.start_note(1, 4, 255, 16)")}, splat=1)
    assert out["notes off"]


def test_hold_limits_from_the_writes():
    r = room.Room("roomt", {"splat": ""}, {"splat": 1})
    r.devices[0].presses = [(0, 5000)]

    def bad(ms, *extra):
        r.events = [(0, {"ev": "splat", "op": op, "args": args, "t": t}) for op, args, t in
                    [("noteOn", [1, 4], 0), *extra, ("noteOff", [1, 4], ms)]]
        return r.rule_notes_off()
    hold = ("hold", [], 0)
    assert not bad(1000) and bad(1100)
    assert not bad(5500, hold) and bad(6100, hold)
    r.devices[0].presses = []
    assert bad(1100, hold)


def test_mute_commands_fail_notes_play():
    # The companion's driver cannot send them, so the writes are made here.
    for op in ("soundOff", "tasksOff"):
        r = room.Room("roomt", {"splat": ""}, {"splat": 1})
        r.events = [(0, {"ev": "splat", "op": op, "args": [], "t": 5})]
        assert r.rule_notes_play()


def test_a_game_calling_a_mute_command_fails():
    game = SPLAT_HEAD + "    pad.link.soundOff()\n"
    assert rules({"splat": game}, splat=1)["game errors"]


def test_splat_rules_catch_dark_held_note_and_no_exit():
    bad = SPLAT_HEAD + '''    link = pad.link
    while True:
        ev = splats.poll()
        if ev and ev[0] == "press":
            link.start_note(0, 4, 100, 0)
        time.sleep_ms(20)
'''
    out = rules({"splat": bad}, splat=1)
    assert out["notes off"] and out["splat lit"] and out["exits on stop"]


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
