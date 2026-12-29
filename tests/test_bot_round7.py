"""Round 7's signs for the model, worked out by hand on made-up candles, proof that no sign can see the future, and the parts of M4 and M5 that aren't F1's or K6's."""
import datetime, os, sys
import numpy as np
import pytest

BOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "bot")
sys.path.insert(0, BOT)
import coach as C, flush as FL, lab, run_round3 as R, run_round7 as Z, signs as SG  # noqa: E402
from test_bot_articles import DAY, day_of, flat  # noqa: E402
from test_bot_his_way import many  # noqa: E402

B = [np.log(0.002), 0.0, 0.0, 0.0]
def at(X, name): return X[:, :, SG.NAMES.index(name)]


def test_no_sign_depends_on_the_future():
    r = np.random.default_rng(5); seen = 0
    for X in many(12, seed=21, end=720):
        for x in X.values():
            for a in r.integers(340, 640, 3): x["bars"][a:a + int(r.integers(4, 9)), 4] = 0
        full = FL.Day(DAY, X); F = SG.signs(full, DAY, b=B); where = {s: i for i, s in enumerate(full.names)}
        for t in r.integers(270, 700, 6):
            Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
            for y in Y.values(): y["bars"][t:, :4] *= np.float32(r.uniform(0.4, 2.5)); y["bars"][t:, 4] = r.integers(0, 3, len(y["bars"]) - t) * 5000
            day = FL.Day(DAY, Y); G = SG.signs(day, DAY, b=B)
            for i, s in enumerate(day.names):
                if s in where: np.testing.assert_array_equal(G[i, :t + 1], F[where[s], :t + 1]); seen += 1
    assert seen > 100


def test_five_minute_candles_are_on_the_clock_and_skip_silence():
    x = flat(4.0); x[330:335, :4] = [(4.0, 4.2, 3.9, 4.1), (4.1, 4.5, 4.1, 4.4), (4.4, 4.4, 4.2, 4.3), (4.3, 4.3, 3.8, 3.9), (3.9, 4.05, 3.9, 4.0)]; x[330, 4] = 0; x[335:340, 4] = 0; q = SG.candles(day_of(x))
    assert [round(float(q[k][0, 66]), 4) for k in "ohlc"] == [4.1, 4.5, 3.8, 4.0] and q["v"][0, 66] == 80000                       # the first minute had no trades, so the candle opens at 4.10
    assert np.isnan(q["c"][0, 67]) and q["v"][0, 67] == 0 and q["e9"][0, 67] == q["e9"][0, 66]                                  # nobody traded: no candle, the averages stand still
    assert np.allclose(SG.candles(day_of(x), 1)["c"][0, 331:335], [4.4, 4.3, 3.9, 4.0])


def Q(*rows):
    a = np.array(rows, float); return dict(h=a[None, :, 0], l=a[None, :, 1], c=a[None, :, 2], vw=a[None, :, 3])


def test_the_story_of_the_five_minute_candles():
    n = SG.CLEAN; flat_ = [(4.0, 3.9, 3.95, 3.0)] * n                                                                            # quiet candles over VWAP until 8:20
    q = Q(*flat_, (4.0, 3.0, 3.8, 3.0), (3.7, 2.9, 2.95, 3.0), (2.99, 2.8, 2.85, 3.0), (3.2, 2.9, 2.96, 3.0), (4.5, 3.5, 3.6, 3.0), (4.6, 3.55, 4.5, 3.0)); S = {k: v[0, n:].tolist() for k, v in SG.story(q, np.array([4.4])).items()}
    assert S["m5_lower_highs"] == [0, 1, 2, 0, 0, 0] and S["m5_higher_lows"] == [0, 0, 0, 1, 2, 3]                               # an equal high is not a lower high
    assert S["vwap_holds"] == [1, 1, 1, 1, 1, 1]                                                                                 # touched 3.00 and closed over it, coming from above
    assert S["vwap_rejections"] == [0, 0, 1, 2, 2, 2]                                                                            # the second candle came from above, so it isn't one; the next two were turned away from below
    assert S["tails"] == [0, 0, 0, 0, 1, 1]                                                                                      # 4.50 was a new high and it closed at 3.60, in the lowest third
    assert S["pmh_fails"] == [0] * 6                                                                                             # all of this is before 9:30
    q = Q(*[(4.0, 3.9, 3.95, 3.0)] * 66, (4.5, 4.0, 4.3, 3.0), (4.5, 4.0, 4.45, 3.0), (4.41, 4.0, 4.38, 3.0)); assert SG.story(q, np.array([4.4]))["pmh_fails"][0, 66:].tolist() == [1, 1, 2]


