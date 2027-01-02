"""
bar_bluetooth.py -- the Bluetooth board's program
=================================================
NOT VERIFIED ON HARDWARE. Holds the Splats and does what the main board says. Started by
boards/bluetooth/main.py, after the radio has its memory.

- The main board saves which Splat belongs to which spot. Until it has said so, nothing
  is connected and nothing is paired. Later changes go back to it, as SPOTS.
- Every press goes out as EVENT with the number of presses so far. STATE repeats that
  number, so the main board finds out about any press whose message was lost.
- When the main board restarts, the Splats stay connected and their notes stop.
"""

import time

import bar_config as cfg
import bar_link as L
from bar_splats import BarSplats


class BluetoothBoard:
    def __init__(self, uart, dog=None, tick=None):
        self.bar = BarSplats()
        self.n = len(self.bar.links)
        self.link = L.Link(uart, self.n)
        self.dog = dog
        self._tick = tick                # reads USB, so that Ctrl-C works
        self.loaded = False              # the main board has sent its Splats
        self.counts = bytearray(self.n)  # presses so far
        self.down = [False] * self.n
        self.refused = 0
        self._told = None                # the addresses the main board has from us
        self._mark = None
        self._restarts = 0
        self._dirty = list(range(self.n))    # spots whose STATE goes out first
        self._next = 0
        self._state_at = time.ticks_ms()

    def step(self):
        """One pass of the loop, without the sleep."""
        if self.dog:
            self.dog.feed()
        if self._tick:
            self._tick()
        for kind, d in self.link.poll():
            if kind == L.CMD:
                self._cmd(d)
            elif kind == L.SPOTS and not self.loaded:
                self.loaded = True
                self.bar.load(L.unpack_spots(d))
            elif kind == L.SPOTS:
                self._told = None        # it restarted: it gets ours
            elif kind == "up":
                self._told = None
                self._dirty = list(range(self.n))
        if self.link.restarts != self._restarts:
            self._restarts = self.link.restarts
            for spot in range(self.n):
                self.bar.do(spot, "note_off")
        if self.loaded:
            self.bar.service()
        self._presses()
        for spot, what in self.bar.changes:
            self._touch(spot)
        self.bar.changes.clear()
        self._tell()

    def _touch(self, spot):
        if spot not in self._dirty:
            self._dirty.append(spot)

    def _presses(self):
        while True:
            ev = self.bar.next_press()
            if ev is None:
                return
            spot, down = ev
            self.down[spot] = down
            if down:
                self.counts[spot] = (self.counts[spot] + 1) & 255
            # Refused while the link is down or full: the count in STATE makes up for it.
            self.link.send(L.EVENT, L.pack_event(spot, down, self.counts[spot]))

    def _cmd(self, d):
        try:
            spot, name, option = L.unpack_cmd(d)
            if spot != L.ALL:
                if self.bar.do(spot, name, option):
                    self._touch(spot)
            elif name == "mark":
                self._mark = int(option)
            else:
                self.refused += 1
        except (ValueError, KeyError, IndexError):
            self.refused += 1

    def _tell(self):
        link, now = self.link, time.ticks_ms()
        if not link.up:
            return
        if self._mark is not None and link.send(L.EVENT, L.pack_event(L.ALL, False, self._mark)):
            self._mark = None
        addrs = self.bar.addrs()
        # Nothing is told before it has sent its own, or it would forget them all.
        if self.loaded and addrs != self._told:
            if link.send(L.SPOTS, L.pack_spots(addrs + [None] * (cfg.SPOTS - self.n)), key="spots"):
                self._told = addrs
        # STATE overtakes other messages. A new Splat must not pass for the one that had its
        # spot, so first the main board has to know the address.
        if addrs != self._told or link.unheard("spots"):
            return
        # One STATE per pass at most: changed spots first, the others in turn.
        if self._dirty:
            spot = self._dirty.pop(0)
        elif time.ticks_diff(now, self._state_at) >= cfg.STATE_MS // self.n:
            self._state_at = now
            self._next = (self._next + 1) % self.n
            spot = self._next
        else:
            return
        link.send_now(L.STATE, L.pack_state(spot, self.bar.state(spot), self.down[spot],
                                            self.counts[spot], self.bar.leds[spot]))


def start():
    """On the board. Never returns."""
    import stdin_drain
    from bar_watchdog import Watchdog, run
    dog = Watchdog()
    board = BluetoothBoard(L.open_uart(), dog, stdin_drain.Drainer().tick)
    try:
        import bar_bench                 # only there when bench/two_boards.py put it there
        bar_bench.Bench(board)
    except ImportError:
        pass

    def loop(dog):
        dog.start()
        while True:
            board.step()
            time.sleep_ms(1)

    run(loop, dog, lambda: board.bar.close_all())
