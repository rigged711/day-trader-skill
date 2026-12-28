"""Round 3's flush candle: buys, stops and sells worked out by hand on made-up prints, and proof that it can't see the future."""
import os, sys
import numpy as np
import pytest

BOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "bot")
sys.path.insert(0, BOT)
import data_fetch as F, flush as FL  # noqa: E402


def P(*x):
    a = np.array(x, float); return (a[:, 0] * 1000).astype(np.int32), a[:, 1]


# ---- the buy
def test_buys_once_price_is_back_over_the_last_low_and_the_ema():
    ms, px = P((0, 4.35), (5, 4.31), (9, 4.25), (12, 4.27), (20, 4.33), (20.5, 4.35), (20.9, 4.34), (22, 4.50))
    g = FL.signal(ms, px, 4.32, 4.30)
    assert g["i"] == 4 and g["trig"] == 4.33                            # 4.31 was under the last low only, 4.25 under both, 4.33 is the first print a cent over both
    assert g["e"] == 4.35 and g["stop"] == pytest.approx(4.24)          # worst price in the next second, and a cent under the low so far


@pytest.mark.parametrize("px", [
    ((0, 4.35), (5, 4.31), (9, 4.36)),                                  # under the last low, never under the EMA
    ((0, 4.35), (5, 4.25), (9, 4.32), (12, 4.30)),                      # back to the level but not a cent over it
    ((0, 4.40), (5, 4.45)),                                             # never flushed
])
def test_no_flush_or_no_buy_back_means_no_trade(px):
    assert FL.signal(*P(*px), 4.32, 4.30) is None


def test_a_price_equal_to_the_last_low_is_not_under_it():
    low = float(np.float32(4.28))                                       # 4.2800002 once stored in 4 bytes
    assert FL.signal(*P((0, 4.35), (1, 4.28), (2, 4.40)), low, 4.30) is None


def test_the_low_after_the_buy_does_not_move_the_stop():
    ms, px = P((0, 4.25), (10, 4.33), (12, 4.10)); g = FL.signal(ms, px, 4.32, 4.30)
    assert g["stop"] == pytest.approx(4.24)
    sold, left, _, at = FL.rest_of_minute(ms, px, g, "2R")
    assert left == 0 and at == 12000 and sold == [(1.0, 4.10, "stop", g["stop"])]                    # sold at the worst print, not at the stop price


# ---- the sells inside the same minute
G = dict(e=4.00, trig=4.00, stop=3.90, i=0, k=1)
def cut(sold): return [(s, round(p, 4), w) for s, p, w, _ in sold]


def test_target_needs_one_cent_more_and_cannot_fill_during_the_buy():
    ms, px = P((0, 4.00), (2, 4.20)); assert FL.rest_of_minute(ms, px, G, "2R") == ([], 1.0, 3.90, None)
    ms, px = P((0, 4.00), (2, 4.21)); assert cut(FL.rest_of_minute(ms, px, G, "2R")[0]) == [(1.0, 4.20, "target")]
    ms, px = P((0, 4.00), (0.5, 4.21), (2, 4.05)); assert FL.rest_of_minute(ms, px, dict(G, k=2), "2R") == ([], 1.0, 3.90, None)


def test_in_pieces_half_at_1r_then_the_stop_is_the_entry():
    ms, px = P((0, 4.00), (2, 4.11), (3, 3.99)); sold, left, stop, _ = FL.rest_of_minute(ms, px, G, "pieces")
    assert cut(sold) == [(0.5, 4.10, "first half"), (0.5, 3.99, "stop at entry")] and left == 0
    ms, px = P((0, 4.00), (2, 4.11), (3, 4.31)); sold, left, _, _ = FL.rest_of_minute(ms, px, G, "pieces")
    assert [s[2] for s in sold] == ["first half", "target"] and FL.result(G, sold) == pytest.approx(0.5 * 0.025 + 0.5 * 0.075)


# ---- the sells on the candles after it
def bars(*x):
    A = np.full((430, 5), 4.0); A[:, 4] = 1000
    for i, b in enumerate(x): A[301 + i, :4] = b
    return A


def test_stop_comes_first_in_a_candle_that_touches_both():
    sold, x = FL.later(bars((4.0, 4.5, 3.85, 4.2)), 300, G, "2R", [], 1.0, 3.90, 0.01); assert cut(sold) == [(1.0, 3.861, "stop")] and x == 301


def test_a_gap_under_the_stop_sells_at_the_open():
    assert FL.later(bars((3.70, 3.8, 3.6, 3.7)), 300, G, "2R", [], 1.0, 3.90, 0.01)[0][0][1] == pytest.approx(3.70 * 0.99)


