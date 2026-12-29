"""Round 7, M1 to M3: pauses, the wick and the failed bounce worked out by hand on made-up candles, and proof that no signal can see the future."""
import os, sys
import numpy as np
import pytest

BOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "bot")
sys.path.insert(0, BOT)
import articles as A, coach as C, flush as FL, his_way as H, lab, pauses as PA, run_round3 as R, run_round4 as R4, signs as SG  # noqa: E402
from test_bot_his_way import many  # noqa: E402

DAY = "2020-01-02"


def flat(price=4.0, n=720, vol=20000):
    """A busy stock that sits still: about 80,000 dollars a minute."""
    x = np.tile(np.array([price, price + 0.01, price - 0.01, price, vol], float), (n, 1)); return x


def day_of(x, pc=2.0): return FL.Day(DAY, {"AAA": dict(row=dict(pc=pc, rawpc=pc, etf=False, av14=1e5), bars=np.asarray(x, np.float32))})


@pytest.fixture(autouse=True)
def spread(monkeypatch): monkeypatch.setitem(R.W, "b", [np.log(0.002), 0.0, 0.0, 0.0])                # half a spread of 0.2% everywhere


# ---- pauses
def test_a_pause_is_four_to_sixty_silent_minutes_in_a_busy_stock():
    def seen(a, t, vol=20000, start=0): x = flat(vol=vol); x[a:t, 4] = 0; x[:start, 4] = 0; return PA.pauses(x[:, 4], x[:, 3], 720)
    assert seen(400, 404) == [(399, 404, 0.0)] and seen(400, 460) == [(399, 460, 0.0)]                  # the last minute with trades and the first one after
    assert seen(400, 403) == [] and seen(400, 461) == []                                                # three silent minutes are no pause, more than an hour isn't this kind of pause
    assert seen(400, 404, vol=4900) == [] and seen(400, 404, vol=5000) == [(399, 404, 0.0)]             # $98,000 in five minutes is too quiet, $100,000 is enough
    assert seen(700, 720) == []                                                                         # it never traded again that day
    assert seen(320, 326) == []                                                                         # before the open there are no pauses
    x = flat(); x[396, 4] = x[398, 4] = 0; x[400:405, 4] = 0; assert PA.pauses(x[:, 4], x[:, 3], 720) == []                     # only 4 of the 6 minutes before it had trades
    x = flat(); x[394:400, :4] *= np.linspace(1, 1.2, 6)[:, None]; x[400:405, 4] = 0; assert PA.pauses(x[:, 4], x[:, 3], 720)[0][2] == pytest.approx(0.2)


# ---- M1
def paused(after, a=400, t=405, price=4.0, before=1.2):
    """Runs up 20% into a pause from a to t, then trades the given candles (o, h, l, c)."""
    x = flat(price); x[a - 6:a, :4] *= np.linspace(1, before, 6)[:, None]; x[a:, :4] = after[-1][3]; x[a:t, 4] = 0
    for k, r in enumerate(after): x[t + k, :4] = r
    return day_of(x)


def test_first_tick_buys_the_reopening_and_reclaim_waits_for_the_dip():
    d = paused([(5.00, 5.05, 4.90, 4.92), (4.92, 4.96, 4.80, 4.95), (4.95, 5.10, 4.94, 5.06), (5.07, 5.20, 5.05, 5.15)]); L = A.reopened(d, 0, 715); assert [x[:3] for x in L] == [(405, "up", "first tick"), (408, "up", "reclaim")]
    t, _, _, e, stop, back, a = L[0]; assert (t, e, back, a) == (405, 5.0, 405, 399) and stop == pytest.approx(4.5)
    _, _, _, e, stop, back, _ = L[1]; assert e == 5.07 and stop == pytest.approx(4.79) and back == 405                          # closed back over 5.00 in the third candle, bought at the next open, stop a cent under 4.80
    assert len(A.reopened(paused([(5.00, 5.05, 4.96, 5.03)] * 3), 0, 715)) == 1                          # it dipped less than 1%: nothing to take back
    assert len(A.reopened(paused([(5.00, 5.05, 4.80, 4.99)] * 30), 0, 715)) == 1                         # it never closed back over 5.00
    assert len(A.reopened(paused([(5.00, 5.01, 4.20, 4.21), (4.21, 5.10, 4.2, 5.05), (5.05, 5.06, 5.0, 5.0)]), 0, 715)) == 1                    # the stop would be 17% away
    near = A.reopened(paused([(5.00, 5.05, 4.95, 5.04), (5.04, 5.1, 5.0, 5.1)]), 0, 715)[1]; assert near[0] == 406 and near[4] == pytest.approx(5.04 * 0.97)         # the dip can be in the first candle; the stop is at least 3% away
    assert len(A.reopened(paused([(5.00, 5.05, 4.90, 5.04), (5.16, 5.2, 5.1, 5.1)]), 0, 715)) == 1       # jumped more than 2% over the close


