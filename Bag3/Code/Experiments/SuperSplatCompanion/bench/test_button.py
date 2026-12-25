"""Bag3 experiment: super splat companion bench. Off-device test of the button test."""
import threading
import unittest

import button_test as bt
from fake_boards import FakeSplat
from test_bench import connect

SHORT = [(n, light, s / 8, ask, text) for n, light, s, ask, text in bt.PHASES]


class Button(unittest.TestCase):
    def go(self, person=True, answers=True):
        splat = FakeSplat()
        splat.answers = answers
        c6 = connect(splat)
        self.addCleanup(c6.close)
        bt.find(c6)
        if person:
            take = splat.take

            def watch(d):               # a person who follows the lights
                take(d)
                if d[:2] == b"\x03\x00":
                    threading.Timer(0.05, splat.press, (False,)).start()
                elif d[4:] == bytes(bt.GREEN):
                    threading.Timer(0.1, splat.press, (True,)).start()
                elif d[4:] == bytes(bt.BLUE):
                    for i in range(5):
                        threading.Timer(0.1 + i * 0.16, splat.press, (True,)).start()
                        threading.Timer(0.18 + i * 0.16, splat.press, (False,)).start()
            splat.take = watch
        marks, replies = bt.run(c6, SHORT, 0.02)
        # the "2 s after letting go" allowance does not shrink with the phases, so stretch time
        t0 = marks[0][1]
        marks = [(n, (a - t0) * 8, (b - t0) * 8, k) for n, a, b, k in marks]
        return bt.report(marks, [((t - t0) * 8, h, x) for t, h, x in replies])

    def test_follows_the_button(self):
        good, lines = self.go()
        text = "\n".join(lines)
        self.assertTrue(good, text)
        self.assertIn("by own messages:** 5 presses, 5 releases", text)
        self.assertIn("1 messages saying down came by themselves.", text)

    def test_nobody_pressed(self):
        good, lines = self.go(person=False)
        self.assertFalse(good)
        self.assertIn("0 of ", "\n".join(lines))

    def test_no_answers(self):
        good, lines = self.go(answers=False)
        self.assertFalse(good)
        self.assertIn("no answers at all", "\n".join(lines))

    def test_joined_and_foreign_messages(self):
        got = bt.states([(1, 3, "05000005000f"), (2, 3, "00201300"), (3, 3, "03000f"), (4, 3, "")])
        self.assertEqual(got, [(1, 5, False), (1, 5, True), (3, 3, True)])
