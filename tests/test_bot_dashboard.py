"""The dashboard's server: right numbers, honest labels, read-only API, and controls only this computer's own page can press."""
import datetime
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

import numpy as np

from _load import ROOT

BOT = os.path.join(ROOT, "research", "bot")
sys.path[:0] = [BOT, os.path.join(BOT, "dashboard")]
import data as D                     # noqa: E402
import demo                          # noqa: E402
import feed as F                     # noqa: E402
import paper                         # noqa: E402
import serve                         # noqa: E402

CFG = dict(id="t", account=25000.0, books=[dict(name="main", symbol="QQQ", band=1.0, sides="long", every=60)])


def at(day, hhmm): return datetime.datetime.fromisoformat("%sT%s:00" % (day, hhmm)).replace(tzinfo=F.ET).timestamp()


class Log(unittest.TestCase):
    def test_errors_are_in_plain_words_and_repeats_are_one_line(self):
        """The first paper run was refused three times, and the app showed three lines of raw server text."""
        e = lambda m, d="2026-12-28": dict(day=d, time="", book="", what="error", msg=m, mode="live"); raw = "RuntimeError: 403 b'{\"message\":\"subscription does not permit querying recent SIP data\"}\\n'"; done = dict(day="2026-12-28", time="", book="small", what="day done", msg="0 trades", mode="live")
        got = D.said([e(raw, "2026-12-24"), e(raw), e(raw), e(raw), done, dict(done), e("KeyError: 'x'")]); self.assertEqual([x["what"] for x in got], ["error", "day done", "day done", "error", "error"])
        self.assertEqual(got[0]["msg"], "KeyError: 'x'"); self.assertTrue(got[3]["msg"].endswith("(3 times)") and "15 minutes" in got[3]["msg"] and "403" not in got[3]["msg"]); self.assertEqual((got[4]["day"], got[4]["msg"][-1]), ("2026-12-24", "."))
        self.assertEqual(set(got[0]), {"day", "time", "what", "msg", "mode"})


class WithDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.d = demo.Demo(CFG); cls.s = D.state(cls.d.dir, cls.d.cfg, source="demo")

    @classmethod
    def tearDownClass(cls): cls.d.close()


class Numbers(WithDemo):
    def test_the_account_adds_up(self):
        s = self.s; a, p = s["account"], s["pnl"]
        self.assertAlmostEqual(a["start"] + p["realized_all"] + p["open"], a["value"], delta=.02 * max(1, s["stats"]["trades"]))
        self.assertAlmostEqual(a["change"], p["realized_today"] + p["open"], delta=.03); self.assertAlmostEqual(a["cash"] + a["exposure"], a["value"], delta=.02)
        self.assertEqual(s["stats"]["trades"], len(s["closed"])); self.assertAlmostEqual(sum(t["pnl"] for t in s["closed"]), p["realized_all"], 2); self.assertAlmostEqual(sum(t["costs"] for t in s["closed"]), p["fees_all"], 2)

    def test_win_rate_and_profit_factor(self):
        w = [t["pnl"] for t in self.s["closed"] if t["pnl"] > 0]; l = [t["pnl"] for t in self.s["closed"] if t["pnl"] < 0]
        self.assertAlmostEqual(self.s["stats"]["win"], 100 * len(w) / len(self.s["closed"])); self.assertAlmostEqual(self.s["stats"]["pf"], sum(w) / -sum(l))

    def test_demo_is_labeled_and_shows_a_trade(self): self.assertEqual(self.s["source"], "demo"); self.assertEqual(len(self.s["positions"]), 1); self.assertEqual([o["state"] for o in self.s["orders"]][0], "working")

    def test_curve_ends_near_the_account_value_and_ranges_grow(self):
        n = [len(D.equity(self.d.dir, self.d.cfg, "main", r)["points"]) for r in ("1D", "1W", "1M")]; self.assertEqual(n, sorted(n)); e = D.equity(self.d.dir, self.d.cfg, "main", "All")
        self.assertEqual(e["base"], 25000.0); self.assertEqual(e["points"][0]["value"], 25000.0); self.assertAlmostEqual(e["points"][-1]["value"], self.s["account"]["value"], delta=60)
        t = [p["time"] for p in e["points"]]; self.assertEqual(t, sorted(set(t)))

    def test_every_fill_is_on_the_chart_with_its_reason(self):
        c = D.chart(self.d.dir, self.d.cfg, self.d, "QQQ", "1D", "main"); self.assertEqual(len(c["marks"]), 2 * len(self.s["closed"]) + 1); self.assertTrue(all(m["why"] for m in c["marks"]))
        for tf in ("1m", "5m", "15m"):
            c = D.chart(self.d.dir, self.d.cfg, self.d, "QQQ", tf, "main"); t = [b["time"] for b in c["bars"]]; self.assertEqual(t, sorted(set(t))); self.assertTrue({m["time"] for m in c["marks"]} <= set(t))
            for b in c["bars"]: self.assertLessEqual(b["low"], min(b["open"], b["close"])); self.assertGreaterEqual(b["high"], max(b["open"], b["close"]))

    def test_no_price_is_said_not_guessed(self):
        with tempfile.TemporaryDirectory() as t:
            for f in os.listdir(self.d.dir):
                if f != "heartbeat.json":
                    with open(os.path.join(self.d.dir, f)) as a, open(os.path.join(t, f), "w") as b: b.write(a.read())
            s = D.state(t, self.d.cfg); self.assertIsNone(s["positions"][0]["price"]); self.assertIsNone(s["pnl"]["open"]); self.assertIsNone(s["waiting"])