def test_a_second_pause_ends_the_wait():
    x = np.array(paused([(5.00, 5.05, 4.90, 4.92)] * 3 + [(5.0, 5.1, 5.0, 5.1)]).A[0]); x[:, 4] = np.nan_to_num(x[:, 4]); y = x.copy(); y[406:410, 4] = 0; y[410:, :4] = (5.0, 5.1, 5.0, 5.1); y[410:, 4] = 20000
    L = A.reopened(day_of(y), 0, 715); assert [z[2] for z in L] == ["first tick"]                        # paused again after one minute, and that one minute wasn't busy enough to count as a pause of its own


def test_a_pause_on_the_way_down_is_called_that():
    d = paused([(4.4, 4.5, 4.4, 4.5)], price=5.0, before=0.9); assert A.reopened(d, 0, 715)[0][1] == "down"


def test_pause_trades_do_not_change_when_the_future_does():
    r = np.random.default_rng(2); seen = 0
    for X in many(30, seed=4, end=720):
        for x in X.values():
            x["bars"][:, 4] *= 20
            for a in r.integers(340, 640, 4): x["bars"][a:a + 5, 4] = 0
        full = FL.Day(DAY, X)
        for i in range(full.n):
            for g in A.reopened(full, i, 715)[:4]:
                t = g[0]; Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
                for y in Y.values(): o = y["bars"][t, 0].copy(); y["bars"][t:, :4] *= np.float32(r.uniform(0.5, 2)); y["bars"][t, 0] = o; y["bars"][t:, 4] = 7
                assert g in A.reopened(FL.Day(DAY, Y), i, 715); seen += 1
    assert seen > 100


def test_the_timed_exit_by_hand():
    x = flat(5.0); x[401] = (5.0, 5.61, 4.99, 5.5, 100); T = lambda e, s, g, m, z=x: A.timed(z, 400, e, s, g, 400 + m)
    assert T(5.0, 4.5, 5.6, 10) == (5.6, 401, "target") and T(5.0, 4.5, 5.61, 10) == (5.0, 410, "time")  # one cent more than the target is needed
    y = x.copy(); y[401, 2] = 4.4; assert T(5.0, 4.5, 5.6, 10, y) == (4.5, 401, "stop")                  # both in one candle: the stop
    y = x.copy(); y[401, :4] = (4.2, 5.7, 4.1, 4.3); assert T(5.0, 4.5, 5.6, 10, y) == (4.2, 401, "stop")                                         # it opened under the stop
    y = flat(5.0); y[400, 1] = 6.0; assert T(5.0, 4.5, 5.6, 5, y) == (5.0, 405, "time")                  # nothing is sold at the target in the minute of the buy
    y = flat(5.0); y[405:409, 4] = 0; y[409, 0] = 4.0; assert T(5.0, 3.5, 5.6, 5, y) == (4.0, 409, "time")                                        # paused when the time is up: the first price after it


def test_what_a_pause_trade_costs():
    assert A.paid(5.0, 5.5, "target", 0, 0, 0) == pytest.approx(0.10) and A.paid(5.0, 5.5, "target", 0.01, 0.01) == pytest.approx(5.5 / 5.05 - 1)
    assert A.paid(5.0, 5.5, "time", 0.01, 0.01) == pytest.approx(5.5 * 0.99 / 5.05 - 1) and A.paid(5.0, 4.5, "stop", 0.01, 0.01) == pytest.approx(4.5 * 0.98 / 5.05 - 1)
    assert A.paid(5.0, 4.5, "stop", 0.01, 0.01, 2.0) == pytest.approx(4.5 * 0.96 / 5.10 - 1)