def test_a_silent_candle_changes_nothing():
    n = SG.CLEAN; q = Q(*[(4.0, 3.9, 3.95, 3.0)] * n, (3.9, 3.8, 3.85, 3.0), (np.nan,) * 3 + (3.0,), (3.8, 3.7, 3.75, 3.0)); assert SG.story(q, np.array([9.0]))["m5_lower_highs"][0, n:].tolist() == [1, 1, 2]


def test_pushes_pullback_and_the_volume_of_the_bounce():
    x = flat(4.0, vol=1000); x[:400, 4] = 0; x[400:, :4] = 4.0; r = lambda t, h, l, c, v: x.__setitem__(t, (c, h, l, c, v))
    r(400, 5.0, 4.9, 5.0, 100); r(401, 4.9, 4.6, 4.7, 3000); r(402, 4.7, 4.5, 4.6, 5000); r(403, 4.8, 4.6, 4.8, 1000); r(404, 4.9, 4.7, 4.9, 3000); r(405, 4.6, 4.4, 4.5, 2000); r(420, 5.1, 4.5, 5.1, 100); L, B_, V = SG.since_high(day_of(x))
    assert L[0, 400] == 1 and np.isnan(B_[0, 400]) and np.isnan(V[0, 400])                                                       # the first high of the day
    assert B_[0, 402] == pytest.approx(0.2) and np.isnan(V[0, 402])                                                              # low 4.50, high 5.00, closed at 4.60; no bounce yet
    assert B_[0, 404] == pytest.approx(0.8) and V[0, 404] == pytest.approx(2000 / 4000)                                          # two minutes up on 4,000 shares after two minutes down on 8,000
    assert np.isnan(V[0, 405]) and B_[0, 405] == pytest.approx(0.1 / 0.6)                                                        # a new low: the bounce is part of the way down now
    assert L[0, 419] == 1 and L[0, 420] == 2                                                                                     # a new high 20 minutes later is a new push


def test_the_other_signs_by_hand():
    x = flat(4.0, vol=20000); x[329, :4] = (4.0, 4.0, 4.0, 4.0); x[200, 1] = 5.0; x[330, 0] = 4.4; x[394:400, :4] *= np.linspace(1, 1.2, 6)[:, None]; x[400:405, 4] = 0; F = SG.signs(day_of(x), DAY, {"AAA": (3.0, 0.8, 12.0, 0.5)}, {"AAA": (np.nan, [("2020-01-01", "20191215", 100, 5000, 7)])}, B)[0]; f = lambda t, k: float(F[t, SG.NAMES.index(k)])
    assert f(405, "pauses") == 0 and f(406, "pauses") == 1 and f(406, "since_pause") == 1 and f(410, "since_pause") == 5 and f(406, "pause_move") == pytest.approx(0.2, abs=1e-6)                       # known once it trades again
    assert np.isnan(f(330, "open_gap")) and f(331, "open_gap") == pytest.approx(np.log(2.2), abs=1e-6) and np.isnan(f(329, "premarket_fade")) and f(330, "premarket_fade") == pytest.approx(-0.2, abs=1e-6)
    assert f(300, "premarket_share") == 1 and f(340, "premarket_share") == pytest.approx(330 / 340, abs=1e-6) and f(340, "to_half") == pytest.approx(0.125, abs=1e-6) and f(340, "spread") == pytest.approx(0.002, abs=1e-6)          # the next half dollar over 4.00 is 4.50
    assert [f(340, k) for k in ("runs_before", "since_run", "yesterday_volume", "fails_days")] == [3.0, 12.0, 0.5, 7.0] and f(340, "runs_held") == pytest.approx(0.8) and f(340, "fails_usual") == pytest.approx(0.05)
    x = flat(4.0); x[300:, :4] *= 0.5; F = SG.signs(day_of(x), DAY, b=B)[0]; assert F[340, SG.NAMES.index("vwap_side")] == -40                                                                        # 40 minutes under VWAP


