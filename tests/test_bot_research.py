"""Regression tests for the backtest bugs found in the December 2026 audit (research/bot/REPORT.md)."""
import os
import unittest

import numpy as np

from _load import ROOT

BT = os.path.join(ROOT, "research", "backtest")


def piece(name, start, end, **g):
    """Run one function out of a research script (the scripts load data at import, so they can't be imported)."""
    with open(os.path.join(BT, name), encoding="utf-8") as f: s = f.read()
    ns = dict(np=np, O=330, **g); exec(s[s.index(start):s.index(end)], ns); return ns


def flat_day(price=10.0):
    return np.tile(np.array([price, price + .05, price - .05, price, 1e5]), (720, 1))


class EntryCandle(unittest.TestCase):
    """A candle that hits the buy trigger and the stop used to be dropped. It has to be a filled, stopped trade."""
    def setUp(self):
        self.A = flat_day(); self.A[401] = [10.0, 10.5, 9.0, 9.2, 1e5]        # trigger 10.2 and stop 9.5 in one candle

    def test_r31_keeps_the_trade(self):
        ns = piece("r31.py", "def seq(", "T = []"); ok = np.zeros(720, bool); ok[400] = True
        got = ns["seq"](self.A, 5.0, ok, lambda j: 10.2, lambda j: 9.5, 330, 420, 1, 1.3, self.A[:, 3])
        self.assertEqual([(j, k) for j, k, e, st in got], [(400, 401)])

    def test_the_exit_code_books_the_loss(self):
        ns = piece("r33.py", "def exit_at(", "TG = ")
        self.assertAlmostEqual(ns["exit_at"](self.A, 401, 10.2, 9.5, 1.5), 9.5 / 10.2 - 1)

    def test_a_breakdown_without_the_trigger_is_still_no_trade(self):
        self.A[401] = [10.0, 10.1, 9.0, 9.2, 1e5]
        ns = piece("r31.py", "def seq(", "T = []"); ok = np.zeros(720, bool); ok[400] = True
        self.assertEqual(ns["seq"](self.A, 5.0, ok, lambda j: 10.2, lambda j: 9.5, 330, 420, 1, 1.3, self.A[:, 3]), [])

    def test_no_script_drops_the_candle_any_more(self):
        for f in os.listdir(BT):
            if f.endswith(".py"):
                with open(os.path.join(BT, f), encoding="utf-8") as fh: s = fh.read()
                self.assertNotRegex(s, r"if (A\[k, 2\]|l\[k\]) <= st: break", f)


class ShortPick(unittest.TestCase):
    def test_the_10_oclock_check_reads_only_closed_candles(self):
        for f in ("r16.py", "r20.py", "r21.py", "r22.py", "r23.py"):
            with open(os.path.join(BT, f), encoding="utf-8") as fh: self.assertNotIn("O + 30, 3] < pmh", fh.read(), f)

    def test_the_stock_is_picked_before_knowing_if_it_triggers(self):
        with open(os.path.join(BT, "r21.py"), encoding="utf-8") as fh: s = fh.read()
        self.assertEqual(s.count("else: r = None"), 2)


if __name__ == "__main__":
    unittest.main()
