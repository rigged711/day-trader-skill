"""Round 6: his three setups and his exits, worked out by hand on made-up candles, and proof that no signal can see the future."""
import os, sys, types
import numpy as np
import pytest

BOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "bot")
sys.path.insert(0, BOT)
import coach as C, flush as FL, his_way as H, lab, run_round3 as R  # noqa: E402
from test_bot_flush import stock  # noqa: E402


# ---- the setups
def S(rows, at=340, e9=3.20, e20=3.00, pmh=9.0, base=(3.30, 3.32, 3.28, 3.30, 1000)):
    """A stock that sits still until minute `at`, then trades the given candles (o, h, l, c, v). Its lines are flat."""
    A = np.tile(np.array(base, float), (430, 1))
    for k, r in enumerate(rows): A[at + k] = r
    o, h, l, c, v = A.T; f = lambda x: np.full(430, float(x)); return types.SimpleNamespace(o=o, h=h, l=l, c=c, v=v, e9=f(e9), e20=f(e20), top=np.maximum.accumulate(h), pmh=pmh)


DIP = [(3.30, 3.30, 3.15, 3.18, 5000), (3.18, 3.26, 3.17, 3.25, 9000)]
def test_a_flush_breaks_the_last_lows_and_the_9_ema():
    s = S(DIP); assert [H.flush(s, j) for j in range(339, 344)] == [False, True, True, True, False]        # the dip at 340 counts for three candles
    assert not H.flush(S(DIP, e9=3.10), 341)                                                               # never under the 9 EMA
    assert not H.flush(S([(3.30, 3.31, 3.28, 3.29, 1)], e9=3.29), 340)                                     # only reached the last low, didn't break it


def test_a_pullback_reaches_the_9_ema_and_holds_the_20_and_the_last_lows():
    near = [(3.30, 3.31, 3.28, 3.30, 5000)] * 2; assert H.pullback(S(near, e9=3.25), 341) and not H.pullback(S(near, e9=3.24), 341)         # 3.28 is within 1% of 3.25, not of 3.24
    assert not H.pullback(S(near, e9=3.25, e20=3.30), 341)                                                 # closed on the 20 EMA, not over it
    s = S(DIP); assert H.flush(s, 341) and not H.pullback(s, 341)                                          # broke the last lows: that's a flush


BREAK = [(3.30, 3.50, 3.30, 3.48, 5000), (3.48, 3.55, 3.47, 3.54, 3000), (3.54, 3.54, 3.42, 3.45, 2000)]
def test_a_retest_needs_the_break_on_volume_and_a_dip_that_holds_the_line():
    s = S(BREAK, pmh=3.40); assert [H.retest(s, j) for j in range(340, 343)] == [False, False, True]       # 3.42 is back within 1% of 3.40
    assert not H.retest(S(BREAK, pmh=3.40, base=(3.30, 3.32, 3.28, 3.30, 6000)), 342)                      # no candle over the line had more volume than the one before it
    assert not H.retest(S(BREAK[:2] + [(3.54, 3.54, 3.36, 3.39, 2000)], pmh=3.40), 342)                    # closed back under it
    assert not H.retest(S(BREAK, pmh=3.38), 342)                                                           # the dip stayed more than 1% over it
    assert not H.retest(S(BREAK[:1] + [(3.48, 3.49, 3.42, 3.45, 100)] * 16, pmh=3.40), 356) and H.retest(S(BREAK[:1] + [(3.48, 3.49, 3.42, 3.45, 100)] * 16, pmh=3.40), 355)              # 15 candles at most
    assert not H.retest(S(BREAK, at=330, pmh=3.40, base=(3.30, 3.32, 3.28, 3.30, 100)), 332) and not H.retest(S(BREAK, pmh=-np.inf), 342)     # the first candle of the open doesn't count as the break (331 has less volume); no trades before the open