def test_a_day_of_pause_trades_in_the_account(monkeypatch):
    d = paused([(5.00, 5.05, 4.90, 4.92), (4.92, 4.96, 4.80, 4.95), (4.95, 5.10, 4.94, 5.06), (5.07, 5.30, 5.05, 5.30), (5.30, 5.70, 5.28, 5.65)]); monkeypatch.setitem(R.W, "new", {DAY: d}); G, T, T2 = A.m1_day(DAY)
    assert len(G) == 2 and [len(T[v]) for v in A.GRID1] == [1, 1, 1, 1, 0, 0, 0, 0]; t = T[("up", "reclaim", "quick")][0]; hf = 0.002 * 2.4                                                       # 2.4 times the usual spread
    assert (t["k"], t["x"], t["why"]) == (408, 409, "target") and t["w"] == pytest.approx(0.005 / (0.28 / 5.07)) and t["r"] == pytest.approx(t["w"] * (5.35 / (5.07 * (1 + hf)) - 1), rel=1e-6)      # 5.07 + 0.28 = 5.35
    assert T2[("up", "reclaim", "quick")][0]["r"] == pytest.approx(t["w"] * (5.35 / (5.07 * (1 + 2 * hf)) - 1), rel=1e-6)


def test_one_trade_a_stock_at_a_time_and_three_tries():
    t = lambda s, k, x: dict(s=s, k=k, x=x); L = [t("A", 1, 5), t("A", 5, 6), t("A", 6, 7), t("B", 2, 3), t("A", 8, 9), t("A", 10, 11)]
    assert [(x["s"], x["k"]) for x in A.split(L)] == [("A", 1), ("B", 2), ("A", 6), ("A", 8)]            # A's trade at 5 starts in the minute the first one ends


# ---- M2
def Q(o, h, l, c, e9=4.0, e20=3.9, vw=3.8): f = lambda x: np.array([[float(x)]]); return dict(o=f(o), h=f(h), l=f(l), c=f(c), e9=f(e9), e20=f(e20), vw=f(vw))


def test_what_counts_as_a_wick():
    w = lambda *a, **k: bool(A.wick(Q(*a, **k))[0, 0])
    assert w(4.10, 4.13, 4.00, 4.12) and w(4.12, 4.13, 4.00, 4.10)                                      # reached the 9 EMA at 4.00 and closed over it; green or red
    assert w(4.10, 4.13, 4.012, 4.12) and not w(4.10, 4.13, 4.013, 4.12)                                # at most 0.3% over the line
    assert not w(4.10, 4.24, 4.00, 4.12)                                                                 # the wick is less than half the candle
    assert not w(4.06, 4.13, 4.00, 4.12)                                                                 # the wick is as big as the body, it needs twice that
    assert not w(4.025, 4.035, 3.999, 4.03)                                                              # under 1% high
    assert not w(4.10, 4.13, 4.00, 4.12, e20=4.05) and not w(4.10, 4.13, 4.00, 4.12, vw=4.2)             # not on the front side
    assert w(4.10, 4.13, 4.00, 4.12, e9=3.95, vw=4.00) and not w(4.10, 4.13, 4.00, 4.12, e9=3.95, vw=3.8)           # VWAP is a line too


def rising(n=720):
    """Climbs a tenth of a cent a minute from $3, so its 9 EMA is over the 20 and the price is over VWAP."""
    c = 3 + 0.001 * np.arange(n); return np.stack([c - 0.001, c + 0.004, c - 0.005, c, np.full(n, 20000.0)], 1)


