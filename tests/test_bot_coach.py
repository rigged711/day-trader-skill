"""Round 3's coach: the facts it sees never include the future, its trades follow the rules, and it learns only from earlier years."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, flush as FL  # noqa: E402
from test_bot_flush import stock  # noqa: E402

DAILY = {"S%d" % k: (3 + k, 4 + k, 5 + k, np.nan, 2 + k, 0.1, 0.2, 200.0, 5e6 * (k + 1), 1.0 * (k == 2)) for k in range(6)}
B = [np.log(0.02), -0.4, -0.1, 0.3]


def market(n=720):
    X = {"S%d" % k: stock(1.0 + k, k, n) for k in range(6)}
    for x in X.values(): x["row"].update(dv14=1e6, atr=0.2)
    X["S1"]["bars"][200:215] = np.nan; X["S2"]["bars"][:30] = np.nan                                   # a halt, and a stock that starts trading late
    return X


def test_facts_at_a_minute_never_depend_on_that_minute_or_later():
    X = market(); full = C.facts(FL.Day("2020-01-02", X), DAILY, (12, 0.7, 0.72)); r = np.random.default_rng(3)
    for t in (45, 200, 210, 329, 330, 331, 400, 600):
        Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
        for y in Y.values(): y["bars"][t:, :4] *= np.float32(r.uniform(0.2, 4)); y["bars"][t:, 4] *= 9
        np.testing.assert_allclose(C.facts(FL.Day("2020-01-02", Y), DAILY, (12, 0.7, 0.72))[:, :t + 1], full[:, :t + 1], rtol=1e-5, err_msg="minute %d" % t)


def test_a_few_facts_by_hand():
    X = market(); day = FL.Day("2020-01-02", X); F = C.facts(day, DAILY, (12, 0.7, 0.72)); at = lambda n, i, t: float(F[i, t, C.NAMES.index(n)]); t = 300; c = day.c[0, t - 1]
    assert at("minute", 0, t) == t and at("price", 0, t) == pytest.approx(np.log(c), abs=1e-5) and at("up", 0, t) == pytest.approx(np.log(c / 1.0), abs=1e-5)
    H = day.h[0, :t]; assert at("from_high", 0, t) == pytest.approx(c / H.max() - 1, abs=1e-5) and at("since_high", 0, t) == t - 1 - np.nonzero(H == H.max())[0][-1]
    assert at("r5", 0, t) == pytest.approx(c / day.c[0, t - 6] - 1, abs=1e-5) and at("rotation", 0, t) == pytest.approx(np.log((day.cv[0, t - 1] + 1) / 5e6), abs=1e-4)
    a = day.v[0, :t]; assert at("vol5", 0, t) == pytest.approx(a[-5:].mean() / a[-30:].mean(), rel=1e-4) and at("yesterday_movers", 0, t) == 12
    over = [x / c - 1 for x in (H.max(), 2, 3, 4, 5) if x > c]; assert at("room", 0, t) == pytest.approx(min(over) if over else 9.0, abs=1e-4)
    assert at("range15", 0, t) == pytest.approx((day.h[0, t - 15:t].max() - day.l[0, t - 15:t].min()) / c, abs=1e-5)


def flat(n=720, p=4.0): return np.repeat([[p, p, p, p, 1000.0]], n, 0)


def test_outcomes_by_hand():
    A = flat(); A[401, :4] = 4.0, 4.5, 3.75, 4.2
    assert C.outcome(A, 400, 1, 0.05, "2R", 450)[:3] == (pytest.approx(0.95 * 0.99 - 1), 401, pytest.approx(3.8 * 0.99))      # stop 3.80 and target 4.40 in one candle: stopped, 1% worse
    A = flat(); A[401, :4] = 4.0, 4.40, 3.9, 4.2; assert C.outcome(A, 400, 1, 0.05, "2R", 450)[1] == 450                       # touching the target isn't enough
    A[402, :4] = 4.2, 4.41, 4.1, 4.3; assert C.outcome(A, 400, 1, 0.05, "2R", 450)[:3] == (pytest.approx(0.10), 402, pytest.approx(4.40))
    assert C.outcome(A, 400, 1, 0.05, "none", 450)[:3] == (0.0, 450, 4.0)
    A = flat(); A[401, :4] = 4.6, 4.7, 4.5, 4.6; assert C.outcome(A, 400, -1, 0.10, "2R", 450)[2] == pytest.approx(4.6 * 1.01)  # a short that opens past its stop is bought back at the open, 1% worse
    A = flat(); A[400, :4] = 4.0, 4.5, 3.9, 4.0; assert C.outcome(A, 400, -1, 0.10, "none", 450)[3] is True                    # the entry candle can stop it out
    assert C.costs(1, 0.004) == pytest.approx(0.008) and C.costs(-1, 0.004) == pytest.approx(0.038) and C.costs(1, 0.004, 2) == pytest.approx(0.016)


def test_stop_distance_limits():
    day = FL.Day("2020-01-02", market()); d = [C.risk(day, i, t, s) for i in (0, 3, 4) for t in (300, 400) for s in (1, -1)]
    assert all(0.02 <= x <= 0.10 for x in d[::2]) and all(0.05 <= x <= 0.25 for x in d[1::2])


def test_one_position_at_a_time_and_three_tries_a_stock():
    play = lambda i, t: dict(s=i, k=t, x=t + 10); rows = [(t, i, 1.0) for t in range(300, 400) for i in (0, 1)] + [(305, 2, -1.0)]
    out = C.choose(rows, 0.0, play); assert [(g["s"], g["k"]) for g in out] == [(0, 300), (1, 300), (0, 311), (1, 311), (0, 322), (1, 322)]
    assert C.choose(rows, 2.0, play) == []
    assert [g["s"] for g in C.choose([(300, 0, 0.1), (300, 1, 0.3), (300, 2, 0.2)], 0.0, play)] == [1, 2, 0]                   # same minute: best score first


def test_the_bar_for_a_trade():
    assert C.bars_for("profit", [5, 6]) == 0.0 and C.bars_for("top 2%", np.arange(101)) == 98


def test_yesterdays_heat_is_yesterdays():
    H = {"a": (3, 0.5, 0), "b": (7, 0.9, 0), "d": (1, 0.1, 0)}; h = C.heat_before(H, ["a", "b", "c", "d", "e"])
    assert np.isnan(h["a"]).all() and h["b"] == (3, 0.5, 0.5) and h["c"][:2] == (7, 0.9) and h["c"][2] == pytest.approx(0.7) and h["d"][0] == 0 and h["e"][2] == pytest.approx((0.5 + 0.9 + 0.1) / 3)


def test_spread_fit_gets_the_average_cost_right():
    r = np.random.default_rng(1); R = []
    for _ in range(3000):
        px, usd, j = r.uniform(1, 20), 10 ** r.uniform(4, 7), int(r.integers(240, 660)); s = float(np.exp(B[0] + B[1] * np.log(px) + B[2] * np.log(usd) + B[3] * (j < 330) + r.normal(0, 0.5))); R.append(dict(px=px, usd5=usd, j=j, bid=px * (1 - s), ask=px * (1 + s)))
    b, y, fit = C.fit_spread(R); assert fit.mean() == pytest.approx(y.mean()) and b[1] == pytest.approx(B[1], abs=0.05) and b[2] == pytest.approx(B[2], abs=0.02)
    assert C.half(2.0, 1e6, 400, [-20, 0, 0, 0]) == pytest.approx(0.0025)                                 # never under half a cent


def test_it_learns_a_real_pattern_and_ignores_noise():
    r = np.random.default_rng(0); X = r.normal(size=(6000, 5)).astype(np.float32); y = 0.02 * X[:, 0] + r.normal(0, 0.05, 6000); m = C.learn(X[:4000], y[:4000]); p = C.expect(m, X[4000:])
    assert np.corrcoef(p, X[4000:, 0])[0, 1] > 0.8
    assert (C.years_before(2019, ["2018-12-31", "2019-01-02"]) == [True, False]).all()


def test_a_saved_coach_gives_the_same_answers(tmp_path):
    r = np.random.default_rng(2); X = r.normal(size=(5000, 8)).astype(np.float32); X[r.random(X.shape) < 0.15] = np.nan; y = np.nan_to_num(0.03 * X[:, 0] - 0.02 * X[:, 3] * X[:, 1]) + r.normal(0, 0.05, 5000)
    m = C.learn(X[:4000], y[:4000]); np.savez(tmp_path / "coach.npz", **C.pack(m)); P = dict(np.load(tmp_path / "coach.npz")); np.testing.assert_allclose(C.unpacked(P, X[4000:]), C.expect(m, X[4000:]), rtol=1e-9)