def test_pieces_on_later_candles():
    sold, x = FL.later(bars((4.0, 4.11, 4.01, 4.1), (4.1, 4.31, 4.05, 4.3)), 300, G, "pieces", [], 1.0, 3.90, 0.01)
    assert cut(sold) == [(0.5, 4.10, "first half"), (0.5, 4.30, "target")] and x == 302
    sold, x = FL.later(bars((4.0, 4.11, 3.95, 4.1)), 300, G, "pieces", [], 1.0, 3.90, 0.01)       # up to 1R and under the entry in one candle: assume the second half was stopped
    assert cut(sold) == [(0.5, 4.10, "first half"), (0.5, 3.96, "stop at entry")]


def test_everything_is_sold_at_eleven():
    sold, x = FL.later(bars((4.0, 4.05, 3.95, 4.02)), 300, G, "2R", [], 1.0, 3.90, 0.01, half=0.005); assert x == FL.FLAT and cut(sold) == [(1.0, 3.98, "time")]


def test_double_costs_double_the_slip_on_both_sides():
    g = dict(e=4.02, trig=4.00, stop=3.90); sold = [(0.5, 4.10, "first half", 4.10), (0.5, 3.86, "stop", 3.90)]
    assert FL.result(g, sold) == pytest.approx(0.5 * (4.10 / 4.02 - 1) + 0.5 * (3.86 / 4.02 - 1)) and FL.result(g, sold, 2) == pytest.approx(0.5 * (4.10 / 4.04 - 1) + 0.5 * (3.82 / 4.04 - 1))


def test_a_whole_trade_from_prints_to_result():
    X = {"S%d" % k: stock(1.0 + k, k) for k in range(12)}; day = FL.Day("2020-01-02", X); i, j, low, e9 = day.candles()[3]; lev = max(low, e9); a = min(low, e9) - 0.05
    ms, px = P((0, lev + 0.05), (5, a), (30, lev + 0.02), (59, lev + 0.03)); g = FL.play(day, i, j, (ms, px, np.array([100, 200, 300, 400])), 0.01, 0.004)
    assert g["t"] == pytest.approx(j + 0.5) and g["stop"] == pytest.approx(a - 0.01) and g["shares"] == 600 and g["dist"] == pytest.approx(1 - g["stop"] / g["e"])
    for x in ("2R", "pieces"): o = g["out"][x]; assert o["x"] > g["t"] and o["r2"] < o["r"] and sum(p[0] for p in o["sold"]) == pytest.approx(1)
    assert FL.play(day, i, j, (ms[:2], px[:2], np.array([1, 1])), 0.01, 0.004) is None

# ---- the stocks it watches
def stock(pc, seed=0, n=430, base=None, etf=False, av=1e5, rawpc=None):
    r = np.random.default_rng(seed); c = (base or 1.5 * pc) * np.exp(np.cumsum(r.normal(0.0005, 0.01, n))); o = np.concatenate([[c[0]], c[:-1]]); h = np.maximum(o, c) * (1 + abs(r.normal(0, 0.004, n))); l = np.minimum(o, c) * (1 - abs(r.normal(0, 0.004, n)))
    return dict(row=dict(pc=pc, rawpc=rawpc or pc, etf=etf, av14=av), bars=np.stack([o, h, l, c, r.integers(5000, 50000, n)], 1).astype(np.float32))


