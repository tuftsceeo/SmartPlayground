#!/usr/bin/env python3
"""
start_delay.py -- Splat Bar bench: do the bar's messages hold up a wand's Start?
================================================================================
Question D1 of the bug review. A spare ESP32 sends as many messages as a busy bar, then
the Start message that the Dial sends. The wand's own USB log says when its game starts.
Steps, and what a result means: START_DELAY.md. Saves nothing on either board, plays no
Splat sound, needs no Splats.

  python3 -m mpremote connect list
  python3 start_delay.py --spare PORT1 --wand PORT2           # about 8 minutes
  python3 start_delay.py --spare PORT1 --wand PORT2 --dial    # you press Start in the app

Results: runs/<date>_<time>_start/summary.md, results.json, raw.txt
"""
import argparse
import json
import os
import statistics
import sys
import time

from four_splats import HERE, BenchError, Usb, launch, mpremote

# What counts as a pass
SLOWER_S = 1.0          # typical Start, against no messages
SLOWEST_S = 5.0
LOST = 0                # Starts that never came

FILL_S = 8              # the wand's message store is full after about 6 s of 7 a second
LOST_S = 35             # by then the wand slept, read everything, and still did not start


class Delay:
    def __init__(self, spare, wand, game, log=None, dial=False):
        self.spare, self.wand, self.game, self.log, self.dial = spare, wand, game, log, dial
        self.began, self.ended, self.slept, self.acks = [], [], [], []
        self.unknown = False
        self.found = {}
        self.sent = (0, 0)
        self.rows = []
        self.heard = {"spare": self.now(), "wand": self.now()}

    def now(self):
        return time.monotonic()

    def pump(self):
        for who, usb, take in (("spare", self.spare, self.from_spare), ("wand", self.wand, self.from_wand)):
            for line in usb.lines():
                self.heard[who] = self.now()
                if self.log:
                    self.log.write(f"{self.now():.2f} {who} {line}\n")
                try:
                    take(line)
                except (ValueError, IndexError):
                    pass                            # a cut line
        if self.now() - self.heard["spare"] > 10:
            raise BenchError("The spare board went silent. The last lines are in raw.txt.")

    def from_spare(self, line):
        a = line.split()
        if line.startswith("Traceback"):
            raise BenchError("The program on the spare board stopped with an error. See raw.txt.")
        if a[0] == "W":
            self.found[a[1]] = a[2]
        elif a[0] == "S":
            self.acks.append((self.now(), a[2] == "1"))
        elif a[0] == "N":
            self.sent = (int(a[2]), int(a[3]))

    def from_wand(self, line):
        if "ignoring unknown start_game" in line:
            self.unknown = True
        elif "NFC sleeping" in line:
            self.slept.append(self.now())
        elif line.startswith("{"):
            d = json.loads(line)
            if d.get("type") == "game_start":
                self.began.append(self.now())
            elif d.get("type") == "game_end":
                self.ended.append(self.now())

    def wait(self, seconds, ready=lambda: False):
        end = self.now() + seconds
        while not ready():
            if self.now() > end:
                return False
            self.spare.nap()
            self.pump()
        return True

    # ─── The test ─────────────────────────────

    def find(self):
        for _ in range(3):
            self.spare.send("poll")
            self.wait(5)
        wands = [m for m, kind in self.found.items() if kind == "wand"]
        if len(wands) != 1:
            raise BenchError(f"{len(wands) or 'No'} wands answered the spare board. " + (
                "Switch all but the one on USB off." if wands else "Is the wand on, and near?"))
        self.mac = wands[0]

    def stop_game(self):
        n = len(self.ended)
        for _ in range(20):
            self.spare.send("stop " + self.mac)
            if self.wait(1.5, lambda: len(self.ended) > n):
                return
        raise BenchError("The game on the wand did not stop.")

    def start(self, limit, by_hand=False):
        """When Start was sent, and seconds until the game started or None."""
        n, asked = len(self.began), len(self.acks)
        if by_hand:
            self.spare.ask("   Press Start in the app, and Enter here at the same moment. ")
            at = self.now()
        else:
            self.spare.send(f"start {self.mac} {self.game}")
            if not self.wait(5, lambda: len(self.acks) > asked):
                raise BenchError("The spare board did not send Start. See raw.txt.")
            at = self.acks[-1][0]
        ok = self.wait(limit, lambda: len(self.began) > n)
        return at, (round(max(0, self.began[-1] - at), 2) if ok else None)

    def wake(self):
        """A game started and stopped: the wand is awake for the next 30 s."""
        if self.start(15)[1] is None:
            return False
        self.stop_game()
        return True

    def run(self, rates, tries):
        print("Looking for the wand (15 s).")
        self.find()
        self.spare.send("stop " + self.mac)         # if a game was running
        self.wait(2)
        if not self.wake() and not self.dial:
            raise BenchError(f"The wand has no game '{self.game}'. Try another with --game." if self.unknown else
                             "The wand on USB did not start its game. Is it the wand that is on?")
        for rate in rates:
            print(f"\n{rate} messages a second. " + ("" if self.dial else "Touch nothing."))
            for i in range(tries):
                self.spare.send(f"rate {rate}")
                self.wait(FILL_S)
                asked, before = len(self.acks), self.sent
                at, took = self.start(LOST_S, self.dial)
                self.wait(1.5)                      # one more count from the spare board
                row = dict(rate=rate, took=took, confirmed=None if self.dial else self.acks[asked][1],
                           asleep=any(at < t and (took is None or t < at + took) for t in self.slept),
                           sent=self.sent[0] - before[0], refused=self.sent[1] - before[1])
                self.rows.append(row)
                print(f"   {i + 1:2}: " + ("never started" if took is None else f"started after {took} s")
                      + ("" if row["confirmed"] is not False else ", not confirmed by the wand's radio"))
                self.spare.send("rate 0")
                if took is not None:
                    self.stop_game()
                else:
                    self.wait(3)
                    self.wake()

    def finish(self):
        self.spare.send("rate 0")
        self.wait(1)

    # ─── Results ──────────────────────────────

    def by_rate(self):
        out = {}
        for r in self.rows:
            out.setdefault(r["rate"], []).append(r)
        return {k: dict(tries=len(v), lost=sum(r["took"] is None for r in v),
                        unconfirmed=sum(r["confirmed"] is False for r in v),
                        after_sleep=sum(r["asleep"] and r["took"] is not None for r in v),
                        typical=statistics.median([r["took"] for r in v if r["took"] is not None] or [-1]),
                        slowest=max([r["took"] for r in v if r["took"] is not None] or [-1]))
                for k, v in out.items()}

    def verdict(self):
        d = self.by_rate()
        quiet, busy = d.get(0), {k: v for k, v in d.items() if k}
        if not quiet or not busy:
            return None, "Not enough tries to say anything."
        if quiet["lost"] or quiet["slowest"] > SLOWEST_S:
            return None, "Start was late or lost without any messages too, so this run says nothing about the bar."
        bad = [k for k, v in busy.items() if v["lost"] > LOST or v["slowest"] > SLOWEST_S
               or v["typical"] - quiet["typical"] > SLOWER_S]
        if bad:
            return False, "At %s messages a second the wand's Start is late or lost." % " and ".join(map(str, bad))
        return True, "The bar's messages do not hold up Start on this wand."

    def summary(self, note):
        ok, why = self.verdict()
        s = ["# Splat Bar bench: Start next to a busy bar (D1)", "", note, "",
             f"**{'NO RESULT' if ok is None else 'PASS' if ok else 'FAIL'}: {why}**", "",
             "| Messages a second | Tries | Never started | Typical | Slowest | "
             "Started only once the wand slept | Radio did not confirm |", "|" + "---|" * 7]
        for k, v in self.by_rate().items():
            s.append("| {} | {tries} | {lost} | {typical} s | {slowest} s | {after_sleep} | {unconfirmed} |".format(
                k, **v).replace("-1 s", "-"))
        return "\n".join(s) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--spare", required=True, metavar="PORT", help="the ESP32 that sends")
    p.add_argument("--wand", required=True, metavar="PORT")
    p.add_argument("--rates", type=int, nargs="+", default=[0, 7], help="messages a second (default 0 7)")
    p.add_argument("--tries", type=int, default=10)
    p.add_argument("--game", default="rainbow")
    p.add_argument("--dial", action="store_true", help="you press Start in ChatBroadcast, on the real Dial")
    p.add_argument("--external-antenna", action="store_true", help="only for a spare C6 with a u.FL antenna fitted")
    a = p.parse_args()
    if a.spare == a.wand:
        p.error("the two boards need two ports")
    folder = os.path.join(HERE, "runs", time.strftime("%Y-%m-%d_%H%M%S") + "_start")
    spare = wand = bench = None
    note = "Stopped early."
    try:
        out = mpremote(a.spare, "exec", "import os; print('SB', os.uname().machine, '|', os.listdir('/'))")
        if "SB " not in out:
            raise BenchError(f"Unexpected answer from the spare board: {out!r}")
        if "'main.py'" in out:
            raise BenchError("The spare board has its own main.py, which would use the radio too. "
                             "Use a board with only MicroPython on it. Nothing was changed.")
        with open(os.path.join(HERE, "start_traffic.py"), encoding="utf-8") as f:
            boot = f.read()
        launch(a.spare, boot.replace("ANTENNA = 0", "ANTENNA = 1") if a.external_antenna else boot)
        os.makedirs(folder)
        with open(os.path.join(folder, "raw.txt"), "w", encoding="utf-8") as log:
            spare, wand = Usb(a.spare), Usb(a.wand, talk=False)
            bench = Delay(spare, wand, a.game, log, a.dial)
            try:
                bench.run(a.rates, a.tries)
                note = f"Complete run, {'Start pressed by hand' if a.dial else 'Start sent by the spare board'}."
            finally:
                try:
                    bench.finish()
                except (BenchError, OSError) as e:
                    print("  " + str(e))
                with open(os.path.join(folder, "results.json"), "w", encoding="utf-8") as f:
                    json.dump(dict(rows=bench.rows, by_rate=bench.by_rate()), f)
                with open(os.path.join(folder, "summary.md"), "w", encoding="utf-8") as f:
                    f.write(bench.summary(note))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (BenchError, OSError) as e:
        print("\nSTOPPED: " + str(e))
    finally:
        for usb in (spare, wand):
            if usb:
                usb.close()
        if spare:
            try:
                mpremote(a.spare, "reset", resume=False)
            except BenchError as e:
                print("  " + str(e))
    if bench:
        print("\n" + bench.summary(note) + "\nSaved in " + folder)
    return 0 if bench and bench.verdict()[0] is not None and note != "Stopped early." else 1


if __name__ == "__main__":
    sys.exit(main())
