"""Status-reply timing: reproduce the 11-18 bench, then show the fix.

Joint plan section 3 (docs_and_design/2026-12-01-joint-plan.md). Bench data:
docs_and_design/2026-11-18-multi-controller-bench/ (the 17 MACs below are the
17 devices that answered there; analysis_run2.txt has the numbers).

Each fake device is the real ESPNowManager over wandsim's FakeRadio, polled
from its own loop every 5-60 ms (the idle loop polls once per pass). Devices
0-15 use Wand Module/lib/espnow_manager.py, device 16 uses the IconDisplay
copy (which device on the bench was the IconDisplay is not recorded; the
assignment is arbitrary). A controller broadcasts status_poll 3 times, 60 ms
apart (fleet.py POLL_REPEAT/POLL_GAP_MS). As in the bench's analyze.py, a scan
"lists" every device whose status_report reaches the controller within 6 s of
that poll.

"before" swaps in the pre-fix _schedule_status_reply (copied below, unchanged)
on both classes; "after" runs the code as it is in the trees.

Storm scans get 0-150 ms of controller latency each (the bench host's gaps ran
a little over the nominal period).
Sim limit: before the fix, the 2.5 s and 2 s storms list 12 devices where the
bench listed 16-17 and 14-16. The sim's gaps are near-exact and it models no
collisions or timing spread, so a late slot never squeezes in between polls.

Not modelled: radio collisions and controller-side drops (the bench lost under
1% of reply copies with one quiet Dial), so "after" shows the push-back fix and
slot spread only.

Run: python3 test_status_timing.py   (about a minute)
"""
import importlib.util
import os
import random
import statistics
import sys
import time

import wandsim
from wandsim import BROADCAST, Checker, FakeRadio, Wand, mac_bytes, new_sim

import espnow_manager as wand_em

ICON_LIB = os.path.join(wandsim.BB, "Stations", "IconDisplay", "lib", "espnow_manager.py")
_spec = importlib.util.spec_from_file_location("icon_espnow_manager", ICON_LIB)
icon_em = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icon_em)

MACS = """A0:F2:62:85:70:A0 A0:F2:62:85:81:D8 A0:F2:62:85:CB:FC A0:F2:62:85:D1:14
A0:F2:62:85:D6:14 A0:F2:62:85:F0:6C A0:F2:62:86:23:E4 A0:F2:62:86:28:FC
A0:F2:62:86:2E:A8 A0:F2:62:86:BE:74 A0:F2:62:86:DF:E4 A0:F2:62:86:E5:80
A0:F2:62:87:92:CC A0:F2:62:87:96:B8 A0:F2:62:87:B4:30 B4:3A:45:86:1A:5C
B4:3A:45:8A:8F:D8""".split()
N = len(MACS)
WINDOW_MS = 6000

_rng = random.Random(1)
os.urandom = lambda n: bytes(_rng.getrandbits(8) for _ in range(n))   # repeatable jitter


def legacy_schedule(self, hub_mac_str):
    """_schedule_status_reply as shipped before the joint plan."""
    now = time.ticks_ms()
    slot = self._get_own_mac_last_byte() % 16
    due = time.ticks_add(now, 400 + slot * 180)
    self._pending_report_due = due
    self._pending_report_mac = hub_mac_str
    self._pending_report_second_due = None


FIXED = {m: m.ESPNowManager._schedule_status_reply for m in (wand_em, icon_em)}


def use(mode):
    for m in (wand_em, icon_em):
        m.ESPNowManager._schedule_status_reply = legacy_schedule if mode == "before" else FIXED[m]


class Controller:
    """A Dial/Box radio: sends polls, logs (ms, sender) for every status_report."""

    def __init__(self, sim, bus, mac):
        self.sim = sim
        self.radio = FakeRadio(bus, mac_bytes(mac))
        self.radio.active(True)
        self.radio.add_peer(BROADCAST)
        self.heard = []
        self.polls = []
        orig = self.radio._rx

        def rx(src, data):
            if b'"status_report"' in data:
                self.heard.append((sim.now, src))
            orig(src, data)
        self.radio._rx = rx

    def scan_at(self, t):
        self.polls.append(t)
        for i in range(3):
            self.sim.at(t + 60 * i, lambda: self.radio.send(BROADCAST, b'{"type": "status_poll"}', False))

    def listed(self, t):
        return {s for ms, s in self.heard if t <= ms < t + WINDOW_MS}


def room(seed):
    sim, bus = new_sim()
    sim.max_ms = 10 ** 9
    rnd = random.Random(seed)
    for i, mac in enumerate(MACS):
        w = Wand(sim, bus, mac)
        if i == N - 1:                     # the IconDisplay copy
            e = icon_em.ESPNowManager()
            e.enow, e._active, e._own_mac_str = w.radio, True, mac
            w.enow = e
        w.enow.set_status_provider(lambda: 80, "wand")
        period = rnd.randint(5, 60)

        def loop(w=w, period=period):
            while True:
                w.enow.poll()
                time.sleep_ms(period)
        sim.spawn(mac, loop, wand=w, start_ms=rnd.randint(0, 60))
    return sim, bus