def test_the_wick_is_bought_at_the_next_open_with_the_stop_under_it():
    x = rising(); e9 = SG.candles(day_of(x), 5)["e9"][0, 69]; x[347, 2] = 3.30; x[350, 0] = 3.36; D = day_of(x); L = A.wicks(D, 5); assert e9 > 3.30                                             # minutes 345 to 349 are one candle
    assert [(t, i, e) for t, i, e, _ in L] == [(350, 0, 3.36)] and L[0][3] == pytest.approx(3.29)
    assert [(t, s) for t, _, _, s in A.wicks(D, 1)] == [(348, pytest.approx(3.29))]                      # on the 1-minute chart one minute after the wick
    y = x.copy(); y[350, 0] = 3.43; assert A.wicks(day_of(y), 5) == []                                   # opened more than 2% over the close
    y = x.copy(); y[350, 4] = 0; assert A.wicks(day_of(y), 5) == []                                      # no trades in that minute
    y = rising(); y[332, 2] = 3.28; assert A.wicks(day_of(y), 5) == [] and A.wicks(day_of(y), 1) == []   # the first five minutes don't count
    y = rising(); y[417, 2] = 3.36; assert A.wicks(day_of(y), 5) == [] and [t for t, *_ in A.wicks(day_of(y), 1)] == [418]                         # the 5-minute candle ends at 11:00: too late


def test_wicks_and_bounces_do_not_change_when_the_future_does():
    r = np.random.default_rng(8); seen = dict(w1=0, w5=0, b=0); D = FL.Day
    for X in many(60, seed=7):
        full = D(DAY, X)
        for name, f in (("w1", lambda d: A.wicks(d, 1)), ("w5", lambda d: A.wicks(d, 5)), ("b", A.bounces)):
            for g in f(full)[:3]:
                t = g[0]; Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
                for y in Y.values(): o = y["bars"][t, 0].copy(); y["bars"][t:, :4] *= np.float32(r.uniform(0.5, 2)); y["bars"][t, 0] = o; y["bars"][t:, 4] = 7
                assert g in f(D(DAY, Y)); seen[name] += 1
    assert min(seen.values()) > 20


def test_his_five_checks():
    x = np.zeros(len(C.NAMES)); f = lambda **k: [x.__setitem__(A.F[a], b) for a, b in k.items()]; f(offers30=0, effect90=0, since_register=np.nan, yesterday_held=0.84, upper5=0.0075)
    assert A.checks(x, True, 0.005, 0.05) == (True,) * 5 and A.checks(x, False, 0.0051, 0.05) == (False, True, False, True, True)                 # the whole spread is 1% of the price, a fifth of a 5% stop
    f(since_register=89, yesterday_held=0.83, upper5=0.008); assert A.checks(x, True, 0.005, 0.05) == (True, False, True, False, False)
    f(since_register=90); assert A.checks(x, True, 0.005, 0.05)[1]; f(offers30=1); assert not A.checks(x, True, 0.005, 0.05)[1]
    f(offers30=np.nan, effect90=np.nan, since_register=np.nan); assert not A.checks(x, True, 0.005, 0.05)[1]                                       # a company nobody could look up


def test_on_one_minute_candles_the_exits_are_round_6s():
    r = np.random.default_rng(3); n = 0
    for X in many(12, seed=11, end=460):
        for x in X.values():
            a = FL.ff(x["bars"]) if hasattr(FL, "ff") else x["bars"]; t = int(r.integers(340, 430)); e = float(a[t, 0]); stop = e * (1 - r.uniform(0.01, 0.06)); top = float(a[:t, 1].max())
            for how in ("2R", "his"):
                if not (a[t - 1, 4] > 0 and a[t, 4] > 0): continue
                assert A.follow(a, t, e, stop, how, top, 1, 450, 999) == H.follow(a, t, e, stop, how, top, 450); n += 1
    assert n > 200


