"""The paper test's pass/fail rules (research/bot/judge.py) and the live-against-backtest comparison."""
import csv
import datetime
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from _load import ROOT
from test_bot_paper import QUIET, bars, past

sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import feed as F                     # noqa: E402
import judge                         # noqa: E402
import market_calendar as cal        # noqa: E402
import paper                         # noqa: E402

CFG = dict(id="t", account=25000.0, books=[dict(name="A", symbol="QQQ", band=1.0, sides="both", every=30)])
LIM = dict(min_trades=100, min_weeks=6, min_live=80, min_match=80, max_lag=.01, max_drop=-8.9, min_total=0.0, min_pf=1.0, min_without_best5=-7.1, pass_means="m")
CMP = dict(same=95, live=100, replay=100, live_total=3.0, replay_total=3.5)
DAYS = cal.previous_sessions("2026-06-30", 50)


def trades(n=100, pct=lambda i: .3 if i % 2 else -.2, **over):
    out = []
    for i in range(n):
        p = pct(i); t = dict(id="t%d" % i, book="A", mode="live", day=DAYS[i % 50], entry=500.0, stop=498.0, shares=60, exit=501.0, entry_time="10:00", exit_time="15:00", why_out="x", costs=1.0, pnl=250 * p, pnl_pct=p, equity_after=25000 + 250 * p); t.update(over); out.append(t)
    return out


def verdicts(T, L=(), cmp=CMP): return {" ".join(r.split(" ")[:5]): ok for r, _, ok in judge.checks(T, list(L) or [dict(day=d, what="day done") for d in DAYS], LIM, 25000, cmp)}


class Rules(unittest.TestCase):
    def test_a_clean_test_passes_every_rule(self): self.assertEqual(set(verdicts(trades()).values()), {True})

    def test_too_early_until_there_are_enough_trades_and_weeks(self):
        v = verdicts(trades(99)); self.assertEqual(sum(x is None for x in v.values()), 6); short = [dict(t, day=DAYS[i % 5]) for i, t in enumerate(trades(pct=lambda i: .01))]; self.assertIn(None, verdicts(short).values()); self.assertIsNone(verdicts(trades(), cmp=None)["live no more than 0.010%"])

    def test_risk_is_measured_against_the_account_at_that_moment(self):
        """$25,000. First trade: 125 shares, $1 to the stop, loses $1,000 at 10:30. A second one, opened at 10:10 while the first still runs, risks 125 of 25,000. A third, opened at 10:30, risks 125 of 24,000."""
        t = lambda a, b, pnl, eq: dict(book="A", day="2026-03-02", entry=10.0, stop=11.0, shares=125, entry_time=a, exit_time=b, pnl=pnl, equity_after=eq)
        self.assertEqual([round(r, 4) for r in judge.risks([t("10:00", "10:30", -1000.0, 24000.0), t("10:10", "11:00", 500.0, 24500.0), t("10:30", "11:00", 0.0, 24500.0)])], [0.5, 0.5, round(100 * 125 / 24000, 4)]); self.assertEqual(judge.risks([]), [])

    def test_each_rule_can_fail(self):
        one = lambda **o: [dict(trades(1)[0], **o)] + trades(100)[1:]
        for name, T, kw in (("risk a trade never above", one(stop=490.0), {}), ("no day worse than -2.2%", one(pnl_pct=-2.5), {}), ("every trade closed before the", one(exit_time="15:58"), {}), ("every trade closed before the", one(why_out="ERROR: off"), {}),
                            ("total loss never past -8.9%", trades(pct=lambda i: -.15), {}), ("total result at least +0.0%", trades(pct=lambda i: -.05 if i % 2 else .04), {}), ("profit factor at least 1.00", trades(pct=lambda i: -.05 if i % 2 else .04), {}),
                            ("still not losing much without", trades(pct=lambda i: 4.0 if i < 5 else -.08), {}), ("at least 80% of trades", trades(mode="replay"), {}), ("live no more than 0.010%", trades(), dict(cmp=dict(CMP, live_total=1.0))), ("data errors on at most", trades(), dict(L=[dict(day=d, what=w) for d in DAYS for w in ("day done", "error")]))):
            self.assertIs(verdicts(T, **kw)[name], False, name)
        self.assertFalse(dict((r, ok) for r, _, ok in judge.checks(trades(), [dict(day=d, what="day done") for d in DAYS], LIM, 25000, dict(CMP, same=70)))["at least 80% of live trades match the replay"])

    def test_a_broken_safety_rule_fails_the_test_on_day_one(self):
        d = tempfile.mkdtemp(); tr = paper.Trader(d, CFG, out=QUIET); tr.day = DAYS[0]; tr.st["started"] = DAYS[0]; tr.save(); tr.trade({k: v for k, v in dict(trades(1)[0], stop=480.0, symbol="QQQ", side="long", signal_time="10:00", entry_time="10:00", why_in="w", config="t").items()})
        lim = os.path.join(d, "lim.json")
        with open(lim, "w") as f: json.dump(LIM, f)
        self.assertIn("VERDICT: FAIL", judge.report(d, CFG, lim))


class Compare(unittest.TestCase):
    def test_live_trades_are_checked_against_a_replay_of_the_same_day(self):
        day = "2026-03-02"; A = bars({0: 100, 390: 106}); d = tempfile.mkdtemp(); tr = paper.Trader(d, CFG, mode="live", out=QUIET); tr.open_day(day, {"QQQ": past(day)})
        for k in range(1, 390): tr.minute(k, {"QQQ": A}, lambda s, side: float(A[k, 0]) + side * .01)
        tr.close_day()
        with mock.patch.object(F, "day_bars", lambda s, days, feed: {x: A if x == day else past(day)[x] for x in days if x == day or x in past(day)}), mock.patch.object(paper, "history", lambda c, x: {"QQQ": past(x)}): r = paper.compare(d, CFG, QUIET)
        self.assertEqual((r["days"], r["live"], r["replay"], r["same"]), (1, 1, 1, 1)); self.assertLess(r["live_total"], r["replay_total"]); self.assertGreater(r["live_total"], r["replay_total"] - .05)
        with open(os.path.join(d, "trades.csv")) as f: self.assertEqual(len(list(csv.DictReader(f))), 1)                 # comparing adds nothing to the real books
        self.assertTrue(datetime.date.fromisoformat(r["last"]))


if __name__ == "__main__":
    unittest.main()
