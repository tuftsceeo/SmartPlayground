# device_cfg.py -- /device.json: cls (controller HOST_ID), nk, sh, co.
# Keys and rules: docs_and_design/2026-12-joint/message-format.md.
# Import lazily, after the radio is up. A missing or corrupt file reads as {}.
# Writes go to a temp file renamed over the real one (as lib/pairing.py).

import os
import json

PATH = "/device.json"
KEYS = ("cls", "nk", "sh", "co")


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


def _ok(key, val, leds):
    if val == "":
        return True
    if key == "nk":
        return len(val) <= 8 and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in val)
    if key == "sh":
        return isinstance(getattr(leds, "SHAPE_" + val, None), tuple)
    if key == "co":
        # A palette name (RED, SKY, PURPLE_DIM ...): not OFF/BLACK, and not
        # UI constants such as GESTURE_COLOR_BRIGHT.
        if not val.isupper() or val in ("OFF", "BLACK"):
            return False
        if "_" in val and not (val.endswith("_DIM") and val.count("_") == 1):
            return False
        c = getattr(leds, val, None)
        return (isinstance(c, tuple) and len(c) == 3
                and all(isinstance(x, int) for x in c))
    return False


def set_config(cfg, msg, leds):
    """Apply a set_config message to cfg. Returns the new dict (saved) or None
    when refused: the device must be claimed and msg cls must match. An empty
    string clears a key; an invalid value is skipped."""
    if not cfg.get("cls") or msg.get("cls") != cfg.get("cls"):
        return None
    new = dict(cfg)
    for k in ("nk", "sh", "co"):
        v = msg.get(k)
        if isinstance(v, str) and _ok(k, v, leds):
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