# ---- whole days: what a signal needs around it, and that it can't see the future
def many(n, seed=0, end=430):
    """Days of 12 wild stocks each, with pushes and dips."""
    r = np.random.default_rng(seed)
    for _ in range(n):
        X = {}
        for k in range(12):
            z = np.repeat(r.normal(0, 0.010, end // 5 + 1), 5)[:end] + r.normal(0.0005, 0.006, end); c = 3.0 * np.exp(np.cumsum(z)); o = np.concatenate([[c[0]], c[:-1]]) * (1 + r.normal(0, 0.001, end)); w = np.abs(r.normal(0, 0.005, (2, end)))
            X["S%d" % k] = dict(row=dict(pc=1.6, rawpc=1.6, etf=False, av14=1e5), bars=np.stack([o, np.maximum(o, c) * (1 + w[0]), np.minimum(o, c) * (1 - w[1]), c, r.integers(5000, 50000, end) * (r.random(end) > 0.02)], 1).astype(np.float32))
        yield X


def test_signals_do_not_change_when_the_future_does():
    r = np.random.default_rng(5); seen = dict.fromkeys(H.SETUPS, 0)
    for X in many(40):
        G = H.signals(FL.Day("2020-01-02", X)); keep = [g for n in H.SETUPS for g in [x for x in G if x[2] == n][:2]]          # two of each a day keep it quick
        for g in keep:
            t = g[0]; Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
            for y in Y.values(): y["bars"][t + 1:, :4] *= np.float32(r.uniform(0.5, 2)); y["bars"][t + 1:, 4] = 7; y["bars"][t, 1] *= np.float32(r.uniform(1, 1.4)); y["bars"][t, 2:4] *= np.float32(r.uniform(0.7, 1))          # everything after the buy, and how its minute goes on
            assert g in H.signals(FL.Day("2020-01-02", Y)); seen[g[2]] += 1
    assert all(v >= 20 for v in seen.values()), seen


def test_every_signal_keeps_the_rules_around_it():
    n = 0
    for X in many(15, seed=1):
        day = FL.Day("2020-01-02", X)
        for t, i, name, e, stop, room in H.signals(day):
            j = t - 1; c, buy = day.c[i, j], max(day.h[i, j], day.e9[i, j]) + 0.01; n += 1; assert H.FIRST <= t < H.LAST and day.v[i, t] > 0 and stop < day.o[i, t] and e == max(buy, day.o[i, t]) <= min(day.h[i, t], buy * 1.02) + 1e-6
            assert c > day.vw[i, j] and day.e9[i, j] > day.e20[i, j] and c >= 1.3 * day.pc[i, 0] and day.cv[i, j] >= 5e5 and stop <= day.l[i, j] - 0.01 + 1e-6 and 0.01 - 1e-6 <= 1 - stop / buy <= 0.10 + 1e-6
            assert room == (day.h[i, :t].max() >= buy + 2 * (buy - stop) - 1e-6)
    assert n > 100


# ---- his exits
def T(*x, t=340, v=None):
    """Bought at 4.00, the open of minute t."""
    A = np.tile(np.array([4.0, 4.02, 3.98, 4.0, 1000]), (720, 1))
    for k, b in enumerate(x): A[t + k, :4] = b
    for k, n in (v or {}).items(): A[k, 4] = n
    return A


def parts(A, how="his", stop=3.90, top=4.50, t=340, e=4.0): p, n = H.follow(A, t, e, stop, how, top); return [(w, round(x, 4), y) for w, x, y in p], n


def test_twice_the_risk_needs_one_cent_more_and_a_later_candle():
    assert parts(T((4.0, 4.30, 3.95, 4.1), (4.1, 4.20, 4.0, 4.1), (4.1, 4.21, 4.0, 4.1)), "2R") == ([(1.0, 4.20, "target")], 342)
    assert parts(T((4.0, 4.1, 3.95, 4.1), (4.1, 4.5, 3.89, 4.4)), "2R") == ([(1.0, 3.90, "stop")], 341)              # touches both: the stop comes first
    assert parts(T((4.0, 4.1, 3.95, 4.1), (3.7, 4.0, 3.6, 3.9)), "2R") == ([(1.0, 3.70, "stop")], 341)               # opens under the stop


def test_a_stop_touched_in_the_minute_of_the_buy_is_a_loss_at_the_stop():
    assert parts(T((3.80, 4.10, 3.79, 4.05)), "2R") == ([(1.0, 3.90, "stop")], 340)                                  # opened lower and bought at 4.00 on the way up: the dip came first, but nobody can tell from the candle


def test_the_stop_moves_to_the_entry_once_a_candle_breaks_the_last_high_and_closes_over_the_entry():
    up = (4.0, 4.10, 3.95, 4.08)
    assert parts(T(up, (4.08, 4.09, 3.99, 4.0))) == ([(1.0, 4.0, "stop at entry")], 341)
    assert parts(T((4.0, 4.02, 3.95, 4.01), (4.0, 4.01, 3.94, 3.95), (3.95, 4.0, 3.89, 3.9))) == ([(1.0, 3.90, "stop")], 342)            # never broke the last high (4.02), so the first stop stays


def test_half_at_the_old_high_then_under_each_low():
    A = T((4.0, 4.10, 3.95, 4.08), (4.08, 4.51, 4.05, 4.49), (4.49, 4.80, 4.40, 4.78), (4.78, 4.79, 4.38, 4.45))
    assert parts(A) == ([(0.5, 4.50, "first level"), (0.5, 4.39, "trailing stop")], 343)                              # 1 cent under 4.40; under 4.05 before that


def test_the_trailing_stop_never_moves_down():
    A = T((4.0, 4.10, 3.95, 4.08), (4.08, 4.51, 4.30, 4.49), (4.49, 4.50, 4.31, 4.45), (4.45, 4.48, 4.30, 4.40), (4.40, 4.45, 4.29, 4.3)); assert parts(A) == ([(0.5, 4.50, "first level"), (0.5, 4.30, "trailing stop")], 343)


def test_a_topping_tail_sells_everything_at_the_next_open():
    tail = (4.30, 4.60, 4.28, 4.35)
    assert parts(T((4.0, 4.10, 3.95, 4.08), (4.1, 4.3, 4.05, 4.29), (4.29, 4.45, 4.25, 4.27), (4.33, 4.4, 4.3, 4.35)), top=4.40, stop=3.55) == ([(1.0, 4.33, "topping tail")], 343)
    assert parts(T((4.0, 4.10, 3.95, 4.08), tail, (4.33, 4.4, 4.3, 4.35))) == ([(0.5, 4.50, "first level"), (0.5, 4.33, "topping tail")], 342)
    assert parts(T((4.0, 4.10, 3.95, 4.08), tail, (4.33, 4.4, 4.3, 4.35), v={342: 0, 343: 0}))[1] == 344              # halted: sold at the first trade after it


def test_what_is_left_is_sold_at_eleven_or_after_a_halt():
    A = T(); assert parts(A) == ([(1.0, 4.0, "time")], 420); A[420:425, 4] = 0; A[425, 0] = 3.5; assert parts(A) == ([(1.0, 3.5, "time")], 425)


def test_first_level_is_the_nearest_old_high_or_half_dollar_that_pays_the_risk():
    assert H.level(4.0, 0.10, 4.30) == 4.30 and H.level(4.0, 0.10, 4.10) == 4.10 and H.level(4.0, 0.10, 4.09) == 4.50 and H.level(4.0, 0.10, 4.80) == 4.50 and H.level(4.0, 0.50, 4.30) == 4.50 and H.level(4.0, 0.51, 4.30) == 5.0


def test_costs():
    sold = [(0.5, 4.50, "first level"), (0.5, 4.0, "stop at entry")]; assert H.result(4.0, sold, 0.005, 0) == pytest.approx(0.0625)
    assert H.result(4.0, sold, 0.005) == pytest.approx((2.25 + 2.0 * (1 - 0.015)) / (4.0 * 1.005) - 1) and H.result(4.0, sold, 0.005, 2) == pytest.approx((2.25 + 2.0 * (1 - 0.03)) / (4.0 * 1.01) - 1)
    assert H.result(4.0, [(1.0, 4.0, "time")], 0.005) == pytest.approx(0.995 / 1.005 - 1) and H.result(4.0, [(1.0, 4.0, "stop at entry")], 0.005, stop=0.006) == pytest.approx(0.994 / 1.005 - 1)


# ---- the account
def sig(t, s, r, x=None, usd=1.0, setup="flush", leader=True, dist=0.05, day="2020-01-02", room=True):
    o = dict(x=x or t + 2, parts=[(1.0, 1.0, "stop" if r < 0 else "target")], r0=r, r=r, r2=r - 0.01); return dict(day=day, i=s, s=s, t=t, setup=setup, e=1.0, stop=1 - dist, dist=dist, hf=0.004, leader=leader, room=room, usd=usd, out={k: o for k in H.EXITS})


def test_no_new_trades_after_three_losers():
    L = [sig(340 + 10 * k, "S%d" % k, r) for k, r in enumerate((-0.05, 0.10, -0.05, -0.05, 0.10))]; T_ = H.account(L, "his"); assert [t["k"] for t in T_] == [340, 350, 360, 370]
    L[3] = sig(370, "S3", -0.05, x=380); assert [t["k"] for t in H.account(L, "his")] == [340, 350, 360, 370, 380]                    # at 380 the third loser isn't closed yet


def test_one_position_a_stock_three_tries_and_only_its_own_money():
    L = [sig(340, "A", 0.1, x=350), sig(345, "A", 0.1), sig(350, "A", 0.1), sig(351, "A", 0.1), sig(360, "A", 0.1), sig(370, "A", 0.1)]; assert [t["k"] for t in H.account(L, "his")] == [340, 351, 360]
    L = [sig(340, k, 0.1, x=350, usd=u, dist=0.0125) for k, u in (("A", 1), ("B", 3), ("C", 2), ("D", 0))]; T_ = H.account(L, "his"); assert [(t["s"], round(t["w"], 4)) for t in T_] == [("B", 0.4), ("C", 0.4), ("A", 0.2)]          # most dollars first, 40% each, 100% in all
    assert H.account([sig(340, "A", 0.1)], "his")[0]["w"] == pytest.approx(lab.RISK / 0.05) and H.account([sig(340, "A", 0.1)], "his", "r2")[0]["r"] == pytest.approx(0.1 * 0.09)


def test_versions_take_only_the_leader_and_split_setups_and_room():
    G = [sig(340, "A", 0.1), sig(341, "B", 0.1, room=False), sig(342, "X", 0.1, leader=False), sig(342, "C", 0.1, setup="retest", day="2020-01-03")]; T1, T2 = H.versions(G); n = {v: [t["s"] for t in L] for v, L in T1.items() if L}
    assert list(T1) == H.GRID and len(H.GRID) == 12 and n == {**{("flush", "any room", x): ["A", "B"] for x in H.EXITS}, **{("flush", "2R of room", x): ["A"] for x in H.EXITS}, **{("retest", w, x): ["C"] for w in H.ROOMS for x in H.EXITS}} and T2[H.GRID[0]][0]["r"] < T1[H.GRID[0]][0]["r"]


# ---- the report
def test_gaps_count_days_not_trades():
    r = np.array([1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 2.0, 0.0]); day = np.array(list("aaaabcde")); m = np.array([1, 1, 1, 1, 0, 0, 0, 0], bool); a, b, z = H.gap(r, day, m); assert (a, b) == (1.0, 0.5) and z == pytest.approx(0.5 / np.sqrt(0.125 ** 2 * 2 + 0.375 ** 2 + 0.125 ** 2))
    assert H.mean_by_day(np.array([1.0, 1.0, -1.0, -1.0]), list("aabb")) == (0.0, pytest.approx(1.96 * np.sqrt(8) / 4))


def test_his_filters_read_the_right_facts():
    X = np.full((3, len(C.NAMES)), np.nan); f = lambda k, *v: X.__setitem__((slice(None), H.N[k]), v)
    f("shares", 7.0, 7.5, np.nan); f("rel_volume", *np.log([6, 4, 5])); f("vs_vwap", 0.05, 0.15, 0.10); f("price", *np.log([1.5, 5, 12])); f("vs_yesterday_high", 0.2, 0.2, -0.03); f("vs_high20", 0.1, -0.2, -0.3); f("pullback_volume", 0.5, 0.9, np.nan); f("upper5", 0.1, 0.2, 0.3); f("yesterday_held", 0.5, 0.6, 0.7)
    F = {n: (m.tolist(), k.tolist()) for n, m, k in H.filters([dict(X=x, leader=i == 0, t=350 + 10 * i) for i, x in enumerate(X)])}; got = {n: m for n, (m, _) in F.items()}
    assert got == {"the day's leader (most dollars traded)": [True, False, False], "before 10:00": [True, False, False], "under 20 million shares": [True, False, False], "5 times a normal day's volume already": [True, False, True], "at most 10% over VWAP": [True, False, True], "$2 to $10": [False, True, False],
                   "5%+ to the next old high on the daily chart": [True, True, False], "less volume on the pullback than on the way up": [True, False, False], "clean candles (small upper wicks)": [True, False, False], "yesterday's gainers held up well (hot cycle)": [False, False, True]}
    assert F["under 20 million shares"][1] == [True, True, False]


def test_the_final_years_stay_locked():
    with pytest.raises(lab.HoldoutLocked): H.one_day("2025-01-02")