class Status(unittest.TestCase):
    def setUp(self): self.dir = tempfile.mkdtemp()

    def ask(self, when, up=True, **hb):
        h = dict(dict(beat=when - 20, status="running", feed="ok", day="2026-03-02", halts={}), **hb)
        with mock.patch.object(D, "alive", return_value=up): return D.bot_status(self.dir, "main", h, when)

    def flag(self, n): open(os.path.join(self.dir, n), "w").close()

    def test_each_status(self):
        t = at("2026-03-02", "11:00"); self.assertEqual(self.ask(t)[0], "running"); self.assertIsNone(self.ask(t)[3]); self.assertEqual(self.ask(at("2026-03-02", "09:00"), status="waiting")[0], "waiting")
        code, _, why, _ = self.ask(t, halts={"main": "daily loss limit: down 2.01% on the day"}); self.assertEqual(code, "halted"); self.assertIn("Daily loss limit", why)
        self.assertEqual(self.ask(at("2026-03-02", "17:00"), up=False, status="done")[0], "done"); self.assertEqual(self.ask(at("2026-03-03", "08:00"), up=False, status="done")[0], "off")
        self.flag("PAUSE"); self.assertEqual(self.ask(t)[0], "paused"); self.flag("KILL"); self.assertEqual(self.ask(t)[0], "halted")

    def test_old_or_late_data_is_called_out(self):
        t = at("2026-03-02", "11:00"); self.assertIn("hasn't reported for 10 minutes", self.ask(t, beat=t - 600)[3]); self.assertIn("price request failed", self.ask(t, feed="error")[3]); self.assertIn("won't open trades", self.ask(t, feed="block")[3])
        code, _, why, stale = self.ask(t, up=False); self.assertEqual(code, "off"); self.assertIn("market is open", why); self.assertTrue(stale)
        self.assertIsNone(self.ask(at("2026-03-02", "20:00"), up=False)[3])


