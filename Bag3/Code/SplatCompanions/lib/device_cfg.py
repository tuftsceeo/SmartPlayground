# device_cfg.py -- /device.json: cls (controller HOST_ID), nk, sh, co.
# Keys and rules: docs_and_design/2026-12-joint/message-format.md.
# Import lazily, after the radio is up. A missing or corrupt file reads as {}.
# Writes go to a temp file renamed over the real one (as lib/pairing.py).

import os
import json

PATH = "/device.json"
KEYS = ("cls", "nk", "sh", "co")
# Shared with the app (ID_COLORS / ID_SHAPES); order matters for colours:
# the default ID colour is ID_COLORS[(b[-3] + b[-2] + (b[-1] >> 2)) % 12].
ID_COLORS = ("RED", "ORANGE", "YELLOW", "LIME", "GREEN", "TEAL",
             "CYAN", "BLUE", "PURPLE", "MAGENTA", "PINK", "WHITE")
ID_SHAPES = ("STAR", "HEART", "MOON", "HOUSE", "TREE", "MUSIC", "LIGHTNING",
             "DIAMOND", "RAINDROP", "SNOWFLAKE", "FISH", "BIRD", "GHOST",
             "FLAME", "HAPPY_FACE", "TRIANGLE")


def load():
    try:
        with open(PATH) as f:
            d = json.load(f)
    except Exception:
        return {}
    if not isinstance(d, dict):
        return {}
    return {k: d[k] for k in KEYS if isinstance(d.get(k), str) and d[k]}


def save(d):
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.rename(tmp, PATH)


def _ok(key, val):
    if val == "":
        return True
    if key == "nk":
        return len(val) <= 8 and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in val)
    if key == "sh":
        return val in ID_SHAPES
    if key == "co":
        return val in ID_COLORS
    return False


def set_config(cfg, msg):
    """Apply a set_config message to cfg. Returns the new dict (saved) or None
    when refused: the device must be claimed and msg cls must match. An empty
    string clears a key; an invalid value is skipped."""
    if not cfg.get("cls") or msg.get("cls") != cfg.get("cls"):
        return None
    new = dict(cfg)
    for k in ("nk", "sh", "co"):
        v = msg.get(k)
        if isinstance(v, str) and _ok(k, v):
            if v:
                new[k] = v
            else:
                new.pop(k, None)
    save(new)
    return new


def set_cls(cfg, cls):
    """A new claim: replace cls only, keep nk/sh/co. Returns the new dict."""
    if not isinstance(cls, str) or not cls or cfg.get("cls") == cls:
        return cfg
    new = dict(cfg)
    new["cls"] = cls
    save(new)
    return new