def storm(period_ms):
    """Poll every period_ms for 15 s: devices heard while polling continued."""
    sim, bus = room(period_ms)
    c = Controller(sim, bus, "DC:DA:0C:00:50:94")
    r = random.Random(period_ms)
    t = 1000
    while t < 1000 + 15000:
        c.scan_at(t + r.randint(0, 150))   # USB + Dial loop latency per scan
        t += period_ms
    sim.run(t + 12000)
    during = {s for ms, s in c.heard if ms < 1000 + 15000}
    after = {s for ms, s in c.heard if ms >= c.polls[-1] + 120}
    return len(during), len(after)


def poisson(mean_s, seed=7):
    """runner2.py: random gaps expovariate(mean), capped at 8 s, for 180 s."""
    sim, bus = room(seed)
    c = Controller(sim, bus, "DC:DA:0C:00:50:94")
    r = random.Random(seed)
    t = 1000
    while t < 1000 + 180000:
        c.scan_at(t)
        t += int(min(r.expovariate(1.0 / mean_s), 8.0) * 1000)
    sim.run(t + 10000)
    counts = [len(c.listed(p)) for p in c.polls if p + WINDOW_MS <= t]
    gaps = [b - a for a, b in zip(c.polls, c.polls[1:])]
    return counts, sum(gaps) / len(gaps) / 1000.0


def multi(n_ctl, seed):
    """n_ctl controllers, each scanning at random 1-3 s gaps for 60 s."""
    sim, bus = room(100 + seed)
    r = random.Random(seed)
    ctls = []
    for k in range(n_ctl):
        c = Controller(sim, bus, "DC:DA:0C:00:%02X:%02X" % (k, seed))
        t = 1000 + r.randint(0, 3000)
        while t < 61000:
            c.scan_at(t)
            t += r.randint(1000, 3000)
        ctls.append(c)
    sim.run(61000 + WINDOW_MS + 1000)
    counts = [len(c.listed(p)) for c in ctls for p in c.polls if p + WINDOW_MS <= 61000 + WINDOW_MS]
    return counts


def summary(counts):
    s = sorted(counts)
    return "min %d  median %d  max %d  (%d scans)" % (s[0], s[len(s) // 2], s[-1], len(s))


def main():
    check = Checker()
    res = {}
    for mode in ("before", "after"):
        use(mode)
        print("\n== %s the fix" % mode)
        print("   bench (one Dial, 15 s storms, devices answering while polling): "
              "3 s 17 / 2.5 s 16-17 / 2 s 14-16 / 1.5 s 9 / 1 s 3-4 / 0.5 s 2-3")
        st = {}
        for p in (3000, 2500, 2000, 1500, 1000, 500):
            st[p] = storm(p)
            print("   storm every %.1f s: during %2d, after the last poll %2d" % (p / 1000.0, st[p][0], st[p][1]))
        po = {}
        for mean in (2.5, 1.25):
            counts, gap = poisson(mean)
            po[mean] = counts
            print("   random polls, mean gap %.2f s: listed per 6 s window %s" % (gap, summary(counts)))
        print("   bench: mean gap 2.07 s min 9 median 16; mean gap 1.33 s min 3 median 12")
        mu = {}
        for n in (2, 4, 8):
            mu[n] = multi(n, n)
            print("   %d controllers, 1-3 s gaps: listed per 6 s window %s" % (n, summary(mu[n])))
        res[mode] = (st, po, mu)

    st, po, mu = res["before"]
    check("before: 3 s storm lists all %d" % N, st[3000][0] == N, str(st[3000][0]))
    check("before: 1.5 s storm loses the late slots (bench 9)", 7 <= st[1500][0] <= 10, str(st[1500][0]))
    check("before: 1 s and 0.5 s storms list only slot 0 (bench 3-4, 2-3)",
          st[1000][0] <= 4 and st[500][0] <= 4, "%d, %d" % (st[1000][0], st[500][0]))
    check("before: every device answers once polling stops", all(v[1] == N for v in st.values()))
    check("before: 1.25 s random polls drop devices (bench min 3, median 12)",
          min(po[1.25]) <= 5 and statistics.median(po[1.25]) <= 14,
          summary(po[1.25]))
    check("before: 8 controllers drop devices", min(mu[8]) < N, summary(mu[8]))

    st, po, mu = res["after"]
    check("after: every storm period lists all %d while polling" % N,
          all(v[0] == N for v in st.values()), str({p: v[0] for p, v in st.items()}))
    check("after: every random-poll window lists all %d" % N,
          all(min(c) == N for c in po.values()), str({k: summary(c) for k, c in po.items()}))
    check("after: 2, 4 and 8 controllers at 1-3 s gaps list all %d in every window" % N,
          all(min(c) == N for c in mu.values()), str({k: summary(c) for k, c in mu.items()}))
    check.finish("status timing: OK")


if __name__ == "__main__":
    main()
