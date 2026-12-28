"""Round 3's waiting bid: orders use only what was known, fills need a trade through the price, and stops come first."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import flush as FL, resting as RS, run_round3 as R  # noqa: E402
from test_bot_coach import market  # noqa: E402

H = lambda i, t: 0.004


def calm(n=720, p=4.0, rng=0.04, pc=2.0):
    """One stock that sits at $4 with 4-cent candles, so the average range is known."""
    A = np.repeat([[p, p + rng / 2, p - rng / 2, p, 50000.0]], n, 0); return {"A": dict(row=dict(pc=pc, rawpc=pc, etf=False, av14=1e6), bars=A)}


def day_with(changes, **k):
    X = calm(**k)
    for t, bar in changes.items(): X["A"]["bars"][t, :4] = bar
    return FL.Day("2020-01-02", X)


def test_the_order_is_known_before_the_minute():
    X = market(); full = FL.Day("2020-01-02", X); r = np.random.default_rng(4); L, C = RS.orders(full, 1.5, "any"); assert (~np.isnan(L)).sum() > 500
    for t in (250, 331, 400, 600):
        Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
        for y in Y.values(): y["bars"][t:, :4] *= np.float32(r.uniform(0.3, 3))
        np.testing.assert_allclose(RS.orders(FL.Day("2020-01-02", Y), 1.5, "any")[0][:, :t + 1], L[:, :t + 1], rtol=1e-5)


def test_order_price_and_fill_by_hand():
    day = day_with({}); L, C = RS.orders(day, 1.5, "any"); assert L[0, 300] == pytest.approx(3.94) and C[0, 300] == 4.0 and np.isnan(L[0, 239]) and np.isnan(L[0, 660])          # 4.00 less 1.5 x 0.04
    assert np.isnan(RS.orders(day_with({}, rng=0.02), 1.5, "any")[0]).all()                                 # 3 cents is under 1%: no order
    v = (1.5, "any", 1.0); assert RS.trades(day_with({300: (4.0, 4.0, 3.94, 3.99)}), v, 715, H) == []        # touching the price isn't a fill
    T = RS.trades(day_with({300: (4.0, 4.0, 3.93, 3.99), 302: (3.99, 4.02, 3.98, 4.0)}), v, 715, H); assert len(T) == 1 and T[0]["e"] == pytest.approx(3.94) and T[0]["stop"] == pytest.approx(3.88) and T[0]["k"] == 300
    assert T[0]["why"] == "target" and T[0]["px"] == pytest.approx(4.0) and T[0]["x"] in (301, 302) and T[0]["r"] == pytest.approx(T[0]["w"] * (4.0 / 3.94 - 1)) and T[0]["w"] == pytest.approx(0.005 / (0.06 / 3.94))
    half = RS.trades(day_with({300: (4.0, 4.0, 3.93, 3.94), 301: (3.94, 3.975, 3.93, 3.95), 302: (3.95, 3.98, 3.94, 3.95)}), (1.5, "any", 0.5), 715, H)[0]; assert half["px"] == pytest.approx(3.97) and half["x"] == 302       # a 3.975 high isn't a cent past 3.97


def test_the_minute_of_the_buy_can_stop_it_but_not_pay_it():
    v = (1.5, "any", 1.0); A = {300: (4.0, 4.3, 3.80, 4.2)}; t = RS.trades(day_with(A), v, 715, H)[0]; assert t["why"] == "stop" and t["x"] == 300 and t["px"] == pytest.approx(3.88 * (1 - 0.01 - 0.004)) and t["r2"] == pytest.approx(t["w"] * (3.88 * (1 - 0.02 - 0.008) / 3.94 - 1))
    flat = {m: (3.95, 3.96, 3.94, 3.95) for m in range(301, 320)}; t = RS.trades(day_with({300: (4.0, 4.3, 3.92, 3.95), **flat}), v, 715, H)[0]; assert t["why"] == "time" and t["x"] == 310 and t["px"] == pytest.approx(3.95 * 0.996)
    t = RS.trades(day_with({300: (4.0, 4.0, 3.92, 3.95), 301: (3.60, 3.7, 3.5, 3.6)}), v, 715, H)[0]; assert t["px"] == pytest.approx(3.60 * 0.986)                                   # opens under the stop: sold there


def test_two_stop_outs_and_the_stock_is_dropped():
    C = {}
    for k in range(5): C[300 + 40 * k] = (4.0, 4.0, 3.5, 4.0)
    T = RS.trades(day_with(C), (1.5, "any", 1.0), 715, H); assert len(T) == 2 and all(t["why"] == "stop" for t in T)


def test_random_bids_copy_the_trade(monkeypatch):
    day = day_with({}); monkeypatch.setattr(R, "load", lambda d: day); r = R.random_bids(("2020-01-02", [(3, 0, 300, 0.01, 0.02, 0.05, 0.2)])); e = 4.0 * 1.01; assert r[3] == pytest.approx(0.2 * (4.0 * 0.99 / e - 1)) and (np.delete(r, 3) == 0).all()
