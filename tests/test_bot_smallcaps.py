"""Round 2's small-cap ideas on made-up prices with known answers (research/bot/smallcaps.py)."""
import os
import sys
import unittest

import numpy as np

from _load import ROOT

sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import lab                           # noqa: E402
import run_small                     # noqa: E402
import smallcaps as C                # noqa: E402
from stocks import O4                # noqa: E402

FLAT = 385


def tape(path, v=20000):
    """path: {minutes after 9:30: price}, straight lines between, one price a minute."""
    k = np.arange(O4 + 390); p = np.interp(k - O4, sorted(path), [path[x] for x in sorted(path)]); return np.stack([p, p, p, p, np.full(len(p), float(v))], 1)


def stock(path, pc, **kw): return dict(dict(s="AAA", pc=pc, yh=0.0, up=9.9, run=9.9), A=tape(path), **kw)


class Known(unittest.TestCase):
    def test_afternoon_breakout(self):
        x = stock({-300: 5, 0: 6, 60: 8, 100: 7.5, 160: 7.6, 200: 9.0, 389: 9.0}, 5.0)
        t, = C.c1([x], ("12:00", 0.90, "close"), FLAT)
        self.assertAlmostEqual(t["e"], 8.02, places=6)                                       # 7.60 + 12 x 3.5 cents, the first print over 8.01
        self.assertGreater(t["k"], O4 + 150); self.assertAlmostEqual(t["stop"], x["A"][t["k"] - 60:t["k"], 2].min())
        self.assertAlmostEqual(t["r"], t["w"] * (9.0 / 8.02 - 1 - 0.006), places=6)
        self.assertEqual(C.c1([x], ("1:00", 0.90, "close"), FLAT), [t for t in C.c1([x], ("1:00", 0.90, "close"), FLAT) if t["k"] >= O4 + 210])
        self.assertEqual(C.c1([dict(x, pc=6.0)], ("12:00", 0.90, "close"), FLAT), [])         # up only 25% at noon
        self.assertEqual(C.c1([x], ("12:00", 0.95, "close"), FLAT), [])                       # too far under the high

    def test_day_two(self):
        x = stock({0: 10, 4: 10.2, 10: 9.9, 40: 11, 389: 11}, 10.0, yh=10.5, up=1.3)
        a, = C.c2([x], (1.2, "first 5", "close"), FLAT); b, = C.c2([x], (1.2, "yesterday", "close"), FLAT)
        self.assertGreaterEqual(a["e"], 10.21); self.assertGreaterEqual(b["e"], 10.51); self.assertLess(a["k"], b["k"])
        self.assertAlmostEqual(a["stop"], a["e"] * 0.97 if a["e"] * 0.97 < 9.9 else 9.9); self.assertEqual(C.c2([x], (1.4, "first 5", "close"), FLAT), [])

    def test_the_night_plan(self):
        """Round 5: the line, the stop and the target are all known the evening before."""
        x = stock({0: 10, 20: 10.2, 40: 11.2, 60: 12.0, 389: 12}, 10.0, yh=10.49, up=1.3); t, = C.n1([x], (1.2, 0.05, 1.5), FLAT)
        self.assertAlmostEqual(t["e"], 10.5, places=6); self.assertAlmostEqual(t["stop"], 10.5 * 0.95); self.assertAlmostEqual(t["tg"], 0.075); self.assertFalse(t["stopped"]); self.assertGreaterEqual(t["px"], 10.5 * 1.075 - 1e-9)     # +1.5 times the risk
        self.assertAlmostEqual(t["w"], lab.RISK / 0.05); self.assertEqual(C.n1([x], (1.4, 0.05, 1.5), FLAT), []); self.assertEqual(C.n1([dict(x, yh=13.0)], (1.2, 0.05, 1.5), FLAT), [])            # not up enough, never got there
        self.assertEqual(C.n1([dict(x, yh=9.7)], (1.2, 0.05, 1.5), FLAT), [])                                                 # opened 3% over the line
        late = stock({0: 10, 91: 10, 95: 11, 389: 11}, 10.0, yh=10.49, up=1.3); self.assertEqual(C.n1([late], (1.2, 0.05, 1.5), FLAT), [])                         # got there after 11:00
        gap = stock({0: 10, 29: 10, 30: 11, 40: 11, 50: 10.6, 60: 12, 389: 12}, 10.0, yh=10.49, up=1.3); t, = C.n1([gap], (1.2, 0.10, 1.5), FLAT); self.assertAlmostEqual(t["e"], 10.5 * 1.02); self.assertGreater(t["k"], O4 + 40)   # jumped over it: filled at the limit, on the way back
        four = [dict(x, s=s) for s in "ABCD"]; self.assertEqual([t["s"] for t in C.n1(four, (1.2, 0.10, 1.5), FLAT)], list("ABC")); last = stock({0: 10, 20: 10.6, 389: 10.6}, 10.0, yh=10.49, up=1.3); self.assertEqual(C.n1([last], (1.2, 0.05, 1.5), FLAT)[0]["x"], O4 + 380)   # out at 3:50

    def test_panic_bounce_waits_for_the_drop_and_the_turn(self):
        x = stock({0: 9, 40: 7, 60: 7.6, 389: 7.6}, 10.0)
        t, = C.c3([x], (0.25, "early", "close"), FLAT); self.assertGreater(t["k"], O4 + 40); self.assertLessEqual(t["k"], O4 + 50); self.assertEqual((t["k"] - O4) % 5, 0)
        self.assertEqual(C.c3([x], (0.40, "early", "close"), FLAT), []); self.assertEqual(C.c3([dict(x, A=tape({0: 9, 40: 7, 60: 7.6, 389: 7.6}, 100))], (0.25, "early", "close"), FLAT), [])

    def test_first_red_day_short(self):
        x = stock({0: 11, 4: 10.8, 30: 9.5, 389: 8.0}, 10.0, run=2.5)
        t, = C.c4([x], (2.0, "gap up", "close"), FLAT); self.assertLessEqual(t["e"], 9.99); self.assertEqual(t["side"], -1)
        self.assertAlmostEqual(t["stop"], 11.0); self.assertAlmostEqual(t["cost"], 0.036); self.assertGreater(t["r"], 0)
        self.assertEqual(C.c4([dict(x, pc=11.5)], (2.0, "gap up", "close"), FLAT), []); self.assertEqual(C.c4([dict(x, run=1.8)], (2.0, "any", "close"), FLAT), [])

    def test_stop_costs_and_size(self):
        x = stock({0: 10, 4: 10.2, 10: 9.9, 20: 10.3, 30: 9.0, 389: 9.0}, 10.0, up=1.3)
        t, = C.c2([x], (1.2, "first 5", "2R"), FLAT); self.assertTrue(t["stopped"]); d = 1 - t["stop"] / t["e"]
        self.assertAlmostEqual(t["w"] * d, min(lab.RISK, 0.4 * d)); self.assertLess(t["px"], t["stop"] * 0.9901)              # 1% slippage on the stop
        self.assertAlmostEqual(C.cost(2.0), 0.01); self.assertAlmostEqual(C.cost(10.0), 0.006)
        self.assertEqual(C.c2([dict(x, A=x["A"] * [0.19, 0.19, 0.19, 0.19, 1])], (1.2, "first 5", "2R"), FLAT), [])           # under $2


