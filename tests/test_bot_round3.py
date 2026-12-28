"""Round 3's runner: the locked years stay locked, the model never trains on the year it scores, and trades and random entries follow the rules."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, flush as FL, lab, run_round3 as R  # noqa: E402
from test_bot_coach import market  # noqa: E402


@pytest.fixture
def world(monkeypatch):
    X = market(); monkeypatch.setattr(R.F, "movers", lambda d: X); monkeypatch.setattr(R, "W", dict(b=[np.log(0.01), 0, 0, 0], daily={}, heat={"2020-01-02": (5, 0.7, 0.7)})); return FL.Day("2020-01-02", X)


def test_the_last_two_years_stay_locked(world):
    for f in (R.load, R.watched, lambda d: R.moments(("k3", d)), lambda d: R.candles((d, 0.01))):
        with pytest.raises(lab.HoldoutLocked): f("2025-01-02")


def test_each_year_is_scored_by_models_that_never_saw_it(monkeypatch):
    seen = []; monkeypatch.setattr(C, "learn", lambda X, y, leaf: seen.append(set(X[:, 0].astype(int))) or None); monkeypatch.setattr(C, "expect", lambda m, X: X[:, 0])
    year = np.repeat(np.arange(2016, 2025), 5); s = R.score_by_year(np.stack([year, year], 1).astype(float), np.zeros(45), year, np.ones(45, bool), 5)
    assert [max(x) for x in seen] == list(range(2016, 2024)) and np.isnan(s[year == 2016]).all() and (s[year > 2016] == year[year > 2016]).all()


@pytest.mark.parametrize("kind,side", [("k3", 1), ("k4", -1)])
def test_a_moments_result_is_the_trade_from_its_open_minus_costs(world, kind, side):
    m = R.moments((kind, "2020-01-02")); lo, hi, step = C.HOURS[kind]; assert len(m["t"]) > 100 and m["t"].min() >= lo and m["t"].max() < hi and set((m["t"] - lo) % step) == {0}
    for n in range(0, len(m["t"]), len(m["t"]) // 40):
        i, t = m["i"][n], m["t"][n]; assert world.q[i, t] and world.v[i, t] > 0 and m["e"][n] == world.o[i, t]; flat = {"2R": 450 if side > 0 else 715, "none": 715}
        for x in C.EXITS:
            r, xm, px, st = C.outcome(world.A[i], t, side, m["dist"][n], x, flat[x]); hf = max(0.01, 0.005 / world.c[i, t - 1]); assert m["r " + x][n] == pytest.approx(r - 2 * hf - (0.03 if side < 0 else 0))
            assert m["r2 " + x][n] == pytest.approx(C.outcome(world.A[i], t, side, m["dist"][n], x, flat[x], 2.0)[0] - 4 * hf - (0.03 if side < 0 else 0))


@pytest.mark.parametrize("kind", ["k3", "k4"])
def test_a_stock_that_only_just_started_trading_still_gets_a_stop_and_a_cost(monkeypatch, kind):
    X = market(); X["S3"]["bars"][:333] = np.nan; X["S3"]["bars"][333:, 4] = 6e5; monkeypatch.setattr(R.F, "movers", lambda d: X); monkeypatch.setattr(R, "W", dict(b=[np.log(0.01), 0, 0, 0], daily={}, heat={"2020-01-02": (5, 0.7, 0.7)}))
    m = R.moments((kind, "2020-01-02")); late = (m["s"] == "S3") & (m["t"] < 340); assert late.any()
    for k in ("dist", "hf", "e", "r 2R", "r none", "r2 2R", "r2 none"): assert np.isfinite(m[k]).all(), k


def test_flush_trades_keep_to_three_tries_and_half_a_percent_risk():
    G = [dict(day="2020-01-02", s="A", i=0, t=250.0 + n, e=4.0, stop=3.9, dist=0.025, support=n % 2 == 0, out={"2R": dict(r=-0.03, r2=-0.05, x=250.5 + n, sold=[(1.0, 3.88, "stop", 3.9)])}) for n in range(9)]
    T = R.flush_trades(G, "2R", lambda g: True); assert [t["k"] for t in T] == [250, 251, 252] and T[0]["w"] == pytest.approx(0.2) and T[0]["r"] == pytest.approx(-0.006)
    assert [t["k"] for t in R.flush_trades(G, "2R", lambda g: g["support"])] == [250, 252, 254] and R.flush_trades(G, "2R", lambda g: True, "2")[0]["r"] == pytest.approx(-0.01)


def test_random_entries_come_from_the_same_year_and_copy_the_trade():
    wf = [dict(day="2020-01-02", dist=0.03, w=0.2, tg="2R"), dict(day="2021-01-04", dist=0.05, w=0.1, tg="pieces")]; U = {"2020": [("2020-05-05", 1, 300, 0.01)], "2021": [("2021-06-06", 2, 310, 0.02), ("2021-06-07", 3, 320, 0.03)]}
    by = R.draws(wf, U.get, lambda t: t["tg"]); assert set(by) == {"2020-05-05", "2021-06-06", "2021-06-07"} and len(by["2020-05-05"]) == R.RUNS and by["2020-05-05"][0][1:] == (1, 300, 0.01, 0.03, "2R", 0.2)
    assert len(by["2021-06-06"]) + len(by["2021-06-07"]) == R.RUNS and all(r[5] == "pieces" for r in by["2021-06-07"])


def test_watched_minutes_are_in_his_hours_and_in_an_uptrend(world):
    W = R.watched("2020-01-02"); assert W and all(FL.OPEN_AT <= t < FL.NO_NEW and world.trend[i, t] for _, i, t, _ in W)


def test_two_week_stretches():
    days = ["2020-01-%02d" % d for d in range(1, 13)]; T = [dict(day=days[0], r=-0.01), dict(day=days[5], r=0.02), dict(day=days[5], r=0.01), dict(day=days[11], r=-0.05)]
    good, mid, worst, n = lab.stretches(T, days); assert n == 3 and good == pytest.approx(2 / 3) and mid == pytest.approx(0.02) and worst == pytest.approx(-0.02)      # days 1-10: +2%, 2-11: +3%, 3-12: -2%
    assert lab.stretches([], days)[3] == 0


def test_score_groups_show_whether_the_model_knows_anything():
    r = np.random.default_rng(0); year = np.repeat([2017, 2018, 2019], 4000); s = r.normal(0, 0.01, 12000); good = R.groups("x", s, s + r.normal(0, 0.05, 12000), year); noise = R.groups("x", s, r.normal(0, 0.05, 12000), year)
    corr = lambda t: float(t.split("correlation ")[1].split()[0]); top = lambda t: float(t.splitlines()[-1].split("got")[1].strip(" %")); assert corr(good) > 0.15 and top(good) > 1 and abs(corr(noise)) < 0.03 and "n=   4000" in good
