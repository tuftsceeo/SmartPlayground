# device_cfg.py -- this device's classroom claim and ID settings, /device.json.
# Joint plan sections 2 and 5 (docs_and_design/2026-12-01-joint-plan.md;
# fields in docs_and_design/2026-12-joint/message-format.md).
# Import lazily, after the radio is up. Per-tree copy: Wand Module, IconDisplay
# and the Splat companion each keep their own.
#
# {"cls": HOST_ID, "nk": nickname, "sh": shape name, "co": colour name}
# A missing or corrupt file reads as {}: unassigned, default ID.

import json
import os

PATH = '/device.json'
KEYS = ('cls', 'nk', 'sh', 'co')
NK_MAX = 8
# set_config "sh" must be one of these (message-format.md, the app's ID_SHAPES).
ID_SHAPES = ('STAR', 'HEART', 'MOON', 'HOUSE', 'TREE', 'MUSIC', 'LIGHTNING',
             'DIAMOND', 'RAINDROP', 'BULLSEYE', 'FISH', 'BIRD', 'GHOST', 'FLAME',
             'HAPPY_FACE', 'SPIRAL')
# ID colours, by the wand's leds.py names (main.py _ID_RGB here). The default is
# ID_COLORS[(b[-3] + b[-2] + (b[-1] >> 2)) % 12] on the MAC bytes; set_config
# "co" must be one of these.
ID_COLORS = ('RED', 'ORANGE', 'YELLOW', 'LIME', 'GREEN', 'TEAL',
             'CYAN', 'BLUE', 'PURPLE', 'MAGENTA', 'PINK', 'WHITE')

_cfg = None


def load():
    global _cfg
    if _cfg is None:
        try:
            with open(PATH) as f:
                d = json.load(f)
            _cfg = d if isinstance(d, dict) else {}
        except Exception:
            _cfg = {}
    return _cfg


def get(key):
    return load().get(key)


def _save(d):
    global _cfg
    tmp = PATH + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(d, f)
    os.rename(tmp, PATH)
    _cfg = d


def claim(host_id):
    """Claim tag: replace cls only; nickname, shape and colour stay."""
    d = dict(load())
    d['cls'] = host_id
    _save(d)


def _nk_ok(v):
    if len(v) > NK_MAX:
        return False
    for c in v:
        if not (('A' <= c <= 'Z') or ('0' <= c <= '9')):
            return False
    return True


def set_config(data, shape_ok):
    """Apply a set_config message. Refused (False) unless the stored cls
    equals the message's, or if any given value is invalid. An empty string
    clears that field. sh must be in ID_SHAPES and shape_ok(name), which says
    whether SHAPE_<name> exists here."""
    d = dict(load())
    if not d.get('cls') or data.get('cls') != d['cls']:
        return False
    for k, ok in (('nk', _nk_ok), ('sh', lambda v: v in ID_SHAPES and shape_ok(v)),
                  ('co', lambda v: v in ID_COLORS)):
        v = data.get(k)
        if v is None:
            continue
        if not isinstance(v, str):
            return False
        if v == '':
            d.pop(k, None)
        elif ok(v):
            d[k] = v
        else:
            return False
    _save(d)
    return True


def status():
    """The set fields, for status_report."""
    out = {}
    for k in KEYS:
        v = load().get(k)
        if v:
            out[k] = v
    return out


def id_parts(mac):
    """(glyph names, colour name) for Find Me: the nickname, else the last 6
    MAC digits, one SHAPE_* name per character, then SHAPE_<sh> if set."""
    d = load()
    chars = d.get('nk') or mac.replace(':', '')[-6:].upper()
    names = ['SHAPE_' + c for c in chars]
    if d.get('sh'):
        names.append('SHAPE_' + d['sh'])
    co = d.get('co')
    if not co:
        b = [int(x, 16) for x in mac.split(':')]
        co = ID_COLORS[(b[-3] + b[-2] + (b[-1] >> 2)) % 12]
    return names, co
