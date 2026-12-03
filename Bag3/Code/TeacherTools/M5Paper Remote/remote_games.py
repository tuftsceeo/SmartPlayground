"""Pushed game buttons and status reply for the M5Paper remote.

Imported by main.setup() only after the radio is up (memory rule, AGENTS.md).
The app pushes names with fleet.set -> set_config {mac, cls, gm:[slug,...]};
cls is never checked here (the remote is unclaimed).
"""

import json
import os

REMOTE_VERSION = "0.2.0"
KIND = "paper_remote"
PATH = "/flash/remote_games.json"
TMP = PATH + ".tmp"
MAX_GAMES = 8
MAX_SLUG = 16


def _slug_ok(s):
    if not isinstance(s, str) or not 0 < len(s) <= MAX_SLUG:
        return False
    for c in s:
        if not ("a" <= c <= "z" or "A" <= c <= "Z" or "0" <= c <= "9" or c in "_-"):
            return False
    return True


def clean(gm):
    """Valid slugs from a gm list, in order, no repeats, at most MAX_GAMES."""
    out = []
    if not isinstance(gm, list):
        return out
    for s in gm:
        if _slug_ok(s) and s not in out:
            out.append(s)
            if len(out) >= MAX_GAMES:
                break
    return out


def load():
    for p in (PATH, TMP):
        try:
            with open(p, "r") as f:
                return clean(json.load(f))
        except Exception:
            pass
    return []


def save(slugs):
    """Temp file + rename. Rename onto an existing file fails on FAT, so
    remove the old one and retry; load() falls back to the temp file."""
    try:
        with open(TMP, "w") as f:
            json.dump(slugs, f)
        try:
            os.rename(TMP, PATH)
        except OSError:
            try:
                os.remove(PATH)
            except OSError:
                pass
            os.rename(TMP, PATH)
        return True
    except Exception as e:
        print("  remote_games save err: %s" % str(e))
        return False


def status_extra():
    return {"v": REMOTE_VERSION}


def on_set_config(enow, ui, data, mac):
    """Apply gm (if present), then one status_report so the app sees it."""
    if isinstance(data, dict) and isinstance(data.get("gm"), list):
        slugs = clean(data.get("gm"))
        save(slugs)
        ui.set_pushed(slugs)
    enow.broadcast_status_report(enow._read_battery_for_report(), enow.get_rssi(mac))
