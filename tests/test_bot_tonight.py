"""The evening page: its lines are the tested plan's lines, its chart is computed right, its checks say what the filings say, and an earlier plan is scored with the test's own code."""
import datetime, json, os, re, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); BOT = os.path.join(ROOT, "research", "bot"); sys.path.insert(0, BOT)
import filings as FI, market_calendar as cal, newday, next_day as ND, smallcaps as C, tonight as T  # noqa: E402

utc = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone.utc)
D0, D, NEXT = "2026-12-24", "2026-12-28", "2026-12-29"                      # Thursday (a half day), Monday, Tuesday
LIST = "Symbol|Security Name|Listing Exchange|Test Issue|Financial Status|ETF\nAAAA|Alpha Corp. - Common Stock|Q|N|N|N\nBBBB|Beta Inc. - Common Stock|N|N||N\nCCCC|Gamma Ltd. - Common Stock|Q|N|D|N\nFFFF|Delta 2X Fund|Q|N|N|Y\nZTST|Test - Common Stock|Q|Y|N|N\n"


def bars(high=7.25, close=6.9, low=4.0, v=9e6, usual=5e5, n=20, first=4.0):
    """n quiet days and then the big one, as daily bars that end on D."""
    days = [(datetime.date.fromisoformat(D) - datetime.timedelta(days=k)).isoformat() for k in range(n, 0, -1)]; return [(d, first, first * 1.02, first * 0.98, first, usual, first) for d in days] + [(D, low, high, low, close, v, close)]


def grid(path, start=330, n=720):
    """1-minute bars from 4:00: flat at the first price until `start`, then along the path of (open, high, low, close)."""
    A = np.full((n, 5), np.nan, np.float32); A[:start] = [path[0][0]] * 4 + [100]
    for i in range(start, n): A[i] = list(path[min(i - start, len(path) - 1)]) + [1000]
    return A


def test_the_evening_starts_16_minutes_after_the_bell():
    assert T.evening(utc(2026, 12, 28, 21, 16)) == (D, NEXT) and T.evening(utc(2026, 12, 29, 3, 0)) == (D, NEXT)               # 16:16 and 22:00 in New York
    for t in (utc(2026, 12, 28, 21, 15), utc(2026, 12, 28, 14, 30)):
        with pytest.raises(SystemExit): T.evening(t)
    assert T.evening(utc(2026, 12, 28, 14, 0)) == (D0, D)                                                                      # before the bell the last session is still the one before
    assert T.evening(utc(2026, 12, 24, 18, 16)) == (D0, D) and T.evening(utc(2026, 12, 26, 18, 0)) == (D0, D)                 # a half day, and a Saturday


def test_the_lines_are_the_tested_plan():
    assert T.lines(7.25) == dict(buy=7.26, most=7.41, stop=6.53, sell=8.35)
    assert (T.STOP, T.TIMES) in {v[1:] for v in C.GRID["n1"]} and C.CHASE == 1.02


def test_the_tested_kind_and_every_reason_against_it():
    ok = lambda why="", fund=False, **k: (lambda r: r[0] is (why == "") and any(why in w for w in r[1] or [""]))(T.tested("AAAA", bars(**k), bars(**k), fund, NEXT))
    assert ok() and ok("a fund", fund=True) and ok("under 1 million", v=9e5, usual=1e4) and ok("two-week average", v=2e6, usual=5e5) and ok("well under its high", close=5.0) and ok("up 20%", close=4.7, high=4.75, low=4.2)
    assert ok("under $2", high=1.95, close=1.9, low=1.0, first=1.2) and ok("between $1 and $20", high=26, close=25, low=15, first=15) and ok("less than 10 days", n=5)
    assert T.tested("AAAA", bars()[-1:], bars()[-1:], False, NEXT)[1] == ["it only just started trading"]


def test_the_example_night_takes_the_biggest_ones_the_account_can_trade():
    L = T.listing(LIST); assert set(L) == {"AAAA", "BBBB", "CCCC", "FFFF"} and L["AAAA"] == dict(name="Alpha Corp.", market="Q", late="N", fund=False) and L["FFFF"]["fund"]
    raw = dict(AAAA=bars(), BBBB=bars(v=5e7), CCCC=bars(v=2e7), FFFF=bars(v=9e7), DDDD=bars()[:-1]); assert T.rule(raw, raw, L, NEXT) == ["BBBB", "CCCC", "AAAA"] and T.rule(raw, raw, L, NEXT, "Q") == ["CCCC", "AAAA"]


