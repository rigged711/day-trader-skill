"""The paper trader's safety rules and bookkeeping, on made-up prices with known answers (research/bot)."""
import csv
import datetime
import json
import math
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

from _load import ROOT

BOT = os.path.join(ROOT, "research", "bot")
sys.path.insert(0, BOT)
import feed as F                     # noqa: E402
import lab                           # noqa: E402
import market_calendar as cal        # noqa: E402
import paper                         # noqa: E402
import s1_noise as s1                # noqa: E402
from risk import Risk                # noqa: E402

DAY = "2026-03-02"
QUIET = lambda *a: None


def bars(path, n=390):
    """path: {minute: price}, straight lines between; every minute has a 1-cent range and volume 1,000."""
    k = sorted(path); p = np.interp(np.arange(n + 1), k, [path[x] for x in k]); A = np.full((390, 6), np.nan)
    for t in range(n): A[t] = [p[t], max(p[t], p[t + 1]) + .005, min(p[t], p[t + 1]) - .005, p[t + 1], 1000, (p[t] + p[t + 1]) / 2]
    return A


def past(day=DAY, swing=1.0, n=17):
    """Quiet earlier days that open and close at 100 and move `swing` during the day."""
    return {d: bars({0: 100, 195: 100 + swing, 390: 100}, cal.close_minute(d)) for d in cal.previous_sessions(day, n)}


def trader(books=None, state=None, **kw):
    cfg = dict(id="t", account=25000.0, books=books or [dict(name="A", symbol="QQQ", band=1.0, sides="both", every=30)])
    return paper.Trader(state or tempfile.mkdtemp(), cfg, out=QUIET, **kw)


def rows(tr):
    p = os.path.join(tr.dir, "trades.csv")
    if not os.path.exists(p): return []
    with open(p) as f: return list(csv.DictReader(f))


def play(tr, path, day=DAY, upto=None, **kw):
    tr.open_day(day, {"QQQ": past(day)}); A = s1.fill_forward(bars(path, cal.close_minute(day))[None], [day])[0]
    for k in range(1, upto or tr.close_min): tr.minute(k, {"QQQ": A}, **kw)
    return A