def test_what_it_sees_at_a_minute_never_depends_on_later_candles():
    X = {"S%d" % k: stock(1.0 + k, k) for k in range(12)}; full = FL.Day("2020-01-02", X); C = full.candles(); assert len(C) > 24
    r = np.random.default_rng(9)
    for i, j, low, e9 in C[::len(C) // 12]:
        Y = {k: dict(x, bars=x["bars"].copy()) for k, x in X.items()}
        for y in Y.values(): y["bars"][j + 1:, :4] *= np.float32(r.uniform(0.3, 3)); y["bars"][j + 1:, 4] = 7
        day = FL.Day("2020-01-02", Y); assert (i, j, low, e9) in day.candles()
        assert day.leader[i, j] == full.leader[i, j] and day.support(i, j, full.l[i, j]) == full.support(i, j, full.l[i, j])


def test_who_qualifies():
    X = {"FUND": stock(2.0, 1, etf=True), "PRICEY": stock(25.0, 2), "NEVER": stock(2.0, 3, av=0), "GOOD": stock(2.0, 4), "PENNY": stock(0.5, 5, base=0.8), "RAN": stock(0.5, 6, base=1.6), "ABCDW": stock(2.0, 7), "ABCDR": stock(2.0, 8), "ABCDU": stock(2.0, 9)}
    day = FL.Day("2020-01-02", X); assert day.names == ["GOOD", "PENNY", "RAN"]                     # no funds, warrants, rights or units, nothing that closed over $20, nothing that never traded before
    q = dict(zip(day.names, day.q[:, 100:].any(1))); assert q == {"GOOD": True, "PENNY": bool((day.c[1] >= 1).any()), "RAN": True}
    for i in range(day.n):
        j = np.nonzero(day.q[i])[0]
        if len(j): assert day.cv[i, j[0] - 1] >= FL.SHARES and day.c[i, j[0] - 1] >= 1.3 * day.pc[i, 0]


def test_the_leader_has_the_most_dollars_traded():
    a, b = stock(2.0, 1), stock(2.0, 2); a["bars"][:, 4] = 20000; b["bars"][:, 4] = 20000; b["bars"][300:, 4] = 200000
    day = FL.Day("2020-01-02", {"A": a, "B": b}); k = np.nonzero(day.leader.any(0))[0]; assert (day.leader[:, k].sum(0) == 1).all()
    assert day.leader[1, 420] and np.argmax(day.usd[:, 419]) == 1


def test_support_is_vwap_or_a_broken_old_high():
    n = 400; c = np.full(n, 3.0); c[100:110] = 4.0; c[200:] = 5.0; A = np.stack([c, c + 0.01, c - 0.01, c, np.full(n, 1e4)], 1); A[104, 1] = 4.20                  # an old high at 4.20, broken at minute 200
    day = FL.Day("2020-01-02", {"A": dict(row=dict(pc=2.0, rawpc=2.0, etf=False, av14=1e5), bars=A)}); vw = day.vw[0, 299]; assert abs(vw - 3.9) < 0.3
    assert day.support(0, 300, 4.18) and day.support(0, 300, vw) and not day.support(0, 300, 4.60)
    assert not day.support(0, 150, 4.18)                                 # not broken yet


# ---- reading the prints
def test_prints_are_sorted_and_odd_ones_are_dropped(monkeypatch):
    def tr(t, p, c, z="C"): return dict(t="2024-03-05T13:%s00Z" % t, p=p, s=100, c=c, z=z)
    pages = [dict(trades=[tr("44:01.5", 2.0, ["@", "T"]), tr("44:00.25", 1.9, ["@"]), tr("44:02.0", 9.9, ["@", "I"])], next_page_token="x"), dict(trades=[tr("45:00.0", 2.1, ["@"]), tr("44:03.0", 8.8, ["Z"]), tr("44:04.0", 7.7, [" ", "B"], "A")])]
    monkeypatch.setattr(F, "get", lambda path, **p: pages[1 if "page_token" in p else 0])
    ms, px, sz = F.prints("AISP", "2024-03-05", 283, 284, "2024-07-01")                               # 8:43 and 8:44 ET are 13:43 and 13:44 UTC
    assert ms.tolist() == [60250, 61500] and px.tolist() == [1.9, 2.0]


def test_a_stock_that_faded_before_the_open_is_still_on_the_list(monkeypatch, tmp_path):
    """The daily high leaves out pre-market trades, so a list made from it hides the stocks that were up 40% at 8:30 and never came back."""
    dt = [("d", "U10"), ("s", "U5"), ("h", "f8"), ("pc", "f8"), ("rawpc", "f8"), ("v", "f8"), ("av14", "f8"), ("etf", "?")]; (tmp_path / "table").mkdir()
    T = np.array([("2020-01-02", s, h, 2.0, 2.0, v, 1e5, e) for s, h, v, e in (("FADE", 2.2, 9e5, 0), ("RUN", 3.0, 9e5, 0), ("THIN", 2.2, 9e5, 0), ("CALM", 2.1, 9e5, 0), ("FUND", 2.2, 9e5, 1), ("QUIET", 2.2, 1e5, 0))], dtype=dt); np.save(tmp_path / "table" / "2020.npy", T)
    early = {"FADE": [(2.9, 6e5)], "THIN": [(2.9, 1e5)], "CALM": [(2.1, 6e5)], "RUN": [(2.9, 6e5)], "FUND": [(2.9, 6e5)], "QUIET": [(2.9, 6e5)]}; asked = []
    def bars(syms, tf, start, end, **k):
        asked.append((tf, tuple(syms), start, end)); return {s: [dict(t="2020-01-02T13:30:00Z", o=h, h=h, l=h, c=h, v=v) for h, v in early[s]] for s in syms}
    monkeypatch.setattr(F, "D", str(tmp_path)); monkeypatch.setattr(F, "bars", bars); F.stage_early([2020])
    assert asked[0] == ("30Min", ("CALM", "FADE", "THIN"), "2020-01-02T09:00:00Z", "2020-01-02T14:00:00Z")       # up to the bar that ends at 9:30; the others are on the old lists or don't qualify
    assert list(F.movers("2020-01-02")) == ["FADE"] and F.early_keys(2020) == ["2020-01-02FADE"] and F.listed_days([2020]) == ["2020-01-02"]


def test_prints_only_asks_for_minutes_it_does_not_have(monkeypatch, tmp_path):
    X = {"S%d" % k: stock(1.0 + k, k) for k in range(12)}; monkeypatch.setattr(F, "D", str(tmp_path)); monkeypatch.setattr(F, "movers", lambda d: X); monkeypatch.setattr(F, "listed_days", lambda y: ["2020-01-02"]); asked = []
    monkeypatch.setattr(F, "prints", lambda s, d, a, b, asof: asked.append((s, a, b)) or (np.array([1]), np.array([2.0]), np.array([3])))
    F.stage_prints([2020]); n = len(asked); C = {(FL.Day("2020-01-02", X).names[i], j) for i, j, _, _ in FL.Day("2020-01-02", X).candles()}; import pickle; p = tmp_path / "prints" / "2020-01-02.pkl"; P = pickle.load(open(p, "rb")); assert set(P) == C and n > 5
    F.stage_prints([2020]); assert len(asked) == n                                                          # nothing asked twice
    k = sorted(P)[0]; del P[k]; pickle.dump(P, open(p, "wb")); F.stage_prints([2020]); assert asked[n:] == [(k[0], k[1], k[1])] and set(pickle.load(open(p, "rb"))) == C


def test_his_rules_table_finds_a_rule_that_works_and_reads_the_right_facts():
    import coach as C, his_rules as H, run_round3 as R
    r = np.random.default_rng(0); n = 3000; X = r.normal(size=(n, len(C.NAMES) + len(R.EXTRA))).astype(np.float32); X[:, H.N["minute"]] = r.integers(256, 360, n); X[:, H.N["leader"]] = r.random(n) < 0.3; res = r.normal(-0.005, 0.03, n) + 0.02 * (X[:, H.N["leader"]] > 0)
    G = [dict(day="2020-%02d-%02d" % (1 + i % 12, 1 + i % 28), X=X[i], e=5.0, out={"2R": dict(r=res[i], sold=[(1.0, 5.0, "stop", 5.0)])}) for i in range(n)]; T = {a: (k, w, m, e) for a, k, w, m, e, _ in H.table(G)}
    every, lead = T["every flush candle"], T["the day's leader (most dollars traded)"]; assert every[0] == n and abs(lead[2] - 1.5) < 0.4 and lead[2] - lead[3] > 0 and T["before the open (8:16 to 9:29)"][0] + T["9:30 to 9:59"][0] == n and 0 < lead[3] < 1


def test_the_second_version_of_the_rules_by_hand():
    """Flat at $5.00 with a low of $4.98. The minute dips to $4.90, comes back to $5.02 (buy at $5.03, the highest trade in the next second, stop $4.89, risk 14 cents) and spikes to $5.40. All at twice the risk: sold at $5.31.
    In pieces: half at $5.17, and the rest is stopped at $5.03 in the next minute, 1% worse."""
    import check_k1 as K
    M = [[5.0, 5.0, 4.98, 5.0]] * 301 + [[5.0, 5.4, 4.9, 5.2], [5.2, 5.2, 5.0, 5.1]] + [[5.1] * 4] * 420; T = [(0, 5.0), (1000, 4.90), (2000, 5.02), (2500, 5.03), (30000, 5.40)]
    assert K.trade(M, T, 301, "2R", 0.01, 0.0) == pytest.approx((5.03, 4.89, 5.31 / 5.03 - 1)) and K.trade(M, T, 301, "pieces", 0.01, 0.0) == pytest.approx((5.03, 4.89, (0.5 * 5.17 + 0.5 * 5.03 * 0.99) / 5.03 - 1))
    assert K.trade(M, T[:2], 301, "2R", 0.01, 0.0) is None and K.trade(M, T[:4] + [(30000, 4.80), (30900, 4.70), (31100, 4.60)], 301, "2R", 0.01, 0.0) == pytest.approx((5.03, 4.89, 4.70 / 5.03 - 1))


def test_the_tape_facts_by_hand_and_unknown_facts_count_nowhere(monkeypatch, tmp_path):
    """Three trades in three seconds down to $4.90, then +2c (300 shares), -1c (100) and +4c (200) in 0.3 seconds: 500 of 600 shares on upticks, ten times faster."""
    import coach as C, his_rules as H, pickle, run_round3 as R
    monkeypatch.setattr(H.lab, "DATA", str(tmp_path)); os.makedirs(tmp_path / "prints"); minute = (np.array([0, 1000, 2000, 3000, 3100, 3200, 3300, 9000]), np.array([5.0, 4.99, 4.98, 4.90, 4.92, 4.91, 4.95, 5.2]), np.array([100, 100, 100, 100, 300, 100, 200, 9999]))
    pickle.dump({("AAA", 300): minute}, open(tmp_path / "prints" / "2020-01-02.pkl", "wb")); assert H.tape([dict(day="2020-01-02", s="AAA", j=300, ms=3300, trig=4.95)])[0].tolist() == pytest.approx([500 / 600, 10.0])
    X = np.zeros((4, len(H.N)), np.float32); X[:, H.N["shares"]] = [6.0, 8.0, np.nan, 7.0]; M = {n: (a.tolist(), b.tolist()) for n, a, b in H.rules(X)}; assert M["under 20 million shares"] == ([True, False, False, True], [False, True, False, False])


def test_where_the_money_goes_by_hand():
    """Signal at $5.00, paid $5.05, stop $4.90. One is stopped at $4.85 (asked $4.90): -2.0% at perfect prices, -3.96% for real. One sells at its target of $5.35: +7.0% and +5.94%."""
    import his_rules as H
    g = lambda day, asked, got: dict(day=day, trig=5.0, e=5.05, stop=4.90, dist=0.15 / 5.05, out={"2R": dict(sold=[(1.0, got, "", asked)], r=got / 5.05 - 1)}); perfect, err, after, stop = H.costs([g("2020-01-02", 4.90, 4.85), g("2020-01-03", 5.35, 5.35)])
    assert perfect == pytest.approx(2.5) and after == pytest.approx(50 * (4.85 / 5.05 - 1 + 5.35 / 5.05 - 1)) and stop == pytest.approx(15 / 5.05) and err == pytest.approx(1.96 * (2 * 4.5 ** 2) ** 0.5 / 2)


def test_a_new_ticker_keeps_the_companys_past(monkeypatch, tmp_path):
    """The stored daily facts equal the live ones (newday.py), also for a company that changed its ticker and merged its shares last year."""
    import datetime, pickle
    monkeypatch.setattr(F, "D", str(tmp_path)); [os.makedirs(tmp_path / x) for x in ("table", "daily", "sec")]; r = np.random.default_rng(0); d0 = datetime.date(2019, 1, 2); days = [x.isoformat() for x in (d0 + datetime.timedelta(days=k) for k in range(420)) if x.weekday() < 5]
    c = np.round(3 * np.exp(np.cumsum(r.normal(0, 0.03, len(days)))), 4); f = np.array([10.0 if x < "2019-11-15" else 1.0 for x in days]); S = [(x, p, p * 1.02, p * 0.98, p, 1e6, p) for x, p in zip(days, c)]; day = "2020-02-10"; i = days.index(day); S[i] = (day, c[i - 1], c[i - 1] * 1.6, c[i - 1], c[i - 1] * 1.5, 3e6, 0)
    R = [(x[0],) + tuple(v / k for v in x[1:5]) + (x[5], 0) for x, k in zip(S, f)]; n = sum(x < "2020" for x in days); T = np.array(F.rows_of("NEW", R[n:], S[n:], False, 1), dtype=F.ROW); np.save(tmp_path / "table" / "2020.npy", T); assert F.mover_mask(T).sum() == 1
    dump = lambda o, *p: pickle.dump(o, open(tmp_path.joinpath(*p), "wb")); dump({"NEW": S[n:]}, "daily", "2020_split.pkl"); dump({"NEW": (S[:n], [(x, float(k)) for x, k in zip(days[:n], f)])}, "daily", "2020_before.pkl"); dump({("NEW", "2020"): {"2019-12-31": 5e6}}, "sec", "shares.pkl"); F.facts_year(2020)
    got = pickle.load(open(tmp_path / "facts" / "2020.pkl", "rb"))[0][(day, "NEW")]; live = F.chart(S[-300:], day, 1.0); assert got[:8] == live and got[7] == 260 and got[8] == 5e6 and got[9] == pytest.approx(1.0)          # merged 1 for 10