def test_the_chart_has_the_right_candles_averages_and_vwap():
    r = np.random.default_rng(1); X = []
    for d in (D0, D):
        c = 5 * np.exp(np.cumsum(r.normal(0, 0.004, 960))); o = np.concatenate([[5], c[:-1]]); A = np.stack([o, np.maximum(o, c) * 1.002, np.minimum(o, c) * 0.998, c, r.integers(1, 900, 960)], 1).astype(np.float32); A[r.random(960) < 0.3] = np.nan; A[200:260] = np.nan; X.append((d, A))
    out = T.chart(X, D); assert [x[0] for x in out] == list(range(270, 720, 5)); e = {n: None for n in (9, 20, 50)}; pv = vv = 0.0
    for d, A in X:
        if d == D: pv = vv = 0.0
        for k in range(0, 960, 5):
            b = [x for x in A[k:k + 5].tolist() if x[4] > 0]
            if not b: continue
            for n in e: e[n] = b[-1][3] if e[n] is None else e[n] + 2 / (n + 1) * (b[-1][3] - e[n])
            pv += sum((x[1] + x[2] + x[3]) / 3 * x[4] for x in b); vv += sum(x[4] for x in b); row = next((x for x in out if x[0] == k), None) if d == D else None
            if row: assert row[1:6] == pytest.approx([b[0][0], max(x[1] for x in b), min(x[2] for x in b), b[-1][3], sum(x[4] for x in b)]) and row[6:] == pytest.approx([e[9], e[20], e[50], pv / vv], abs=1e-4)


def test_a_plan_is_scored_like_the_test():
    P = T.lines(9.99); q = lambda *p: T.score(grid(p), P); up = (9.9, 10.05, 9.9, 10.0)                       # buy 10.00, at most 10.20, stop 9.00, sell 11.50
    assert P == dict(buy=10.0, most=10.2, stop=9.0, sell=11.5)
    assert q((9.9, 9.95, 9.8, 9.9), up, (10.0, 11.6, 10.0, 11.4)) == dict(what="sold", bought=10.0, sold=11.5, times=1.5)
    assert q((9.9, 9.95, 9.8, 9.9), up, (10.0, 10.0, 8.9, 8.95)) == dict(what="stopped", bought=10.0, sold=9.0, times=-1.0)
    assert q((9.9, 9.95, 9.8, 9.9), up, (10.0, 10.3, 9.8, 10.2))["what"] == "out at the end"
    assert q((10.3, 10.4, 10.3, 10.4))["what"] == "no trade" and q((9.5, 9.9, 9.4, 9.8))["what"] == "no trade"        # it opened too far over the line, or never got there
    assert q((9.9, 9.95, 9.8, 9.9), (10.5, 10.6, 10.4, 10.5), (10.3, 10.3, 10.1, 10.2), (10.2, 11.7, 10.2, 11.6)) == dict(what="sold", bought=10.2, sold=11.5, times=1.3)      # it jumped over the line, so the order waited at the limit
    late = grid([(9.9, 9.95, 9.8, 9.9)]); late[330 + 90:, :4] = [10.0, 10.3, 9.9, 10.2]; assert T.score(late, P)["what"] == "no trade"           # after 11:00 in New York


def test_the_checks_say_what_was_filed():
    ks = list(FI.KINDS); t0 = 2_000_000_000; c = lambda *a: dict(T=np.array([t0 - d * 86400 for d, _ in a]), K=np.array([ks.index(k) if k in ks else FI.WARNING for _, k in a]))
    assert T.paper(None, t0)[0][0] and T.paper(c((200, "offer")), t0) == [(False, "No filing to sell new shares in the last 90 days")]
    got = T.paper(c((300, "warning"), (40, "register"), (3, "offer"), (-1, "offer")), t0); assert got == [(True, "It filed a deal to sell new shares 3 days ago"), (True, "It registered new shares for sale 40 days ago"), (True, "It got a warning about its listing 300 days ago")]
    S = lambda **k: [t for w, t in T.checks(dict(dict(name="x", market="Q", late="N", fund=False), **{a: b for a, b in k.items() if a in ("market", "late")}), k.get("sh", 5e6), k.get("merged", np.nan), None, T.lines(k.get("high", 7.25)), t0, k.get("wall")) if w]
    assert not any("Listed" in t for t in S()) and any("only takes Nasdaq" in t for t in S(market="N")) and any("breaks a listing rule" in t for t in S(late="D")) and any("5.0 million shares exist, so" in t for t in S()) and not any("exist" in t for t in S(sh=5e7))
    assert any("no fresh count" in t for t in S(sh=np.nan)) and any("Thursday, December 24, 7.90, is on the way" in t for t in S(wall=(D0, 7.9))) and any("every 3,750 old" in t for t in S(merged=np.log10(3750)))
    assert any("every 20 old" in t for t in S(merged=np.log10(20))) and any("under 10 cents" in t for t in S(high=0.5)) and not any("under 10 cents" in t for t in S())