def test_a_stocks_own_past():
    d0 = datetime.date(2019, 12, 2); bar = lambda n, h, c, v: ((d0 + datetime.timedelta(days=n)).isoformat(), c, h, c, c, v); rows = [bar(k, 1.0, 1.0, 1000) for k in range(20)]; rows[10] = bar(10, 1.3, 1.17, 1000); rows[11] = bar(11, 1.5, 1.0, 1000); rows[19] = bar(19, 1.0, 1.0, 4000)
    assert SG.own_past(rows, "2019-12-22") == (1.0, pytest.approx(0.9), 10.0, pytest.approx(np.log(4)))                           # up exactly 30% on the 11th day, kept 90% of it; 1.50 is only 28% over 1.17
    assert SG.own_past(rows, "2019-12-21")[3] == pytest.approx(0.0) and SG.own_past(rows, "2019-12-13")[:3] == (1.0, pytest.approx(0.9), 1.0)                                                         # it ran yesterday; today's bar and later ones are never used
    assert all(np.isnan(v) for v in SG.own_past(rows[:1], "2020-01-02")) and np.isnan(SG.own_past(rows[:5], "2020-01-02")[1]) and SG.own_past(rows[:5], "2020-01-02")[0] == 0


# ---- M4 and M5
def test_results_in_units_of_risk():
    f = lambda r, z: float(Z.in_risk(np.array([r]), np.array([z]))[0]) * 6; assert f(0.2, 0.1) == pytest.approx(2.0) and f(-0.12, 0.1) == pytest.approx(-1.2)
    assert f(0.9, 0.1) == pytest.approx(3.0) and f(-0.9, 0.1) == pytest.approx(-3.0) and f(0.01, 0.01) == pytest.approx(0.8)      # a 1% stop would need half the account; at 40% of it, 1% is 0.8 times the risk
    assert abs(Z.in_risk(np.array([9.0, -9.0]), np.array([0.05, 0.05]))).max() == 0.5                                             # so coach.learn, which cuts at half a unit, changes nothing


def test_the_bar_comes_from_last_year_only():
    year = np.repeat([2018, 2019, 2020], 100); s = np.concatenate([np.arange(100.0), 1000 + np.arange(100.0), 9000 + np.arange(100.0)]); s[5] = np.nan
    assert Z.bar(s, year, 2019, 4) == pytest.approx(np.percentile(np.delete(np.arange(100.0), 5), 96)) and Z.bar(s, year, 2020, 1) == pytest.approx(1000 + np.percentile(np.arange(100.0), 99))
    assert Z.percent_of(("a", "b", "top 4%")) == 4 and [len(Z.GRID4), len(Z.GRID5)] == [12, 12]


def test_the_signs_sit_next_to_the_facts_of_the_same_stock_and_minute(monkeypatch):
    X = {s: x for D in many(3, seed=5, end=720) for s, x in D.items()}
    for x in X.values(): x["bars"][:, 4] *= 5; x["row"] = dict(x["row"], dv14=2e5, atr=0.2)
    d = "2019-06-04"; day = FL.Day(d, X); assert day.n > 1
    for k, v in dict(new={d: day}, b=B, daily={}, heat={d: (np.nan,) * 8}, prev={}, filed={}, who={}, lists={}, yesterday={}).items(): monkeypatch.setitem(R.W, k, v)
    for k, v in dict(past={d: {day.names[1]: (1.0, 0.5, 7.0, 0.1)}}, fails={}).items(): monkeypatch.setitem(Z.W, k, v)
    m = Z.shorts(d); n = len(C.NAMES); assert m["X"].shape[1] == n + len(SG.NAMES) and m["t"].min() >= 260 and m["t"].max() < 660 and (m["t"] % 5 == 0).all() and len(m["block"]) == len(m["t"])
    F = SG.signs(day, d, Z.W["past"][d], {s: (np.nan, None) for s in day.names}, B); k = len(m["t"]) // 2; np.testing.assert_array_equal(m["X"][k, n:], F[m["i"][k], m["t"][k]]); own = m["X"][m["s"] == day.names[1], n + SG.NAMES.index("since_run")]; assert len(own) and (own == 7.0).all()
    monkeypatch.setattr(Z.RS, "DEPTHS", Z.DEPTHS); b = Z.bids(d); assert b["X"].shape[1] == n + len(SG.NAMES) and all("r %s %s" % (z, k) in b for z in Z.DEPTHS for k in Z.RS.BACKS)