def test_his_exits_on_the_five_minute_chart():
    x = flat(5.0); e, stop = 5.0, 4.9; x[400:405, 2] = 4.95; x[402, 1] = 5.31; x[404, 3] = 5.28                          # half is sold at 5.30, the day's high before the buy; the candle closes strong, so the stop goes to 5.00
    x[405:410, :4] = (5.2, 5.25, 5.15, 5.2); x[410:415, :4] = (5.2, 5.3, 5.16, 5.2); x[415:, :4] = (5.2, 5.3, 5.18, 5.25); x[416, 2] = 5.10
    assert A.follow(x, 400, e, stop, "his", 5.30, 5) == ([(0.5, 5.30, "first level"), (0.5, pytest.approx(5.15), "trailing stop")], 416)                          # a cent under 5.16, the low of the last finished candle
    x[416, 0] = 5.12; assert A.follow(x, 400, e, stop, "his", 5.30, 5)[0][1][1] == pytest.approx(5.12)                   # opened under the stop
    x[412, 2] = 5.13; assert A.follow(x, 400, e, stop, "his", 5.30, 5) == ([(0.5, 5.30, "first level"), (0.5, pytest.approx(5.14), "trailing stop")], 412)          # under 5.15, the low of the candle before
    y = flat(5.0); y[400:, 1] = 5.05; assert A.follow(y, 400, e, stop, "his", 5.30, 5) == ([(1.0, 5.0, "30 minutes")], 430) and A.follow(y, 400, e, stop, "2R", 5.30, 5) == ([(1.0, 5.0, "time")], 450)      # nothing happened for 30 minutes
    z = flat(5.0); z[400:405, 2] = 4.95; z[404, :4] = (5.2, 5.40, 5.0, 5.02); z[405, 0] = 5.01; parts, m = A.follow(z, 400, e, stop, "his", 5.35, 5); assert m == 405 and parts[-1][1:] == (5.01, "topping tail")                 # a new high of the day that closed in its lowest third


def test_what_the_wick_trade_costs():
    assert A.result(5.0, [(1.0, 5.2, "target")], 0.01) == pytest.approx(5.2 / 5.05 - 1) and A.result(5.0, [(1.0, 5.2, "30 minutes")], 0.01) == pytest.approx(5.2 * 0.99 / 5.05 - 1)
    assert A.result(5.0, [(0.5, 5.2, "first level"), (0.5, 5.0, "stop at entry")], 0.01) == pytest.approx((0.5 * 5.2 + 0.5 * 5.0 * 0.98) / 5.05 - 1)


# ---- M3
def test_what_counts_as_a_rejection():
    def j(o, h, l, c, vw=4.0): return bool(A.rejection(Q(o, h, l, c, vw=vw))[0, 0])
    assert j(3.95, 3.96, 3.80, 3.85) and not j(3.95, 3.959, 3.80, 3.85)                                  # within 1% of VWAP
    assert j(3.98, 4.10, 3.80, 3.94) and not j(3.98, 4.10, 3.80, 3.96)                                   # closed in the lower half
    assert not j(3.85, 4.00, 3.80, 3.88) and not j(4.2, 4.3, 3.99, 4.05)                                 # green; closed over VWAP


def fallen():
    """Up from $2 to $5 before the open, then under VWAP, with a bounce back to it from 9:45 to 9:50."""
    x = flat(5.0); x[330:, :4] = (4.0, 4.01, 3.99, 4.0); x[:, 4] = 20000; x[345:349, :4] = [(4.0, 4.3, 4.0, 4.3), (4.3, 4.6, 4.3, 4.6), (4.6, 4.98, 4.6, 4.9), (4.9, 4.9, 4.3, 4.35)]; x[349, :4] = (4.35, 4.36, 3.95, 3.96); x[350, 0] = 3.97; return x