def test_the_record_comes_from_the_results_file():
    assert T.record() == dict(years=[2019, 2024], n=347, net=-2391, ret=-9.6, won=41, versions=8, made=0)
    assert T.record("n2") == dict(years=[2019, 2024], n=587, net=-5788, ret=-23.2, won=31, versions=6, made=0)


@pytest.fixture
def evening(monkeypatch):
    """A made-up market: no network."""
    calls = []; monkeypatch.setattr(T.SH, "web", lambda u: LIST.encode() if "nasdaqtraded" in u else json.dumps({"0": dict(ticker="AAAA", cik_str=7)}).encode()); monkeypatch.setattr(newday, "daily", lambda s, a, b, adj, **k: {x: bars() for x in s}); monkeypatch.setattr(newday, "covers", lambda d: {7: {"2026-11-01": 5e6}})
    monkeypatch.setattr(T, "minutes", lambda s, d, **k: (calls.append((d, tuple(s))), {x: np.concatenate([grid([(6.9, 7.0, 6.8, 6.9), (7.2, 7.3, 7.2, 7.3), (7.3, 8.6, 7.3, 8.5)]), np.full((240, 5), [7.0, 7.0, 7.0, 7.0, 5])]) for x in s})[1])
    monkeypatch.setattr(FI, "company", lambda cik: dict(T=np.array([]), K=np.array([]))); monkeypatch.setattr(T, "news", lambda s, since: calls.append((since, s))); return calls


def test_a_night_and_the_evening_after(evening, tmp_path):
    f = str(tmp_path / "page"); out = T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); j = json.load(open(f + "/night.json"))
    assert [x["s"] for x in out] == ["AAAA"] and j["day"] == NEXT and j["last"] == D and j["own"] and j["flat"] == 710 and j["stocks"][0]["plan"] == T.lines(7.25) and j["stocks"][0]["ok"] and j["stocks"][0]["now"] == 7.0 and len(j["stocks"][0]["candles"]) == 90
    assert j["nights"] == [dict(day=NEXT, own=True, plans=[dict(s="AAAA", plan=T.lines(7.25))])] and open(f + "/index.html").read() == open(os.path.join(BOT, "tonight.html")).read() and sorted(os.listdir(f)) == ["index.html", "night.json"]
    with pytest.raises(SystemExit): T.night(f, ["NOPE"], utc(2026, 12, 29, 2, 0))
    T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); assert len(json.load(open(f + "/night.json"))["nights"]) == 1                 # the same evening again replaces the plan
    P = json.load(open(f + "/night.json"))["nights"]; assert "went" not in P[0]["plans"][0]


def test_the_evening_after_writes_down_how_it_went(evening, tmp_path, monkeypatch):
    f = str(tmp_path / "page"); T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); late = lambda *a, **k: {x: bars()[1:] + [(NEXT, 7, 9, 7, 8.5, 9e6, 8)] for x in a[0]}; monkeypatch.setattr(newday, "daily", late); T.night(f, ["AAAA"], utc(2026, 12, 30, 2, 0)); N = json.load(open(f + "/night.json"))["nights"]
    assert [x["day"] for x in N] == [NEXT, "2026-12-30"] and N[0]["plans"][0]["went"] == dict(what="sold", bought=7.26, sold=8.35, times=1.49) and "went" not in N[1]["plans"][0]


