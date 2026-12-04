"""Off-device requirement checks for lib/idle_fx.py (breathing idle + tap
feedback), driven through the display's real lib/nfc_reader.NfcReader with a
fake panel and fake NFC chip. Run: python3 -m pytest -q tests/test_idle_fx.py
Requirements only -- no colours or timings are pinned."""
import os
import sys
import types

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib")

# MicroPython stand-ins: time.ticks_* on a controllable clock, and a shapes
# stub (the real one pulls in icon_matrix -> machine/neopixel).
_clock = [0]
_t = types.ModuleType("time")
_t.ticks_ms = lambda: _clock[0]
_t.ticks_diff = lambda a, b: a - b
_t.sleep_ms = lambda ms: _clock.__setitem__(0, _clock[0] + ms)
_s = types.ModuleType("shapes")
_s.SHAPE_X = (0, 4, 6, 8, 12, 16, 18, 20, 24)
def _draw_shape(panel, shape, rgb):
    for i in shape:
        panel.src[i * 3:i * 3 + 3] = bytes(rgb)
    panel.draw_bytes(panel.src)
_s.draw_shape = _draw_shape

_saved = {"time": sys.modules.get("time")}   # shapes stays: idle_fx imports it lazily
sys.modules["time"] = _t
sys.modules["shapes"] = _s
sys.path.insert(0, LIB)
import idle_fx      # noqa: E402
import nfc_reader   # noqa: E402
sys.path.remove(LIB)
for k, v in _saved.items():
    if v is None:
        del sys.modules[k]
    else:
        sys.modules[k] = v

PEAK = 0.15


class FakePanel:
    def __init__(self):
        self.src = bytearray(768)
        self.intensity = PEAK
        self.draws = []          # (intensity, any pixel lit) per write

    def set_intensity(self, v):
        self.intensity = v

    def draw_bytes(self, src):
        self.draws.append((self.intensity, any(src)))

    def redraw(self):
        self.draws.append((self.intensity, any(self.src)))

    def clear(self):
        self.src[:] = bytes(768)
        self.draws.append((self.intensity, False))


def _ntag_text(text):
    rec = bytes([0xD1, 1, len(text) + 3, ord("T"), 2]) + b"en" + text.encode()
    return bytes([0x03, len(rec)]) + rec + b"\xFE"


class FakeNfc:
    """A tag on the reader that reads as NTAG; `pages` None = read fails."""
    def __init__(self, text):
        data = _ntag_text(text) if text else b""
        self.data = data + bytes(64 - len(data))
        self.fail = text is None

    def read_passive_target(self, timeout=0):
        return {"uid_hex": "01020304", "uid": b"\1\2\3\4", "sak": 0x00}

    def ntag_read_page(self, page):
        if self.fail:
            raise OSError("read error")
        o = (page - 4) * 4
        return self.data[o:o + 4]


def _tap(panel, text, commands=("stop",), last_uid=None, last_ms=0):
    reader = nfc_reader.NfcReader(FakeNfc(text), set(commands))
    log = []
    cmd, uid = reader.read_command(
        on_detect=lambda u, k: idle_fx.detect(u, last_uid, last_ms, 1200),
        on_progress=lambda f: idle_fx.scan(panel, f, PEAK),
        on_complete=lambda c: (log.append(len(panel.draws)), idle_fx.done(
            panel, c is not None or nfc_reader.is_valid_slug(reader.last_text), PEAK)))
    return cmd, uid, log


def test_breathing_reaches_off_and_peak_in_one_cycle():
    p = FakePanel()
    idle_fx._t0 = None
    levels = []
    for _ in range(0, idle_fx.BREATH_MS + 1, 80):
        idle_fx.breathe(p, PEAK)
        levels.append(p.intensity)
        _clock[0] += 80
    assert min(levels) <= PEAK * 0.05
    assert max(levels) >= PEAK * 0.95
    assert all(0 <= v <= PEAK + 1e-9 for v in levels)


def test_breathing_follows_clock_not_calls():
    p = FakePanel()
    idle_fx._t0 = None
    idle_fx.breathe(p, PEAK)
    _clock[0] += idle_fx.BREATH_MS // 2   # one blocking read's worth of gap
    idle_fx.breathe(p, PEAK)
    assert p.intensity <= PEAK * 0.05


def test_failed_read_draws_something():
    p = FakePanel()
    cmd, uid, _ = _tap(p, None)
    assert cmd is None and uid is not None
    assert any(lit for _, lit in p.draws)
    assert idle_fx.need_repaint          # idle picture comes back after


def test_unknown_text_draws_something():
    p = FakePanel()
    cmd, _, _ = _tap(p, "zzz!!")
    assert cmd is None
    assert any(lit for _, lit in p.draws)


def test_successful_read_draws_before_return():
    p = FakePanel()
    cmd, _, log = _tap(p, "stop")
    assert cmd == "stop"
    assert log and any(lit for _, lit in p.draws)
    assert any(lit for _, lit in p.draws[log[0]:])   # completion flash itself


def test_tap_ends_breathing_and_stop_restores_peak():
    p = FakePanel()
    idle_fx._t0 = None
    idle_fx.breathe(p, PEAK)
    _tap(p, "stop")
    assert idle_fx._t0 is None
    idle_fx.breathe(p, PEAK)
    _clock[0] += idle_fx.BREATH_MS // 2
    idle_fx.breathe(p, PEAK)
    idle_fx.stop(p, PEAK)
    assert p.intensity == PEAK


def test_same_card_within_repeat_window_feeds_back_once():
    p = FakePanel()
    _, uid, _ = _tap(p, None)
    first = len(p.draws)
    assert first
    _tap(p, None, last_uid=uid, last_ms=_clock[0])
    assert len(p.draws) == first
    _clock[0] += 5000                    # card lifted and tapped again later
    _tap(p, None, last_uid=uid, last_ms=_clock[0] - 5000)
    assert len(p.draws) > first