class RiskRules(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(); self.r = Risk(self.d); self.r.new_day(25000)

    def test_never_more_than_half_a_percent_at_risk(self):
        for stop in (99.9, 99, 95, 80):
            n, _ = self.r.entry(1, 100, stop, 25000, 0, 60, 390); self.assertLessEqual(n * (100 - stop), 125 + 1e-9); self.assertLessEqual(n * 100, 25000)
        self.assertEqual(self.r.entry(1, 100, 95, 25000, 0, 60, 390)[0], 25)
        self.assertEqual(self.r.entry(1, 100, 99.9, 25000, 0, 60, 390)[0], 250)      # capped by the account, no margin

    def test_every_trade_needs_a_stop_on_the_right_side(self):
        for side, stop in ((1, None), (1, 101), (1, 100), (-1, 99)): self.assertEqual(self.r.entry(side, 100, stop, 25000, 0, 60, 390)[0], 0)

    def test_two_percent_daily_loss_halts(self):
        self.assertIsNone(self.r.equity(24501)); self.assertIn("daily loss", self.r.equity(24500)); self.assertEqual(self.r.entry(1, 100, 99, 24500, 0, 60, 390)[0], 0)
        self.assertIn("daily loss", self.r.must_exit(60, 390)); self.r.new_day(24500); self.assertIsNone(self.r.halt)

    def test_the_last_trade_cannot_push_the_day_past_two_percent(self):
        n, _ = self.r.entry(1, 100, 99, 24550, 0, 60, 390); self.assertEqual(n, 50)      # only $50 of today's $500 is left

    def test_kill_switch(self):
        with open(os.path.join(self.d, "KILL"), "w"): pass
        self.assertEqual(self.r.entry(1, 100, 99, 25000, 0, 60, 390)[0], 0); self.assertEqual(self.r.must_exit(60, 390), "kill switch")

    def test_stale_data(self):
        self.assertEqual([self.r.feed(a, False) for a in (0, 3, 4, 9)], ["ok", "ok", "block", "block"]); self.assertIsNone(self.r.halt)
        self.assertEqual(self.r.entry(1, 100, 99, 25000, 0, 60, 390, "stale")[0], 0)
        self.assertEqual(self.r.feed(7, True), "halt"); self.assertIn("stale", self.r.halt)

    def test_three_errors_in_a_row_halt(self):
        self.r.error("a"); self.r.error("b"); self.r.ok(); self.r.error("c"); self.r.error("d"); self.assertIsNone(self.r.halt); self.r.error("e"); self.assertIn("3 errors", self.r.halt)

    def test_flat_before_the_close_and_no_late_entries(self):
        self.assertIsNone(self.r.must_exit(384, 390)); self.assertEqual(self.r.must_exit(385, 390), "end of day"); self.assertEqual(self.r.must_exit(205, 210), "end of day")
        self.assertGreater(self.r.entry(1, 100, 99, 25000, 0, 360, 390)[0], 0); self.assertEqual(self.r.entry(1, 100, 99, 25000, 0, 361, 390)[0], 0)


class Sessions(unittest.TestCase):
    def test_trend_day_is_bought_and_sold_before_the_close(self):
        tr = trader(); A = play(tr, {0: 100, 390: 106}); r = rows(tr); self.assertEqual(len(r), 1); r = r[0]
        self.assertEqual((r["side"], r["exit_time"], r["why_out"]), ("long", "15:55", "end of day")); self.assertAlmostEqual(float(r["exit"]), A[385, 0], 3)
        self.assertIn("usual range", r["why_in"]); self.assertLess(float(r["stop"]), float(r["entry"]))
        gross = int(r["shares"]) * (float(r["exit"]) - float(r["entry"])); self.assertAlmostEqual(float(r["pnl"]), gross - float(r["costs"]), 1); self.assertGreater(float(r["costs"]), 0)

    def test_fills_come_after_the_signal(self):
        tr = trader(); A = play(tr, {0: 100, 390: 106}); r = rows(tr)[0]; k = int(r["entry_time"][:2]) * 60 + int(r["entry_time"][3:]) - 570
        self.assertAlmostEqual(float(r["entry"]), A[k, 0], 3)                                  # the open of the bar after the one that gave the signal

    def test_quiet_day_no_trade_but_logged(self):
        tr = trader(); play(tr, {0: 100, 390: 100.05}); self.assertEqual(rows(tr), [])
        with open(os.path.join(tr.dir, "decisions.jsonl")) as f: log = [json.loads(x) for x in f]
        self.assertEqual(sum(x["what"] == "no trade" for x in log), 12)                       # 10:00 to 15:30, one line and a reason each
        self.assertTrue(all("noise band" in x["msg"] for x in log if x["what"] == "no trade"))

    def test_crash_hits_the_stop_and_loses_about_half_a_percent(self):
        tr = trader(); path = {0: 100, 30: 102, 40: 102.2, 41: 95, 390: 95}; play(tr, path, upto=45); r = rows(tr)[0]
        self.assertEqual(r["why_out"], "stop"); self.assertLessEqual(float(r["exit"]), float(r["stop"]) + 1e-6); self.assertGreater(float(r["pnl_pct"]), -0.60); self.assertLess(float(r["pnl_pct"]), -0.40)

    def test_no_day_loses_much_more_than_two_percent(self):
        path = {0: 100}
        for i in range(12): path[30 + 30 * i] = 102 if i % 2 == 0 else 98                       # whipsaw all day
        tr = trader([dict(name="A", symbol="QQQ", band=0.2, sides="both", every=30)]); play(tr, path); eq = tr.books[0].s["equity"]; self.assertGreater(eq, 25000 * 0.978)

    def test_kill_switch_closes_and_blocks(self):
        tr = trader(); A = play(tr, {0: 100, 390: 106}, upto=100); self.assertTrue(tr.books[0].pos); open(os.path.join(tr.dir, "KILL"), "w").close()
        for k in range(100, 200): tr.minute(k, {"QQQ": A})
        r = rows(tr); self.assertEqual((len(r), r[0]["why_out"], r[0]["exit_time"]), (1, "kill switch", paper.hm(100))); self.assertIsNone(tr.books[0].pos)

    def test_half_day_is_flat_by_1255(self):
        tr = trader(); play(tr, {0: 100, 210: 106}, day="2026-11-27"); self.assertEqual(rows(tr)[0]["exit_time"], "12:55")

    def test_restart_keeps_the_trade_and_does_not_repeat_it(self):
        d = tempfile.mkdtemp(); tr = trader(state=d); A = play(tr, {0: 100, 390: 106}, upto=95); before = dict(tr.books[0].pos)
        tr2 = trader(state=d); tr2.open_day(DAY, {"QQQ": past()}); self.assertEqual(tr2.books[0].pos["id"], before["id"])
        for k in range(94, 390): tr2.minute(k, {"QQQ": A})
        self.assertEqual(len(rows(tr2)), 1); self.assertEqual(tr2.books[0].s["traded"], 1)

    def test_a_trade_left_open_overnight_is_closed_and_flagged(self):
        d = tempfile.mkdtemp(); tr = trader(state=d); play(tr, {0: 100, 390: 106}, upto=95); nxt = "2026-03-03"; H = past(nxt); H[DAY] = bars({0: 100, 390: 106})
        tr2 = trader(state=d); tr2.open_day(nxt, {"QQQ": H}); self.assertIsNone(tr2.books[0].pos); self.assertIn("ERROR", rows(tr2)[0]["why_out"])

    def test_changed_rules_need_a_new_test(self):
        d = tempfile.mkdtemp(); trader(state=d).save()
        with self.assertRaises(SystemExit): paper.Trader(d, dict(id="other", account=1, books=[]), out=QUIET)

    def test_matches_the_backtest(self):
        rng = np.random.default_rng(3); days = cal.previous_sessions("2026-06-30", 40); B = []
        for d in days:
            n = cal.close_minute(d); p = 100 * np.exp(np.cumsum(np.concatenate([[0], rng.normal(0, 0.0009, n)]))); A = np.full((390, 6), np.nan)
            A[:n, 0], A[:n, 3] = p[:-1], p[1:]; A[:n, 1] = np.maximum(p[:-1], p[1:]) * 1.0002; A[:n, 2] = np.minimum(p[:-1], p[1:]) * 0.9998; A[:n, 4] = 1000; A[:n, 5] = p[1:]; B.append(A)
        X = s1.fill_forward(np.array(B), days); P = s1.prepare(X); n = 0
        for every, sides in ((30, "both"), (60, "long")):
            tr = trader([dict(name="A", symbol="QQQ", band=1.0, sides=sides, every=every)], mode="practice")
            for i in range(17, 40): paper.replay_day(tr, days[i], {"QQQ": B[i]}, {"QQQ": {days[j]: B[j] for j in range(i - 17, i)}})
            want = [t for t in s1.run(np.array(days), X, P, (1.0, "QQQ", sides, every), start=17)]; got = rows(tr); n += len(want)
            self.assertEqual([(t["day"], paper.hm(t["k"]), paper.hm(t["x"])) for t in want], [(g["day"], g["entry_time"], g["exit_time"]) for g in got])
            for t, g in zip(want, got): self.assertAlmostEqual(100 * t["r"], float(g["pnl_pct"]), delta=0.05)
        self.assertGreater(n, 20)


class LiveLoop(unittest.TestCase):
    """The whole live loop against a fake clock and a fake feed."""
    def go(self, path, quote=None, fail=None, start=(9, 25), during=None):
        d = tempfile.mkdtemp(); now = [datetime.datetime(2026, 3, 2, *start, tzinfo=F.ET)]; A = bars(path)
        cfg = dict(id="t", account=25000.0, books=[dict(name="A", symbol="QQQ", band=1.0, sides="both", every=30)])
        minute = lambda: (now[0].hour - 9) * 60 + now[0].minute - 30
        def day_bars(sym, days, feed):
            if feed == "sip": return {x: past()[x] for x in days if x in past()}
            if fail and fail(minute()): raise F.FeedError("down")
            X = A.copy(); X[max(minute(), 0):] = np.nan; return {days[0]: X}
        def q(sym):
            k = min(max(minute(), 0), 389); p = A[k, 0]; return quote(k, p) if quote else (p - .01, p + .01, 1)
        def sleep(s):
            now[0] += datetime.timedelta(seconds=s)
            if during: during(minute(), d)
        with mock.patch.object(paper, "load_config", return_value=cfg), mock.patch.object(F, "day_bars", day_bars), mock.patch.object(F, "quote", q), mock.patch.object(paper, "history", lambda c, day: {"QQQ": past()}):
            paper.run_live(d, clock=lambda: now[0], sleep=sleep, out=QUIET)
        with open(os.path.join(d, "decisions.jsonl")) as f: log = [json.loads(x) for x in f]
        p = os.path.join(d, "trades.csv")
        return (list(csv.DictReader(open(p))) if os.path.exists(p) else []), log

    def test_a_whole_day(self):
        t, log = self.go({0: 100, 390: 106}); self.assertEqual(len(t), 1); self.assertEqual((t[0]["mode"], t[0]["exit_time"]), ("live", "15:55")); self.assertEqual(log[-1]["what"], "day done")

    def test_buys_at_the_ask_and_sells_at_the_bid(self):
        t, _ = self.go({0: 100, 390: 106}); A = bars({0: 100, 390: 106}); k = int(t[0]["entry_time"][:2]) * 60 + int(t[0]["entry_time"][3:]) - 570
        self.assertAlmostEqual(float(t[0]["entry"]), A[k, 0] + .01, 3); self.assertAlmostEqual(float(t[0]["exit"]), A[385, 0] - .01, 3)

    def test_feed_down_with_a_trade_open_halts_and_closes_when_it_can(self):
        t, log = self.go({0: 100, 390: 106}, fail=lambda k: 120 <= k < 126); self.assertEqual(sum(x["what"] == "error" for x in log), 6); self.assertEqual(len(t), 1); self.assertIn("3 errors in a row", t[0]["why_out"]); self.assertEqual(t[0]["exit_time"], paper.hm(126))

    def test_one_bad_minute_is_survived(self):
        t, log = self.go({0: 100, 390: 106}, fail=lambda k: k == 120); self.assertEqual(t[0]["why_out"], "end of day")

    def test_broken_quote_means_no_fill(self):
        t, log = self.go({0: 100, 390: 106}, quote=lambda k, p: (p - 5, p + 5, 1)); self.assertEqual(t, []); self.assertTrue(any("quote can't be used" in x["msg"] for x in log))

    def test_kill_switch_while_running(self):
        def during(k, d):
            if k == 150 and not os.path.exists(os.path.join(d, "KILL")): open(os.path.join(d, "KILL"), "w").close()
        t, _ = self.go({0: 100, 390: 106}, during=during); self.assertEqual((len(t), t[0]["why_out"]), (1, "kill switch")); self.assertIn(t[0]["exit_time"], (paper.hm(150), paper.hm(151)))

    def test_pause_blocks_entries_but_still_closes_the_open_trade(self):
        def early(k, d): k == 5 and open(os.path.join(d, "PAUSE"), "w").close()
        t, log = self.go({0: 100, 390: 106}, during=early); self.assertEqual(t, []); self.assertTrue(any("refused: paused" in x["msg"] for x in log))
        def later(k, d): k == 150 and open(os.path.join(d, "PAUSE"), "w").close()
        t, _ = self.go({0: 100, 390: 106}, during=later); self.assertEqual([x["why_out"] for x in t], ["end of day"])

    def test_heartbeat_and_equity_samples(self):
        seen = {}
        def during(k, d):
            p = os.path.join(d, "heartbeat.json")
            if k == 200 and os.path.exists(p):
                with open(p) as f: seen.update(json.load(f), dir=d)
        self.go({0: 100, 390: 106}, during=during); v = seen["view"]["QQQ"]; self.assertEqual((seen["status"], seen["feed"], seen["next_check"]["A"]), ("running", "ok", "13:00"))
        self.assertAlmostEqual(v["price"], 100 + 6 * 199.5 / 390, delta=.05); self.assertLess(v["bid"], v["ask"]); lo, hi = v["bands"]["A"]; self.assertLess(lo, hi)
        with open(os.path.join(seen["dir"], "equity.csv")) as f: eq = list(csv.DictReader(f))
        self.assertGreater(len(eq), 70); self.assertGreater(float(eq[-1]["value"]), 25000)
        with open(os.path.join(seen["dir"], "heartbeat.json")) as f: self.assertEqual(json.load(f)["status"], "done")

    def test_only_one_copy_runs_and_a_leftover_lock_is_ignored(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "running.pid"), "w") as f: f.write(str(os.getpid()))
        cfg = dict(id="t", account=25000.0, books=[dict(name="A", symbol="QQQ", band=1.0, sides="both", every=30)]); clock = lambda: datetime.datetime(2026, 3, 2, 9, 25, tzinfo=F.ET)
        with mock.patch.object(paper, "load_config", return_value=cfg), self.assertRaises(SystemExit): paper.run_live(d, clock=clock, out=QUIET)
        self.assertTrue(paper.process_alive(os.getpid())); self.assertFalse(paper.process_alive(2 ** 22 + 12345))

    def test_a_file_briefly_in_use_does_not_stop_the_bot(self):
        p = os.path.join(tempfile.mkdtemp(), "x.json"); real, n = os.replace, []
        def busy(a, b):
            n.append(1)
            if len(n) < 3: raise PermissionError("in use")
            real(a, b)
        with mock.patch.object(paper.os, "replace", busy), mock.patch.object(paper.time, "sleep"): paper.write_json(p, {"a": 1})
        with open(p) as f: self.assertEqual(json.load(f), {"a": 1})

    def test_closed_market(self):
        said = []; paper.run_live(tempfile.mkdtemp(), clock=lambda: datetime.datetime(2026, 12, 25, 10, 0, tzinfo=F.ET), out=said.append); self.assertIn("closed", said[0])