def test_the_notes_can_say_where_a_plan_stands_and_what_room_is_left(evening, tmp_path):
    f = tmp_path / "page"; f.mkdir(); room = {"balance": 5100.5, "floor": 4800, "on": D}; go = lambda: (T.night(str(f), ["AAAA"], utc(2026, 12, 29, 2, 0)), json.load(open(f / "night.json")))[1]
    j = go(); assert j["account"] is None and j["stocks"][0]["status"] is None
    (f / "notes.json").write_text(json.dumps({"account": room, NEXT: {"AAAA": {"status": "This plan is over"}}})); j = go(); assert j["account"] == room and j["stocks"][0]["status"] == "This plan is over"
    t = open(f / "index.html").read(); assert "[10, 15, 25].map(" in t and "risk = 10;" in t and "At $10 risk" in t and "x.status ?" in t and "N.account" in t and "5100" not in t


def test_nothing_private_and_no_order_code_in_the_page():
    t = "".join(open(os.path.join(BOT, *f)).read() for f in (("tonight.html",), ("tonight.py",), ("chart", "breakwater.pine"), ("chart", "check.cjs")))
    for w in ("api.alpaca", "/v2/orders", "gmail", "APCA_API_SECRET", "UCAR", "GNLN"): assert w not in t


def test_the_last_session_in_words_and_the_old_high_on_the_way():
    y = lambda **k: T.tested("AAAA", bars(**k), bars(**k), False, NEXT)[2]; assert T.today(y(close=7.0)) == "Up 75% on 9.0 million shares, 18 times its two-week average" and T.today(y(close=7.0, v=5e5)) == "Up 75% on 500,000 shares" and T.today(y(close=3.0, low=2.9)).startswith("Down 25%") and "just started" in T.today(None)
    B = bars(); P = T.lines(7.25); assert T.on_the_way(B, P) is None; B[-3] = (B[-3][0], 4, 7.9, 4, 5, 3e6, 5); B[-2] = (B[-2][0], 4, 8.0, 4, 5, 2e6, 5); assert T.on_the_way(B, P) == (B[-3][0], 7.9)
    B[-3] = (B[-3][0], 4, 8.35, 4, 5, 3e6, 5); assert T.on_the_way(B, P) == (B[-2][0], 8.0)                                  # at or over the sell price it isn't in the way


def test_an_old_share_count_is_not_shown_and_notes_read_by_hand_come_first(evening, tmp_path, monkeypatch):
    f = str(tmp_path / "page"); run = lambda: json.load(open((T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)), f + "/night.json")[1]))["stocks"][0]["checks"]
    assert [False, "No filing to sell new shares in the last 90 days"] in run() and any("5.0 million shares exist" in t for _, t in run())
    monkeypatch.setattr(newday, "covers", lambda d: {7: {"2026-06-30": 5e6}}); assert any("no fresh count" in t for _, t in run()) and not any("exist" in t for _, t in run())
    json.dump({NEXT: dict(AAAA=dict(shares=1500000, notes=[[True, "It sold new shares at $1.60"]], drop=["No filing"])), "2026-12-30": dict(AAAA=dict(notes=[[True, "for another day"]]))}, open(f + "/notes.json", "w")); c = run(); assert c[0] == [True, "It sold new shares at $1.60"] and any("1.5 million shares exist" in t for _, t in c) and not any("No filing" in t for _, t in c) and not any("another day" in t for _, t in c)


def test_the_headline_goes_back_two_sessions(monkeypatch, evening, tmp_path):
    f = str(tmp_path / "page"); T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); assert ("2026-12-23", "AAAA") in evening and json.load(open(f + "/night.json"))["since"] == "2026-12-23"      # over Christmas too


def test_a_headline_about_many_stocks_is_not_its_news(monkeypatch):
    x = lambda n, u="https://a.b/c": dict(headline="H%d" % n, created_at="2026-12-24T22:01:06Z", url=u, symbols=["S"] * n); seen = []; monkeypatch.setattr(T.F, "get", lambda p, **k: (seen.append(k["start"]), dict(news=[x(9), x(2), x(1)]))[1])
    assert T.news("AAAA", "2026-12-23") == dict(words="H2", at=1798149666, url="https://a.b/c") and seen == ["2026-12-23T05:00:00Z"]
    monkeypatch.setattr(T.F, "get", lambda p, **k: dict(news=[x(1, "javascript:alert(1)")])); assert T.news("AAAA", "2026-12-23")["url"] == ""; monkeypatch.setattr(T.F, "get", lambda p, **k: dict(news=None)); assert T.news("AAAA", "2026-12-23") is None


HIS = {"whose": "Somebody", "break": 10.0, "hold": 9.1, "before": 8.0, "targets": [13.0, 15.0]}


