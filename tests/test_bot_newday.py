"""The builder for a new paper-trading day gives the same rows and facts as the test data, and refuses days that aren't complete."""
import datetime, json, os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, data_fetch as F, flush as FL, market_calendar as cal, newday as N  # noqa: E402

DAY = "2024-03-05"; PAST = cal.previous_sessions(DAY, 280)


def world(monkeypatch, last_day=True):
    """Six made-up stocks: RUN is up 60% today, FADE was up 45% before the open only, HOT ran three sessions ago, FUND is a fund, SPLT split 1 for 10 five sessions ago."""
    days = PAST + [DAY]; r = np.random.default_rng(5); base = dict(RUN=4.0, FADE=5.0, HOT=6.0, CALM=9.0, FUND=8.0, SPLT=2.0); raw, adj = {}, {}
    for s, p in base.items():
        c = p * np.exp(np.cumsum(r.normal(0, 0.01, len(days)))); L = [[d, x, x * 1.02, x * 0.98, x, 1e6, x] for d, x in zip(days, c)]
        if s == "RUN": L[-1][1:6] = [c[-2] * 1.4, c[-2] * 1.7, c[-2] * 1.3, c[-2] * 1.6, 3e7]
        if s == "FADE": L[-1][1:6] = [c[-2] * 1.1, c[-2] * 1.15, c[-2] * 0.9, c[-2] * 0.95, 9e6]
        if s == "HOT": L[-4][1:6] = [c[-5] * 1.4, c[-5] * 2.0, c[-5] * 1.3, c[-5] * 1.5, 5e7]
        adj[s] = [tuple(x) for x in L]; raw[s] = [tuple(x) if s != "SPLT" or i >= len(L) - 5 else tuple([x[0]] + [v / 10 for v in x[1:5]] + [x[5] * 10, x[6]]) for i, x in enumerate(L)]
        if not last_day: raw[s].pop(); adj[s].pop()
    def bars(syms, tf, start, end, adj_=None, **k):
        a = k.get("adj", "raw"); out = {}
        for s in syms:
            if tf == "1Day": out[s] = [dict(t=x[0] + "T05:00:00Z", o=x[1], h=x[2], l=x[3], c=x[4], v=x[5]) for x in (raw if a == "raw" else adj)[s] if start <= x[0] <= end]
            else:
                pc = raw[s][-2][4]; up = {"RUN": 1.5, "FADE": 1.45}.get(s, 1.0); T0 = datetime.datetime(2024, 3, 5, 9, 0); step = 30 if tf == "30Min" else 1
                out[s] = [dict(t=(T0 + datetime.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ"), o=pc * up, h=pc * up, l=pc * up, c=pc * up, v=2e4 * step) for m in range(0, 330, step)]
        return out
    monkeypatch.setattr(F, "bars", bars); monkeypatch.setattr(N.FI, "company", lambda c: dict(sic=2834, place="", first="2015-01-01", T=np.zeros(0, np.int64), K=np.zeros(0, np.int8))); table = dict(CY2023Q4I=[(1, "2023-11-01", 7e6)], CY2024Q1I=[(1, "2024-03-01", 9e6)]); monkeypatch.setattr(N.SH, "web", lambda u: json.dumps(dict(data=[dict(cik=c, end=e, val=v) for c, e, v in table.get(u.split("/")[-1][:-5], []) + [(k, "2023-11-15", 1) for k in range(100, 1200)]])).encode())
    return raw, adj


def test_the_paper_account_knows_the_same_companies_as_the_test(tmp_path):
    """The test found 7 in 10 companies. If the live bot looked up the rest, its model would see facts it never had in the test and trade differently, as on August 18, 2026."""
    p = tmp_path / "c.csv"; p.write_text("ticker,company\nOLD,11\nLOST,\n"); got = N.companies({"OLD": 99, "LOST": 22, "NEWCO": 33}, str(p)); assert got == {"OLD": 11, "NEWCO": 33}
    rows = [ln.split(",") for ln in open(N.SH.COMPANIES).read().split()]; assert rows[0] == ["ticker", "company"] and len(rows) > 5000 and len({r[0] for r in rows}) == len(rows) and 0.5 < sum(r[1] != "" for r in rows[1:]) / len(rows) < 0.9


def test_a_new_day_is_built_like_the_test_data(monkeypatch):
    raw, adj = world(monkeypatch); U = {s: s == "FUND" for s in raw}; x = N.build(DAY, U, dict(RUN=1, FADE=2)); assert set(x["X"]) == {"RUN", "FADE"}               # the faded one is there, the fund and the calm ones aren't
    want = F.rows_of("RUN", raw["RUN"], adj["RUN"], False, 1)[-1]; assert tuple(x["X"]["RUN"]["row"])[2:14] == pytest.approx(want[2:14])
    assert x["daily"]["RUN"][:8] == pytest.approx(F.chart(adj["RUN"], DAY, 1.0)) and x["daily"]["RUN"][8] == 7e6 and x["daily"]["RUN"][9] == 0 and x["filed"]["RUN"]["sic"] == 2834                    # the filing from four days ago isn't public for sure yet
    h = F.held(np.array([F.rows_of("HOT", raw["HOT"], adj["HOT"], False, 1)[-4]], dtype=F.ROW)); assert x["heat"][0] == 0 and x["heat"][2] == pytest.approx(h[1])   # nothing ran yesterday, one did this week
    day = FL.Day(DAY, x["X"]); assert day.n == 2 and day.q.any() and C.facts(day, x["daily"], x["heat"]).shape == (2, 720, len(C.NAMES))


def test_a_stock_that_vanished_still_counts_among_yesterdays_gainers(monkeypatch):
    """ORIS ran on June 23, 2026 and was gone the next day, so the live bot didn't see it among the day before's gainers and the test did. What the bot wrote down on the evening itself now counts, if it has more gainers than today's list still shows for that day. A day it didn't write down is worked out as before, and today's own numbers never come from the notes."""
    raw, _ = world(monkeypatch); U = {s: s == "FUND" for s in raw}; x = N.build(DAY, U, {}); assert x["heat"][0] == 0 and x["own"][0] == 1 and 0.5 < x["own"][1] < 1; hot = x["heat"][2]
    y = N.build(DAY, U, {}, known={PAST[-1]: [2, 0.5], PAST[-2]: [0, None], DAY: [99, 0.1], "2019-01-02": [7, 0.2]}); assert y["heat"][:2] == (2, 0.5) and y["heat"][2] == pytest.approx((hot + 0.5) / 2) and y["own"] == x["own"]
    z = N.build(DAY, U, {}, known={PAST[-3]: [4, 0.9]}); assert z["heat"][0] == 0 and z["heat"][2] == pytest.approx(0.9); assert N.build(DAY, U, {}, known={PAST[-3]: [1, 0.9]})["heat"][2] == hot


def test_on_the_day_itself_a_request_ends_16_minutes_ago(monkeypatch):
    """The first paper session, December 28, 2026 at 4:20 PM New York time, was refused: a request up to "today" reaches into the last 15 minutes, which the free plan doesn't sell."""
    at = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone.utc); assert N.until("2026-12-28", at(2026, 12, 28, 21, 20, 6)) == "2026-12-28T21:04:06Z" and N.until("2026-12-24", at(2026, 12, 28, 21, 20)) == "2026-12-24"
    assert N.until("2026-12-28", at(2026, 12, 29, 5, 10)) == "2026-12-29T04:54:00Z" and N.until("2026-12-28", at(2026, 12, 29, 5, 17)) == "2026-12-28"          # just after midnight in New York it's still too close
    today = datetime.datetime.now(F.ET).date().isoformat(); ends = []; monkeypatch.setattr(F, "bars", lambda s, tf, a, b, **k: ends.append(b) or {}); N.daily(["AAA"], "2026-01-02", today, "raw"); N.daily(["AAA"], "2026-01-02", "2026-02-02", "raw"); assert len(ends) == 2 and ends[0].endswith("Z") and ends[1] == "2026-02-02"


def test_a_broken_table_of_shares_is_refused(monkeypatch):
    monkeypatch.setattr(N.SH, "web", lambda u: None if "2023Q3" in u else b'{"data": []}')
    with pytest.raises(RuntimeError, match="look wrong"): N.covers(DAY)


def test_a_missing_list_of_hard_to_borrow_stocks_stops_the_day(monkeypatch):
    """Without the list every stock would look easy to borrow."""
    world(monkeypatch); U = {s: s == "FUND" for s in ("RUN", "FADE", "HOT", "CALM", "FUND", "SPLT")}; asked = []
    monkeypatch.setattr(N.regsho, "evening", lambda d: asked.append(d) or {"RUN"}); assert N.build(DAY, U, {}, shorts=True)["threshold"] == {"RUN"} and asked == [PAST[-1]]
    monkeypatch.setattr(N.regsho, "evening", lambda d: None); pytest.raises(RuntimeError, N.build, DAY, U, {}, shorts=True); assert N.build(DAY, U, {})["threshold"] == set()


def test_an_unfinished_day_is_refused(monkeypatch):
    raw, adj = world(monkeypatch, last_day=False)
    with pytest.raises(RuntimeError, match="isn't complete"): N.build(DAY, {s: False for s in raw}, {})


def test_split_adjusted_history_is_in_todays_money(monkeypatch):
    raw, adj = world(monkeypatch); r = F.rows_of("SPLT", raw["SPLT"], adj["SPLT"], False, 1)[-3]; assert r[8] == pytest.approx(r[7]) and r[8] == pytest.approx(raw["SPLT"][-4][4])
    r = F.rows_of("SPLT", raw["SPLT"], adj["SPLT"], False, 1)[-5]; assert r[7] == pytest.approx(raw["SPLT"][-6][4]) and r[8] == pytest.approx(10 * r[7])                    # the day of the split: yesterday's close in new shares


def test_the_exchange_list():
    head = "Nasdaq Traded|Symbol|Security Name|Listing Exchange|Market Category|ETF|Round Lot Size|Test Issue|Financial Status|CQS Symbol|NASDAQ Symbol|NextShares\n"
    row = lambda s, n, e="N", t="N": "Y|%s|%s|Q| |%s|100|%s||%s|%s|N\n" % (s, n, e, t, s, s)
    body = "".join(row("A" + "".join(chr(65 + (k // 26 ** p) % 26) for p in range(3)), "Some Company Common Stock") for k in range(6000)); T = N.tickers(head + body + row("QQQ", "Invesco QQQ Trust", "Y") + row("ZTEST", "Test", t="Y") + row("BRK.B", "Berkshire") + row("SOXL", "Direxion Daily Semiconductor Bull 3X"))
    assert T["QQQ"] and T["SOXL"] and "ZTEST" not in T and "BRK.B" not in T and not T["AAAA"]
    with pytest.raises(RuntimeError, match="looks wrong"): N.tickers(head + row("AAA", "x"))