def test_the_failed_bounce_is_shorted_at_the_next_open(monkeypatch):
    x = fallen(); x[300, 1] = 5.6; D = day_of(x); q = SG.candles(D, 5); assert q["e9"][0, 69] < q["e20"][0, 69]; L = A.bounces(D); assert [(t, i, more) for t, i, more, _ in L] == [(350, 0, False)] and L[0][3] == pytest.approx(4.98)
    x[346, 4] = 90000; assert A.bounces(day_of(x))[0][2]                                                  # more volume than the candle before
    y = fallen(); assert A.bounces(day_of(y)) == []                                                       # the bounce is less than 3% under the day's high of 5.01
    monkeypatch.setitem(R.W, "new", {DAY: day_of(x)}); monkeypatch.setitem(R.W, "lists", {}); monkeypatch.setitem(R.W, "yesterday", {}); G, T, _ = A.m3_day(DAY); g = G[0]
    assert g["e"] == 3.97 and g["out"][("bounce", "2R")]["dist"] == pytest.approx(0.25) and g["out"][("day high", "2R")]["dist"] == pytest.approx(0.25)                                       # 4.99 is 25.7% away: 25% at most
    o = g["out"][("bounce", "none")]; assert o["px"] == 4.0 and o["r"] == pytest.approx(1 - 4.0 / 3.97 - 0.004 - 0.03) and o["r0"] == pytest.approx(1 - 4.0 / 3.97) and o["r2"] == pytest.approx(1 - 4.0 / 3.97 - 0.008 - 0.03)
    t = T[("more volume", "bounce", "none")][0]; assert t["side"] == -1 and t["w"] == pytest.approx(0.02) and t["r"] == pytest.approx(0.02 * o["r"])
    monkeypatch.setitem(R.W, "yesterday", {(DAY, "AAA"): (1.0, 2.0)}); assert A.m3_day(DAY)[0] == []      # fell 50% yesterday: short-sale restriction


def test_a_stopped_short_costs_a_percent_more(monkeypatch):
    x = fallen(); x[300, 1] = 5.6; x[352, 1] = 5.2; monkeypatch.setitem(R.W, "new", {DAY: day_of(x)}); monkeypatch.setitem(R.W, "lists", {}); monkeypatch.setitem(R.W, "yesterday", {}); o = A.m3_day(DAY)[0][0]["out"][("day high", "2R")]
    assert o["stopped"] and o["px"] == pytest.approx(3.97 * 1.25 * 1.01) and o["r0"] == pytest.approx(-0.25) and o["r"] == pytest.approx(-0.2625 - 0.034) and o["r2"] == pytest.approx(-0.275 - 0.038)


# ---- random entries use the same rules as the real trades
def test_random_entries_follow_the_same_exits(monkeypatch):
    x = flat(5.0); x[401:, :4] = (5.5, 5.61, 5.4, 5.5); D = day_of(x); monkeypatch.setitem(R.W, "new", {DAY: D}); rows = [(0, 0, 400, 0.002, 0.10, "quick", 0.05), (1, 0, 400, 0.002, 0.10, "2R", 0.05)]; r = A.random1((DAY, rows))
    assert r[0] == pytest.approx(0.05 * (5.5 / (5.0 * 1.002) - 1)) and r[1] == pytest.approx(0.05 * (5.5 * 0.998 / (5.0 * 1.002) - 1)) and r[2:].sum() == 0
    r = A.random2((DAY, [(0, 0, 400, 0.002, 0.05, ("2R", 5), 0.1)])); assert r[0] == pytest.approx(0.1 * (5.5 / (5.0 * 1.002) - 1))
    r = A.random3((DAY, [(0, 0, 400, 0.002, 0.10, "none", 0.05)])); assert r[0] == pytest.approx(0.05 * (-0.1111 - 0.004 - 0.03), abs=1e-3)


def test_the_minutes_random_entries_may_use(monkeypatch):
    monkeypatch.setitem(R.W, "new", {DAY: day_of(rising())}); monkeypatch.setitem(R.W, "lists", {}); monkeypatch.setitem(R.W, "yesterday", {}); t = lambda f: [u[2] for u in f(DAY)]
    a, b, c = t(A.watched1), t(A.watched2), t(A.watched3); assert (a[0], a[-1], b[0], b[-1], c[0], c[-1]) == (331, 659, 340, 419, 340, 415) and set(np.diff(c)) == {5}


def test_every_version_runs_and_is_counted_once():
    assert [len(g) for g in (A.GRID1, A.GRID2, A.GRID3)] == [8, 8, 8] and all(isinstance(x, str) for g in (A.GRID1, A.GRID2, A.GRID3) for v in g for x in v)
    x = lambda n: [dict(day="2020-01-%02d" % (k % 28 + 1), out={"a": dict(r0=0.01, r=-0.01)}, dist=0.05) for k in range(n)]
    assert "too few" in A.line("a", x(29), lambda g: g["out"]["a"], lambda g: g["dist"]) and "+1.00%" in A.line("a", x(30), lambda g: g["out"]["a"], lambda g: g["dist"])
