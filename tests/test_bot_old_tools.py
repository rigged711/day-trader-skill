"""The two older live tools: the fixes from the December 2026 audit."""
import datetime
import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

from _load import ROOT


def load(name):
    p = os.path.join(ROOT, "research", "momentum", name + ".py"); spec = importlib.util.spec_from_file_location("old_" + name, p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


class APlus(unittest.TestCase):
    def setUp(self):
        self.m = load("aplus_live"); d = tempfile.mkdtemp(); self.m.STATE, self.m.LOG = d, os.path.join(d, "log.jsonl")

    def armed(self, bar):
        w = self.m.Watch(10000, 0.01, out=lambda *a: None); w.armed["X"] = dict(buy=10.2, stop=9.5, target=11.25, until=403, shares=71)
        B = [[10, 10, 10, 10, 1000]] * 720; B[401] = bar; w.step("2026-12-16", 401, {"X": B}, {"X": 5.0}); return w

    def test_entry_and_stop_in_one_candle_is_a_loss(self):
        w = self.armed([10, 10.5, 9.0, 9.2, 1000]); self.assertAlmostEqual(w.day_r, -71 * 0.7 / 10000); self.assertNotIn("X", w.armed)

    def test_breakdown_first_is_a_cancel(self):
        w = self.armed([10, 10.1, 9.0, 9.2, 1000]); self.assertEqual((w.day_r, w.armed), (0.0, {}))

    def test_risk_is_capped_at_half_a_percent(self):
        self.assertEqual(self.m.Watch(10000, 0.02).risk, 0.005)

    def test_two_percent_day_loss_halts(self):
        w = self.m.Watch(10000, 0.005, out=lambda *a: None); w.day_r = -0.02; self.assertIn("daily loss", w.halted())

    def test_kill_switch(self):
        open(os.path.join(self.m.STATE, "KILL"), "w").close(); self.assertIn("kill", self.m.Watch(1, 1).halted())

    def test_yesterdays_movers_are_ignored(self):
        g = [dict(symbol="OLD", price=10, change=6, percent_change=150)]
        for stamp, want in (("2026-12-24T21:59:00Z", {}), ("2026-12-28T14:29:00Z", {}), ("2026-12-28T14:31:00.5Z", {"OLD": 4})):
            with mock.patch.object(self.m, "get", return_value=dict(last_updated=stamp, gainers=g)): self.assertEqual(self.m.gainers("2026-12-28"), want, stamp)

    def test_a_failed_request_raises(self):
        with mock.patch.object(self.m.urllib.request, "urlopen", side_effect=OSError("down")), mock.patch.object(self.m.time, "sleep"):
            with self.assertRaises(self.m.FeedError): self.m.get("/x", {})


class OldBot(unittest.TestCase):
    def setUp(self): self.m = load("bot")

    def test_size_is_half_a_percent_at_risk(self):
        self.assertAlmostEqual(self.m.position(10, 12.5, 0.2), 0.02); self.assertAlmostEqual(self.m.position(10, 9.99, 0.4), 0.4)

    def test_it_refuses_to_trade_today(self):
        now = datetime.datetime(2026, 12, 28, 10, 1)
        with mock.patch.object(self.m.scan, "to_eastern", return_value=now), mock.patch.object(self.m, "load_state", return_value={}):
            with self.assertRaises(SystemExit) as e: self.m.main(["short"])
        self.assertIn("retired", str(e.exception))

    def test_missing_prices_stop_the_bot(self):
        with mock.patch.object(self.m.urllib.request, "urlopen", side_effect=OSError("down")), mock.patch.object(self.m.time, "sleep"):
            with self.assertRaises(SystemExit): self.m.alpaca({})

    def test_short_stopped_inside_the_entry_candle(self):
        day = datetime.date(2026, 12, 4); bar = lambda t, o, h, l, c: dict(t="2026-12-04T%s:00Z" % t, o=o, h=h, l=l, c=c, v=1)
        B = {"X": [bar("15:00", 5, 6.3, 4.9, 5)]}                              # 10:00 ET in winter
        with mock.patch.object(self.m, "bars", return_value=B):
            r = self.m.score_short(dict(sym="X", entry=5.0, stop=6.25, cover_2R=2.5, trigger_below=5.0), day)
        self.assertAlmostEqual(r, -0.25 - 0.006 - 0.01)


if __name__ == "__main__":
    unittest.main()
