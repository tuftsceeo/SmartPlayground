"""
light_msg.py -- lets another device use the station while no game runs.

    {"type": "light", "c": ["RED", "OFF", "OFF"], "s": "a", "to": "<mac>"}

"c"   top, middle, bottom: a color name, "OFF" or [r, g, b]
"s"   "a", "b" or "both". Without it, both. A side not named keeps what it has
"to"  one station's address. Without it, every traffic light station obeys

The colors stay for LIGHT_HOLD_MS (tl_config.py), until a stop, or until a game
starts. A bad message prints [ERR] and is ignored.

Every button press with no game running goes out as

    {"type": "light_btn", "b": "red"}          "red", "yellow" or "green"

with "cls" when the station is claimed. While a device holds the lights, the
buttons send but do not change them.
"""

from lights import color


def colors_from(data):
    """{side: [top, middle, bottom]} from a light message. ValueError if bad."""
    c = data.get("c")
    if not isinstance(c, list) or len(c) != 3:
        raise ValueError("c needs 3 colors: top, middle, bottom")
    side = data.get("s", "both")
    if side not in ("a", "b", "both"):
        raise ValueError("s must be a, b or both")
    c = [color(x) for x in c]
    return {"a": c, "b": c} if side == "both" else {side: c}


def on_message(enow, light, data):
    to = data.get("to")
    if to is not None and not (isinstance(to, str) and enow._is_for_me(to)):
        return
    try:
        sides = colors_from(data)
    except ValueError as e:
        print("  [ERR] light message: %s" % e)
        return
    light.hold(sides)


def send_press(enow, name):
    msg = {"type": "light_btn", "b": name}
    if enow.cls:
        msg["cls"] = enow.cls
    enow.broadcast(msg)