class QuotePatch(unittest.TestCase):
    def test_gaps_are_filled_from_quotes_and_age_is_measured(self):
        A = bars({0: 100, 390: 100}); A[50:] = np.nan; mids = {}; self.assertEqual(paper.patch({"QQQ": A}, mids, {"QQQ": (100, 100.02, 2)}, 55), 0); self.assertAlmostEqual(A[54, 3], 100.01)
        A = bars({0: 100, 390: 100}); A[50:] = np.nan; self.assertEqual(paper.patch({"QQQ": A}, {}, {"QQQ": (100, 100.02, 900)}, 55), 5)


class NoRealOrders(unittest.TestCase):
    def test_the_bot_has_no_broker_code(self):
        for f in os.listdir(BOT):
            if f.endswith(".py"):
                with open(os.path.join(BOT, f), encoding="utf-8") as fh: s = fh.read()
                for bad in ("api.alpaca.markets", "/v2/orders", "/v2/account", "/v2/positions", "submit_order", "alpaca_trade_api", "TradingClient"): self.assertNotIn(bad, s, f)
        self.assertEqual(F.HOST, "https://data.alpaca.markets")

    def test_a_missing_key_or_dead_feed_is_an_error(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(F.FeedError): F.headers()
        with mock.patch.object(F, "headers", return_value={}), mock.patch.object(F.urllib.request, "urlopen", side_effect=OSError("down")), mock.patch.object(F.time, "sleep"):
            with self.assertRaises(F.FeedError): F.get("/x")


class Lab(unittest.TestCase):
    def test_metrics_on_known_trades(self):
        m = lab.metrics([dict(day="a", pnl=100.0), dict(day="b", pnl=-50.0), dict(day="b", pnl=-50.0), dict(day="c", pnl=200.0)], ["a", "b", "c", "d"], 1000.0)
        self.assertEqual((m["n"], m["net"], m["win"], m["pf"], m["avg_win"], m["avg_loss"]), (4, 200.0, 0.5, 3.0, 150.0, -50.0)); self.assertAlmostEqual(m["maxdd"], -100 / 1100)

    def test_a_trade_without_a_result_is_an_error(self):
        with self.assertRaises(ValueError): lab.metrics([dict(day="a", pnl=float("nan"))], ["a"])

    def test_holdout_is_locked(self):
        self.assertEqual(list(lab.cut(["2024-12-31", "2025-01-02"])), [True, False])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(lab, "HOLDOUT_LOG", os.path.join(d, "x", "h.jsonl")):
            lab.open_holdout("pick A"); lab.open_holdout("pick A")
            with self.assertRaises(lab.HoldoutLocked): lab.open_holdout("pick B")

    def test_walk_forward_only_uses_earlier_years(self):
        days = [d for y in range(2016, 2025) for d in cal.previous_sessions("%d-12-31" % y, 120)]; early = [d for d in days if d < "2019"]; rng = np.random.default_rng(0)
        good = [dict(day=d, r=.001 + rng.normal(0, .001)) for d in early] + [dict(day=d, r=-.001 + rng.normal(0, .001)) for d in days if d >= "2019"]
        late = [dict(day=d, r=-.001 + rng.normal(0, .001)) for d in early] + [dict(day=d, r=.001 + rng.normal(0, .001)) for d in days if d >= "2019"]
        _, picks = lab.walk_forward(dict(good=good, late=late), days); self.assertEqual(picks[2019], "good")

    def test_calendar(self):
        for d, want in (("2026-12-25", False), ("2026-12-28", True), ("2025-01-09", False), ("2024-03-29", False), ("2021-12-31", True), ("2022-06-20", False), ("2027-06-18", False), ("2026-12-27", False)): self.assertEqual(cal.is_session(d), want, d)
        self.assertEqual((cal.close_minute("2026-12-24"), cal.close_minute("2026-12-28")), (210, 390))
        with self.assertRaises(ValueError): cal.is_session("2028-01-03")


if __name__ == "__main__":
    unittest.main()