def test_levels_somebody_else_named_get_a_stop_and_a_half():
    P = T.theirs(HIS); assert P == dict(buy=10.0, most=10.2, stop=9.0, sell=13.0, goals=[13.0, 15.0], hold=9.1, before=8.0, half=11.5, whose="Somebody")
    assert T.theirs(dict(HIS, hold=1.8, before=None, targets=[3.0], **{"break": 2.0}))["stop"] == 1.78 and T.theirs(dict(HIS, targets=[11.0]))["half"] is None       # a target closer than 1.5 times the risk: sell it all there
    for bad in (dict(hold=10.5), dict(targets=[9.5]), dict(targets=[15.0, 13.0]), dict(before=9.5)):
        with pytest.raises(SystemExit): T.theirs(dict(HIS, **bad))


def test_the_break_and_dip_worked_out_by_hand():
    """Yesterday's high 9.99, so the line is 10.00. It breaks at 9:35, comes back to the line at 9:40 and then goes up or down."""
    def day(*after, over=9.0):
        A = np.full((720, 5), np.nan); A[:330] = [over] * 4 + [100]; A[330:335] = [9.5, 9.6, 9.4, 9.5, 1000]; A[335] = [9.6, 10.2, 9.6, 10.1, 1000]; A[336:340] = [10.1, 10.2, 10.05, 10.1, 1000]; A[340] = [10.05, 10.05, 9.9, 9.95, 1000]
        for i in range(341, 720): A[i] = list(after[min(i - 341, len(after) - 1)]) + [1000]
        return dict(s="A", yh=9.99, A=A)
    q = lambda x, far=0.10, how="half", **k: C.dip(x, far, how, 380, **k); up = day((10, 10.1, 9.95, 10), (10.1, 11.6, 10.1, 11.5), (11.5, 13.2, 11.4, 13)); r = lambda t: (t["k"], t["x"], round(t["e"], 2), round(t["px"], 4), t["stopped"])
    assert r(q(up)) == (340, 343, 10.0, 12.25, False) and r(q(up, how="1.5R")) == (340, 342, 10.0, 11.5, False) and r(q(up, how="3R")) == (340, 343, 10.0, 13.0, False)
    assert r(q(day((10, 10.1, 9.95, 10), (9.5, 9.5, 8.9, 9.0)))) == (340, 342, 10.0, 8.91, True)                                                # the stop at 9.00, 1% worse
    assert r(q(day((10.1, 11.6, 10.1, 11.5), (11, 11, 9.9, 9.95)))) == (340, 342, 10.0, 10.7, False)                                              # half at 11.50, the rest at the price paid, 1% worse
    assert r(q(day((10, 11.6, 10, 11.5)))) == (340, 341, 10.0, 10.7, False)                                                                      # both in one minute: the rest counts as stopped
    assert q(day((10, 10, 10, 10), over=12.0)) is None                                                                                            # the line is under VWAP, so nobody buys
    x = day((10, 10, 10, 10)); x["A"][340:] = [10.1, 10.2, 10.0, 10.1, 1000]; assert q(x) is None                                                # it touched the line, but nothing traded under it
    x = day((10, 10, 10, 10)); x["A"][335:] = [9.6, 9.99, 9.5, 9.6, 1000]; assert q(x) is None                                                   # it never broke
    x = day((8.5, 8.6, 8.4, 8.5)); x["A"][340] = [8.8, 8.9, 8.7, 8.8, 1000]; assert r(q(x)) == (340, 340, 8.8, round(8.8 * 0.99, 4), True)     # it fell through the line and the stop at once: out at the price paid, 1% worse
    x = dict(s="A", yh=1.5, A=day((1, 1, 1, 1))["A"] / 6.5); assert q(x) is None and q(x, near=1.8, goal=2.0) is not None                        # under $2 the test never traded, a drawn plan is scored anyway