class NoPeeking(unittest.TestCase):
    def test_entries_do_not_change_when_the_future_does(self):
        rng = np.random.default_rng(3); seen = dict.fromkeys(C.FN, 0)
        for n in range(400):
            m = O4 + 390; start = rng.uniform(4, 12); p = start * np.exp(np.cumsum(rng.normal(0, 0.012, m))); o = np.concatenate([[start], p[:-1]]); w = np.abs(rng.normal(0, 0.004, (2, m)))
            A = np.stack([o, np.maximum(o, p) * (1 + w[0]), np.minimum(o, p) * (1 - w[1]), p, np.full(m, 3e4)], 1)
            for kind, fn in C.FN.items():
                pc = dict(c1=0.7, c2=1, c3=1.45, c4=0.97, n1=1, n2=1)[kind] * A[O4, 0]; x = dict(s="A", pc=pc, yh=A[O4, 0] * 1.01, up=1.5, run=2.5, A=A)
                for v in C.GRID[kind]:
                    for t in fn([x], v, FLAT):
                        B = A.copy(); k = t["k"]; f = rng.uniform(0.7, 1.4); B[k + 1:, :4] *= f; B[k, 3] *= f       # everything after the entry minute, and its close
                        u, = fn([dict(x, A=B)], v, FLAT); seen[kind] += 1; self.assertEqual((u["k"], u["e"], u["stop"], u["w"]), (k, t["e"], t["stop"], t["w"]))
        self.assertTrue(all(c > 100 for c in seen.values()), seen)

    def test_random_entries_draw_from_every_stock_that_qualified(self):
        x = stock({-300: 5, 0: 6, 60: 8, 100: 7.5, 389: 7.5}, 5.0); q = []                       # near its high at noon, never breaks it
        self.assertEqual(C.c1([x], ("12:00", 0.90, "close"), FLAT, 1.0, q), []); self.assertEqual(q, [("AAA", O4 + 150, O4 + 330)])
        t = dict(day="2020-01-02", s="BBB", e=10.0, stop=9.5, side=1, tg=None, w=0.1); D = run_small.draws([t], {"v": [("2020-01-02", "AAA", 480, 660), ("2020-02-03", "BBB", 480, 660)]}, {2020: "v"}, 400)
        self.assertEqual(sorted(D), ["2020-01-02", "2020-02-03"]); self.assertEqual(sum(map(len, D.values())), 400); self.assertTrue(all(480 <= r[2] < 660 for v in D.values() for r in v))

    def test_the_final_years_are_locked(self):
        with self.assertRaises(lab.HoldoutLocked): run_small.load("c1", "2025-01-02")


