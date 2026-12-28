"""Late off-exchange reports: nothing trades before 8:16, and a waiting bid is replayed on trades made on exchanges only."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, flush as FL, late_reports as LR, resting as RS, run_round3 as R  # noqa: E402
from test_bot_coach import market  # noqa: E402

BID = dict(e=5.0, stop=4.5, px=4.9, up=0.1, w=0.05, k=300, x=305, r=0.0, why="time")


def test_nothing_starts_before_816(monkeypatch):
    assert FL.OPEN_AT == RS.FIRST == C.HOURS["k3"][0] == 8 * 60 + 16 - 240 and C.HOURS["k4"][0] == 330; X = market()
    for x in X.values(): x["bars"][235:300, 4] = 9e4
    day = FL.Day("2020-01-02", X); L, _ = RS.orders(day, 1.5, "any"); assert np.isnan(L[:, :256]).all() and (~np.isnan(L[:, 256:])).any()
    monkeypatch.setattr(R, "W", dict(half=lambda i, t: 0.004)); assert day.q[:, 240:256].any()                         # the stocks were on the list by then, so it's the clock that keeps them out
    assert all(j >= 256 for _, j, _, _ in day.candles()) and R.times("k3", day, 715)[1].min() >= 256


def tape(*rows): return np.array([(t, p, 100, x) for t, p, x in rows], float)


def test_far_off_reports_by_hand():
    a = tape((1, 5.0, 1), (2, 5.02, 1), (3, 4.99, 1), (4, 5.01, 0), (5, 6.0, 0), (6, 4.0, 0), (65.5, 5.0, 0)); assert LR.far_off(a) == [(0, False), (0, True), (0, True)]          # the last one has too little to compare with


def test_a_late_report_doesnt_fill_the_bid():
    assert LR.replay_bid(BID, tape((5, 5.4, 1), (6, 4.6, 0), (7, 5.4, 1))) is None and LR.replay_bid(BID, tape((5, 5.0, 1), (70, 4.6, 1))) is None                                  # off-exchange; touched but not a cent under; hit only a minute later


def test_replay_by_hand():
    f = lambda *rows: LR.replay_bid(BID, tape(*rows)); hit = (5, 4.95, 1)
    t = f(hit, (5.5, 5.6, 1), (8, 5.51, 1)); assert (t["why"], t["px"]) == ("target", 5.5) and t["r"] == pytest.approx(0.05 * 0.1)
    assert f(hit, (5.5, 5.6, 1), (8, 5.50, 1), (600.2, 5.3, 1), (600.9, 5.2, 1), (603, 5.0, 1))["px"] == 5.2 and f(hit, (602, 5.3, 1), (602.5, 5.0, 1))["px"] == 5.3          # the first second is too early to sell, 5.50 only touches, so the time runs out: the lowest price in the first second after 10 minutes
    t = f(hit, (6, 4.7, 0), (9, 4.5, 1), (9.5, 4.4, 1), (12, 4.2, 1), (20, 6.0, 1)); assert (t["why"], t["px"]) == ("stop", 4.4)
    t = f(hit, (9, 5.52, 1), (9.5, 4.4, 1)); assert t["why"] == "target"                                          # real order of trades: the target came first
    t = f((5, 4.4, 1), (5.3, 4.3, 1), (9, 5.6, 1)); assert (t["why"], t["px"]) == ("stop", 4.3)                   # one trade that falls through the bid and the stop
    assert f(hit, (6, 5.0, 1))["px"] == 4.9 and f(hit, (6, 4.8, 1))["px"] == 4.8                                   # nothing trades after 10 minutes: the lower of the test's price and the last trade