def test_a_break_and_dip_plan_is_scored_with_its_own_prices():
    P = T.theirs(HIS); mk = lambda *after: np.array([[9.0, 9.0, 9.0, 9.0, 100]] * 330 + [[9.5, 9.6, 9.4, 9.5, 1000]] * 5 + [[9.6, 10.2, 9.6, 10.1, 1000], [10.1, 10.2, 10.05, 10.1, 1000], [10.05, 10.05, 9.9, 9.95, 1000]] + [list(after[min(i, len(after) - 1)]) + [1000] for i in range(382)])
    w = lambda *a: T.score_dip(mk(*a), P); up = (10, 11.6, 10.02, 11.5)
    assert w((10, 10.1, 9.95, 10), up, (11.5, 13.2, 11.4, 13)) == dict(what="hit the target", bought=10.01, sold=12.25, times=2.22) and w((10, 10.1, 9.95, 10), (9.5, 9.5, 8.9, 9.0)) == dict(what="stopped", bought=10.01, sold=9.0, times=-1.0)
    assert w((10, 10.1, 9.95, 10), up, (11, 11, 9.9, 9.95))["what"] == "half sold, the rest at the buy price" and w((10, 10.4, 9.95, 10.3))["what"] == "out at the end"
    A = mk((10, 10, 10, 10)); A[335:, :4] = [9.6, 9.9, 9.5, 9.6]; assert T.score_dip(A, P) == dict(what="no break", times=0.0); A[335:, :4] = [10.1, 10.3, 10.05, 10.2]; assert T.score_dip(A, P) == dict(what="broke, but no dip to buy", times=0.0)


def test_which_stocks_the_break_and_dip_was_tested_on():
    ok = lambda b=7.0, fund=False, **k: T.runner(bars(**k), bars(**k), fund, b); assert ok() == (True, [])
    for why, k in (("a fund", dict(fund=True)), ("up 50%", dict(close=5.5)), ("under $5 million", dict(v=5e5)), ("under $2", dict(b=1.9)), ("between $1 and $20", dict(close=25, high=26)), ("less than 10 days", dict(n=8))): assert any(why in w for w in ok(**k)[1]), why
    assert T.runner(bars()[-3:], bars()[-3:], False, 7.0)[0] is False


def test_how_far_they_got_the_day_after():
    dt = [("s", "U5"), ("d", "U10")] + [(k, "f8") for k in ("h", "l", "c", "v", "pc", "rawpc", "dv14", "n")] + [("etf", "?")]; row = lambda s, d, h, c, pc, v=2e6, dv=1e6, etf=False, n=50: (s, d, h, 1, c, v, pc, pc, dv, n, etf)
    T0 = np.array([row("A", "d1", 7, 6, 4), row("A", "d2", 9, 8, 6), row("A", "d3", 8.4, 8, 8), row("B", "d1", 5, 5, 4, v=9e5), row("B", "d2", 9, 5, 5), row("C", "d1", 5, 5, 4), row("C", "d3", 9, 5, 5), row("E", "d1", 5, 5, 4), row("E", "d2", 9, 5, 5, etf=True)], dtype=dt)
    A = ND.pairs(T0, dict(d1=0, d2=1, d3=2)); assert A.tolist() == [[1.5, 1.5], [pytest.approx(1.05), pytest.approx(8 / 6)]]                      # B traded too little, C skipped a day, E is a fund
    n, G = ND.read(ND.table(A)); assert n == {20: 2, 50: 1} and G[20][0] == 100 and G[20][5] == 100 and G[20][6] == 50 and G[20][51] == 0 and G[50][50] == 100 and len(G[20]) == 301
    assert ND.chance(G, 0.3, 0.055) == 75 and ND.chance(G, 0.6, 0.4) == 100 and ND.chance(G, 0.1, 0.4) is None and ND.read()[0] == {20: 17764, 50: 3830}


def test_the_page_shows_somebody_elses_plan_when_there_is_one(evening, tmp_path):
    f = str(tmp_path / "page"); os.makedirs(f); json.dump({NEXT: dict(AAAA=dict(plan={"whose": "Somebody", "break": 7.5, "hold": 7.0, "targets": [9.0, 11.0]}))}, open(f + "/notes.json", "w")); T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); j = json.load(open(f + "/night.json")); x = j["stocks"][0]
    assert x["plan"]["goals"] == [9.0, 11.0] and x["ok"] and j["record"]["n"] == 587 and [o[0] for o in x["odds"]] == ["Break", "Half", "Target", "Target"] and x["kind"] == 50 and x["days"] == 3830 and x["odds"][0][2] > x["odds"][1][2] > x["odds"][2][2] > x["odds"][3][2] > 0 and j["nights"][0]["plans"][0]["plan"]["whose"] == "Somebody"


# ---- the TradingView indicator. check.cjs next to it plays whole mornings through it, but needs two npm packages, so these tests read its text
PINE = open(os.path.join(BOT, "chart", "breakwater.pine")).read()