class Lists(unittest.TestCase):
    def test_candidates_use_yesterdays_numbers(self):
        import tempfile, data_fetch as F
        days = ["2020-03-%02d" % d for d in (2, 3, 4, 5, 6, 9, 10, 11, 12, 13)]; f = [("d", "U10"), ("s", "U5"), ("o", "f8"), ("h", "f8"), ("l", "f8"), ("c", "f8"), ("v", "f8"), ("rawpc", "f8"), ("pc", "f8"), ("gap", "f8"),
             ("av14", "f8"), ("atr", "f8"), ("dv14", "f8"), ("n", "i2"), ("etf", "?"), ("f", "f8")]
        c = [5, 5, 5, 5, 5, 5, 8, 9, 6, 6]; rows = [(d, "AAA", c[i - 1], c[i], c[i - 1] * (0.7 if i == 8 else 1), c[i], 2e6 if i == 6 else 1e5 if i < 6 else 1.5e6, c[i - 1], c[i - 1], 1, 1e5, 1, 5e5, 14, False, 1.0) for i, d in enumerate(days) if i]
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(t + "/table"); os.makedirs(t + "/idx"); np.save(t + "/table/2020.npy", np.array(rows, dtype=f)); np.savez(t + "/idx/SPY.npz", days=np.array(days)); old, F.D = F.D, t
            try: C_ = F.small_choices([2020])
            finally: F.D = old
        self.assertEqual({d: sorted(x) for d, x in C_.items()}, {"2020-03-11": ["c2", "c4"], "2020-03-12": ["c3", "c4"]}); self.assertEqual(C_["2020-03-11"]["c2"][0]["yh"], 8); self.assertAlmostEqual(C_["2020-03-12"]["c4"][0]["run"], 1.8)


if __name__ == "__main__":
    unittest.main()