class Servers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(); cls.src = serve.Source(cls.dir, CFG); cls.r, cls.c = serve.servers(cls.src, 0, 0); cls.port = cls.r.server_port
        for s in (cls.r, cls.c): threading.Thread(target=s.serve_forever, daemon=True).start()
        cls.origin = "http://127.0.0.1:%d" % cls.port; cls.r.source.now()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.r, cls.c): s.shutdown(); s.server_close()
        cls.src._demo.close()

    def call(self, server, method, path, body=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10); c.request(method, path, body, h); r = c.getresponse(); out = r.read(); c.close(); return r.status, out, dict(r.getheaders())

    def press(self, act, source="demo", **over):
        h = {"Origin": self.origin, "X-Breakwater": "1", "Content-Type": "application/json"}; h.update({k.replace("_", "-"): v for k, v in over.items()}); h = {k: v for k, v in h.items() if v is not None}
        return self.call(self.c, "POST", "/" + act, json.dumps(dict(source=source)), **h)[0]

    def flags(self): d = self.src.now()[1]; return {f for f in ("PAUSE", "KILL") if os.path.exists(os.path.join(d, f))}

    def test_reading_works_and_nothing_can_be_written_through_it(self):
        for p in ("/api/state", "/api/equity?range=1W", "/api/stock/QQQ", "/api/chart/QQQ?tf=5m"): self.assertEqual(self.call(self.r, "GET", p)[0], 200, p)
        for m in ("POST", "PUT", "DELETE", "PATCH"): self.assertEqual(self.call(self.r, m, "/api/state")[0], 501)
        for p in ("/api/chart/TSLA", "/api/chart/QQQ?tf=9m", "/api/equity?range=9Y", "/api/state/x", "/api/orders"): self.assertEqual(self.call(self.r, "GET", p)[0], 404, p)

    def test_files_outside_the_page_are_never_served(self):
        for p in ("/../serve.py", "/..%2f..%2fserve.py", "/../../../paper.py", "//etc/passwd", "/assets/../../../serve.py"): st, out, _ = self.call(self.r, "GET", p); self.assertNotIn(b"import ", out, p); self.assertNotIn(b"root:", out, p)

    def test_a_borrowed_domain_name_is_refused(self): self.assertEqual(self.call(self.r, "GET", "/api/state", Host="evil.example")[0], 403); self.assertEqual(self.call(self.r, "GET", "/api/state", Host="192.168.1.20:8750")[0], 200)

    def test_buttons_work_from_our_page(self):
        for a, want in (("pause", {"PAUSE"}), ("kill", {"PAUSE", "KILL"}), ("resume", {"KILL"}), ("unkill", set())): self.assertEqual(self.press(a), 200); self.assertEqual(self.flags(), want)

    def test_nobody_else_can_press_them(self):
        for bad in (dict(Origin="https://evil.example"), dict(Origin=None), dict(Origin="null"), dict(X_Breakwater=None), dict(Host="evil.example")): self.assertEqual(self.press("kill", **bad), 403, bad)
        self.assertEqual(self.call(self.c, "OPTIONS", "/kill", Origin="https://evil.example")[0], 403); self.assertEqual(self.press("buy"), 404); self.assertEqual(self.call(self.c, "GET", "/kill", Origin=self.origin)[0], 501); self.assertEqual(self.flags(), set())
        with mock.patch.object(serve, "loopback", return_value=False): self.assertEqual(self.press("kill"), 403)

    def test_controls_listen_on_this_computer_only_even_with_lan(self):
        r, c = serve.servers(self.src, 0, 0, lan=True)
        try: self.assertEqual((r.server_address[0], c.server_address[0]), ("0.0.0.0", "127.0.0.1"))
        finally: r.server_close(); c.server_close()

    def test_a_demo_button_never_reaches_the_real_bot(self):
        with tempfile.TemporaryDirectory() as real:
            paper.Trader(real, CFG, out=lambda *a: None).save(); old = self.src.dir; self.src.dir = real
            try:
                self.assertEqual(self.src.now()[0], "bot"); self.assertEqual(self.press("kill", source="demo"), 409); self.assertFalse(os.path.exists(os.path.join(real, "KILL"))); self.assertEqual(self.press("pause", source="bot"), 200); self.assertTrue(os.path.exists(os.path.join(real, "PAUSE")))
                s = json.loads(self.call(self.r, "GET", "/api/state")[1]); self.assertEqual((s["source"], s["account"]["value"], s["closed"]), ("bot", 25000.0, [])); self.assertIsNone(s["stats"]["win"])
            finally: self.src.dir = old

    def test_keys_never_reach_the_browser(self):
        with mock.patch.dict(os.environ, APCA_API_KEY_ID="PKSECRETID", APCA_API_SECRET_KEY="SECRETVALUE"):
            for p in ("/", "/api/state", "/api/chart/QQQ?tf=5m", "/api/stock/QQQ"): st, out, h = self.call(self.r, "GET", p); self.assertNotIn(b"SECRET", out + json.dumps(h).encode())
        for root, _, fs in os.walk(os.path.join(BOT, "dashboard", "web", "src")):
            for f in fs:
                with open(os.path.join(root, f), encoding="utf-8") as h: s = h.read()
                for bad in ("APCA", "alpaca", "secret"): self.assertNotIn(bad, s, f)

    def test_a_half_day_ends_at_one_oclock(self):
        A = np.full((390, 6), 100.0); A[210:] = 150.0; m = D.Market(clock=lambda: at("2026-12-27", "12:00"))
        with mock.patch.object(F, "day_bars", lambda s, days, feed: {d: A.copy() for d in days}), mock.patch.object(F, "quote", return_value=(99.9, 100.1, 9e4)):
            q = D.stock(m, "QQQ"); self.assertEqual((q["day"], q["time"], q["price"], q["high"], q["live"]), ("2026-12-24", "13:00", 100.0, 100.0, False))

    def test_a_dead_price_feed_is_an_error_not_a_blank(self):
        with tempfile.TemporaryDirectory() as real, mock.patch.object(F, "day_bars", side_effect=F.FeedError("Alpaca did not answer")):
            paper.Trader(real, CFG, out=lambda *a: None).save(); old = self.src.dir; self.src.dir = real
            try: st, out, _ = self.call(self.r, "GET", "/api/stock/QQQ"); self.assertEqual(st, 502); self.assertIn("did not answer", json.loads(out)["error"])
            finally: self.src.dir = old


if __name__ == "__main__":
    unittest.main()