def test_the_evening_as_one_line_for_tradingview():
    three = [("AAAA", T.theirs(dict(HIS, targets=[13.0, 15.0, 17.0]))), ("BBBB", T.lines(7.25)), ("CCCC", T.theirs(dict(HIS, hold=1.8, before=None, targets=[3.0], **{"break": 2.0})))]
    line = T.pasted("2027-01-04", three); assert line == "1/4 AAAA 10.00 9.10 13.00 15.00 BBBB OVER 7.26 6.53 8.35 CCCC 2.00 1.80 3.00"      # at most two targets, and OVER for the plan that buys the break
    s = T.indicator(line); assert s.count('"%s"' % line) == 1 and "ABCD" not in s and s.replace(line, T.EXAMPLE.strip('"')) == PINE


def test_the_script_does_the_same_sums_as_the_page():
    """The formulas are taken from the script's own text and run on random plans."""
    import math, random
    f = lambda name: re.search(r"^%s = (.+)$" % re.escape(name), PINE, re.M)[1]; py = lambda e: eval("lambda brk, hold, stop, risk: " + e.replace("math.max", "max"), dict(math=math, max=max, cents=T.cents)); body = re.search(r"^cents\(float x\) => (.+)$", PINE, re.M)[1]; same = eval("lambda x: " + body, dict(math=math))
    assert f("stop").startswith("over ? hold : ") and f("half") == "not over and halfAt < goal1 ? halfAt : na"; most, stop, half, n = py(f("most")), py(f("stop").split(" : ", 1)[1]), py(f("halfAt")), py(f("shares")); R = random.Random(5); seen = 0
    for _ in range(3000):
        b = round(R.uniform(0.6, 19.9), 2); h = round(b * R.uniform(0.75, 0.99), 2); g = round(b * R.uniform(1.03, 1.8), 2)
        if not 0 < h - max(0.02, 0.01 * h) < h < b < g: continue
        p = T.theirs(dict(whose="x", hold=h, targets=[g], **{"break": b})); seen += p["half"] is not None; s = stop(b, h, None, 25); w = half(b, h, s, 25)
        assert same(1.02 * b) == T.cents(1.02 * b) and (s, most(b, h, s, 25), w if w < g else None) == (p["stop"], p["most"], p["half"]) and n(b, h, s, 25) == math.floor(25 / (p["buy"] - p["stop"]) + 1e-9)
    assert seen > 1000 and T.cents(9.145) == 9.15 and T.cents(3.335) == 3.34 and T.cents(1.005) == 1.01 and T.cents(1.014) == 1.01


def test_the_script_only_draws_and_keeps_the_page_s_hours():
    code = "\n".join(l for l in PINE.splitlines() if not l.startswith("//")); assert PINE.startswith("//@version=6\n") and "NO PROVEN EDGE" in PINE and "overlay = true" in code
    plans = open(os.path.join(BOT, "chart", "check.cjs")).read(); assert {w for l in re.findall(r"'([^'\n]*\d/\d[^'\n]*)'", plans) for w in re.findall(r"\b[A-Z]{4}\b", l)} <= {"ABCD", "EFGH", "TEST", "OVER", "MINE"}      # nobody's real picks in the examples
    for w in ("strategy", "alert", "request.", "import ", "http", "webhook"): assert w not in code
    assert set(re.findall(r"\b[A-Z]{3,5}\b", T.EXAMPLE)) == {"ABCD"} and "m >= 570 and m < 960" in code and set(re.findall(r"\bm [<>]=? (\d+)", code)) == {"570", "660", "930", "960"} and "at(15, 50)" in code and 330 + cal.close_minute(NEXT) - 10 == 710      # 9:30 to 16:00, buys until 11:00, out by 15:50


def test_the_page_hands_over_the_script_and_the_line(evening, tmp_path):
    f = str(tmp_path / "page"); T.night(f, ["AAAA"], utc(2026, 12, 29, 2, 0)); j = json.load(open(f + "/night.json")); assert j["line"] == "12/29 AAAA OVER 7.26 6.53 8.35" and j["pine"] == T.indicator(j["line"])
    t = open(f + "/index.html").read(); assert all(w in t for w in ('id="copypine"', 'id="copyline"', "navigator.clipboard.writeText", "https://www.tradingview.com/pine/")) and j["pine"].count("input.float(25,") == 1 and "replace('input.float(25,'" in t      # the risk picked on the page goes into the copied script
