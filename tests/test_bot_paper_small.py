"""The small-cap paper account: trades like the backtest, keeps to the risk rules, never books a day twice, and stops cleanly when something is wrong."""
import datetime, io, json, os, re, shutil, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, data_fetch as F, feed, flush as FL, judge, lab, paper_small as PS, run_round3 as R  # noqa: E402
from test_bot_coach import market  # noqa: E402
PS_LOAD = PS.load_config

D = "2026-12-29"; quiet = lambda *a: None


def built(d=D, prints=None):
    X = market(); return dict(day=d, X=X, daily={}, heat=(5, 0.7, 0.7), filed={s: None for s in X}, prints=prints, listed=6)


@pytest.fixture(scope="module")
def coaches():
    """A small coach trained on noise, one for each number of facts."""
    old = dict(C.FIT); C.FIT.update(max_iter=15); r = np.random.default_rng(0); out = {n: C.pack(C.learn(r.normal(size=(1500, n)).astype(np.float32), r.normal(0, 0.05, 1500), 50)) for n in (len(C.NAMES), len(C.NAMES) + 1, len(C.NAMES) + len(R.EXTRA))}; C.FIT.update(old); return out


@pytest.fixture(params=["k1", "k2", "k3", "k4", "k5", "k6"])
def cfg(request, tmp_path, monkeypatch, coaches):
    kind = request.param; np.savez(tmp_path / "coach.npz", **coaches[len(C.NAMES) + dict(k2=len(R.EXTRA), k6=1).get(kind, 0)])
    c = dict(account=25000, idea=kind, rule=["any", "all"] if kind == "k1" else [1.5, "any", 1.0] if kind == "k5" else [1.5, 1.0, "profit"] if kind == "k6" else "profit", exit="2R", need=-1.0, slip=0.01, coach=None if kind in ("k1", "k5") else str(tmp_path / "coach.npz")); (tmp_path / "c.json").write_text(json.dumps(c)); monkeypatch.setattr(PS, "load_config", lambda path=str(tmp_path / "c.json"), f=PS.load_config: f(path))
    monkeypatch.setattr(R, "W", {}); return c


def tape(X):
    """Prints that dip under the last low and come back in every minute that may hold a flush candle."""
    day = FL.Day(D, X); P = {}
    for i, j, low, e9 in day.candles(): a, b = min(low, e9), max(low, e9); P[(day.names[i], j)] = (np.array([0, 5000, 30000, 59000]), np.round([b + 0.03, a - 0.02, b + 0.02, b + 0.03], 4), np.array([100] * 4))
    return P


def at(day, h=17): return lambda: datetime.datetime.fromisoformat(day + "T%02d:00:00" % h).replace(tzinfo=feed.ET)


def test_a_day_is_booked_once_and_inside_the_limits(cfg, tmp_path):
    x = built(prints=tape(market())); tr = PS.run(str(tmp_path / "s"), lambda d: x, at(D), quiet); T, L, S = judge.read(str(tmp_path / "s")); b = S["books"]["small"]; assert len(T) >= 3 and S["last_day"] == D and T[0]["mode"] == "live"
    assert b["equity"] == pytest.approx(25000 + sum(t["pnl"] for t in T), abs=0.02) and {t["side"] for t in T} == {"short" if cfg["idea"] == "k4" else "long"}
    for t in T: assert abs(t["entry"] - t["stop"]) * t["shares"] <= 0.005 * 25000 + 1e-4 * t["shares"] and t["shares"] * t["entry"] <= 0.4 * 25000 * 1.001 and t["exit_time"] <= "15:55" and t["why_in"] and t["why_out"] and t["costs"] >= 0
    assert all(sum(u["shares"] * u["entry"] for u in T if u["entry_time"] <= t["entry_time"] < u["exit_time"]) <= 25000 * 1.001 for t in T)                                        # never more than the account
    PS.run(str(tmp_path / "s"), lambda d: pytest.fail("asked again"), at(D), quiet); assert len(judge.read(str(tmp_path / "s"))[0]) == len(T)
    assert any(l["what"] == "day done" for l in L) and any(l["what"] == "day" for l in L) and "small" in judge.status(str(tmp_path / "s"))


def test_the_trades_are_the_backtests_trades(cfg, tmp_path):
    x = built(prints=tape(market())); PS.run(str(tmp_path / "s"), lambda d: x, at(D), quiet); T = judge.read(str(tmp_path / "s"))[0]; P = PS.coach(cfg); day = PS.prepare(D, x); _, B = PS.signals(cfg, D, day, P)
    assert [(t["symbol"], t["entry_time"]) for t in T] == [(t["s"], PS.hm(t["k"])) for t in sorted(B, key=lambda t: t["k"])]
    for t, b in zip(T, sorted(B, key=lambda t: t["k"])):                                                       # the same result on every dollar, and never a bigger trade: whole shares, and less after a loss earlier that day
        assert t["pnl"] / (t["shares"] * t["entry"]) == pytest.approx(b["r"] / b["w"], abs=2e-4) and 0.94 < t["shares"] / (b["w"] * 25000 / b["e"]) <= 1 + 1e-9


def test_the_risk_is_never_above_half_a_percent_of_what_is_left(tmp_path):
    """$25,000, shorts at $10.00 with the stop at $11.01 (the size was worked out for $11.00). 0.5% of 25,000 is $125, so 123 shares and not 125. The first one loses about $1,000 by 10:00. The next one is worked out on what's left, the last one opened after a win isn't made bigger."""
    c = PS.load_config(); tr = PS.paper.Trader(str(tmp_path), c, "practice", lambda *a: None); t = lambda s, k, x, r: dict(s=s, k=k, x=x, w=0.05, e=10.0, stop=11.01, px=10.0, r=r, side=-1, stopped=False, why="", why_in="w")
    PS.book_day(tr, D, None, [], [t("A", 330, 360, -0.0406504), t("B", 345, 375, 0.0), t("C", 360, 370, 0.1), t("D", 380, 390, 0.0)]); T = judge.read(str(tmp_path))[0]; assert [(x["symbol"], x["shares"]) for x in T] == [("A", 123), ("B", 123), ("C", 118), ("D", 123)]
    assert T[0]["pnl"] == pytest.approx(-1000, abs=0.5) and all(r <= 0.5 for r in judge.risks(T)) and judge.risks(T)[2] == pytest.approx(100 * 118 * 1.01 / 24000, abs=1e-4)


def test_a_power_cut_while_booking_never_books_a_trade_twice(cfg, tmp_path, monkeypatch):
    """The plug is pulled after the trades are written and before the day is marked as done. The next run ends with the same books as a run without trouble."""
    x = built(prints=tape(market())); good, cut = str(tmp_path / "good"), str(tmp_path / "cut"); PS.run(good, lambda _: x, at(D), quiet); real, left = PS.paper.Trader.save, []
    def save(tr):
        if tr.st["last_day"] == D: left.append(1); raise KeyboardInterrupt
        real(tr)
    monkeypatch.setattr(PS.paper.Trader, "save", save); pytest.raises(KeyboardInterrupt, PS.run, cut, lambda _: x, at(D), quiet); monkeypatch.setattr(PS.paper.Trader, "save", real); read = lambda d, f: open(os.path.join(d, f)).read()
    assert left and read(cut, "trades.csv") == read(good, "trades.csv")                                     # the trades are there, the day isn't marked as done
    with open(os.path.join(cut, "trades.csv"), "a") as f: f.write("small-half-a-line,sma")
    PS.run(cut, lambda _: x, at(D), quiet); assert all(read(cut, f) == read(good, f) for f in ("trades.csv", "equity.csv")) and json.loads(read(cut, "state.json"))["books"] == json.loads(read(good, "state.json"))["books"]


def test_two_kinds_of_trouble(cfg, tmp_path):
    n = []; PS.run(str(tmp_path / "s"), lambda d: n.append(d) or 1 / 0, at(D), quiet); T, L, S = judge.read(str(tmp_path / "s")); assert len(n) == 3 and not T and sum(l["what"] == "error" for l in L) == 3 and (S is None or S["last_day"] is None)
    (tmp_path / "s" / "KILL").write_text("on"); PS.run(str(tmp_path / "s"), lambda d: pytest.fail("traded while stopped"), at(D), quiet)


def test_every_evening_is_written_down_for_the_next_days(tmp_path, monkeypatch):
    """The first run starts from the test's last days. After that each evening's own numbers are kept with the books, ten at most, also after a restart."""
    import newday
    got = []; monkeypatch.setattr(newday, "build", lambda d, **k: got.append((d, dict(k["known"]))) or dict(built(d), own=[5, 0.8])); s = str(tmp_path / "s"); first = json.load(open(PS.EVENINGS)); assert max(first) < D and len(first) == 10 and all(n > 0 and 0 < h <= 1 for n, h in first.values())
    PS.run(s, None, at(D), quiet); PS.run(s, None, at("2026-12-31"), quiet); assert [d for d, _ in got] == [D, "2026-12-30", "2026-12-31"] and got[0][1] == first and got[1][1] == {**first, D: [5, 0.8]} and got[2][1]["2026-12-30"] == [5, 0.8]
    kept = json.load(open(s + "/state.json"))["evenings"]; assert len(kept) == 10 and max(kept) == "2026-12-31" and min(kept) == sorted(first)[3]


def test_which_days_are_due():
    now = at("2026-12-29"); assert PS.due(None, now()) == ["2026-12-29"] and PS.due("2026-12-23", now()) == ["2026-12-24", "2026-12-28", "2026-12-29"] and PS.due("2026-12-23", at("2026-12-29", 15)()) == ["2026-12-24", "2026-12-28"] and PS.due("2026-12-29", now()) == []


def test_there_is_no_way_to_place_an_order():
    src = "".join(open(os.path.join(ROOT, "research", "bot", f)).read() for f in ("paper_small.py", "newday.py", "filings.py", "coach.py", "flush.py")); assert not any(w in src for w in ("paper-api", "/v2/orders", "api.alpaca", "submit_order"))


def test_the_dashboard_shows_the_small_cap_account(cfg, tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "research", "bot", "dashboard")); import data as DD, serve  # noqa: E401
    x = built(prints=tape(market())); d = str(tmp_path / "s"); PS.run(d, lambda _: x, at(D), quiet); c = dict(PS.load_config(), text="Buys something."); now = at(D, 18)().timestamp(); s = DD.state(d, c, now=now); T = judge.read(d)[0]
    assert s["kind"] == "small" and s["status"]["code"] == "done" and s["rule"]["text"] == "Buys something." and not s["positions"] and s["waiting"] is None and len(s["closed"]) == len(T) and s["account"]["value"] == pytest.approx(25000 + sum(t["pnl"] for t in T), abs=0.02)
    assert DD.state(d, c, now=at("2026-12-31", 18)().timestamp())["status"]["label"] == "2 days to book" and set(s["symbols"]) <= {t["symbol"] for t in T}; json.dumps(s, allow_nan=False)
    e = DD.equity(d, c, "small", "1D"); assert len(e["points"]) >= 2 and e["points"][-1]["value"] == pytest.approx(s["account"]["value"], abs=0.02) and [p["time"] for p in e["points"]] == sorted(p["time"] for p in e["points"])
    src = serve.Source(str(tmp_path / "none"), dict(books=[], account=25000), small=[(d, c)]); name, folder, conf, mkt = src.now(); assert name == "bot" and folder == d
    for tf in ("1m", "5m", "15m"):
        h = DD.small_chart(d, mkt, T[0]["symbol"], tf, T[0]["id"] + "-in"); b = {q["time"] for q in h["bars"]}; assert h["day"] == D and {T[0]["id"] + "-in", T[0]["id"] + "-out"} <= {m["id"] for m in h["marks"]} and all(m["time"] in b for m in h["marks"]) and [q["time"] for q in h["bars"]] == sorted(b); json.dumps(h, allow_nan=False)
    q = DD.small_stock(d, mkt, T[0]["symbol"]); json.dumps(q, allow_nan=False); assert q["low"] <= q["price"] <= q["high"] and q["day"] == D and not q["live"]
    with pytest.raises(LookupError): DD.small_chart(d, mkt, "ZZZ", "5m")
    (tmp_path / "s" / "PAUSE").write_text("on"); assert DD.state(d, c, now=now)["status"]["code"] == "paused"


def test_the_flush_rule_asks_for_the_trades_and_the_others_dont(cfg, tmp_path, monkeypatch):
    import newday
    asked = []; x = built(prints=tape(market())); monkeypatch.setattr(newday, "build", lambda d, universe=None, ciks=None, tape=False, **k: asked.append(tape) or x); PS.run(str(tmp_path / "s"), None, at(D), quiet)
    assert asked == [PS.load_config()["idea"] in ("k1", "k2")]


def test_a_stock_that_cant_be_borrowed_is_left_out_and_the_log_says_so(tmp_path, monkeypatch, coaches):
    np.savez(tmp_path / "coach.npz", **coaches[len(C.NAMES)]); c = dict(account=25000, idea="k4", rule="top 2%", exit="none", need=-1.0, slip=0.0, last=420, borrow_check=True, coach=str(tmp_path / "coach.npz"), sides="short"); (tmp_path / "c.json").write_text(json.dumps(c))
    monkeypatch.setattr(PS, "load_config", lambda path=str(tmp_path / "c.json"), f=PS.load_config: f(path)); monkeypatch.setattr(R, "W", {}); go = lambda n, **k: (PS.run(str(tmp_path / n), lambda d: dict(built(), **k), at(D), quiet), judge.read(str(tmp_path / n)))[1]
    T, L, _ = go("all", threshold=set(), yesterday={}); assert T and all(t["entry_time"] < "11:00" for t in T); names = sorted({t["symbol"] for t in T}); a, b = names[0], names[-1]; assert a != b
    T, L, _ = go("less", threshold={a}, yesterday={b: (0.8, 1.0)}); assert not {a, b} & {t["symbol"] for t in T}; why = [l["msg"] for l in L if l["what"] == "no trade"]; assert any(w.startswith(a) and "threshold" in w for w in why) and any(w.startswith(b) and "restriction" in w for w in why)


def test_the_copy_for_a_phone_holds_the_books_and_nothing_else(cfg, tmp_path, monkeypatch):
    """share_page.py: the live account and the final test side by side, the test marked as a practice run, no paths and no way to press a button."""
    sys.path.insert(0, os.path.join(ROOT, "research", "bot", "dashboard")); import share_page as SP  # noqa: E401
    x = built(prints=tape(market())); a, b, page = (str(tmp_path / n) for n in ("live", "final", "page")); PS.run(a, lambda _: x, at(D), quiet); PS.run(b, lambda _: x, at(D), quiet, mode="practice"); T = judge.read(a)[0]; SP.main(page, a, b)
    A = json.load(open(os.path.join(page, "copy", "accounts.json"))); live, test = A["Short bot 1"], A[SP.TEST]; assert [q["name"] for q in live["state"]["books"]] == ["Short bot 1", SP.TEST] and (live["state"]["source"], test["state"]["source"]) == ("bot", "replay")
    for s in (live["state"], test["state"]): assert s["controls"]["allowed"] is False and len(s["closed"]) == len(T) and s["status"]["reason"]
    for t in T: x = json.load(open(os.path.join(page, "copy", live["days"][t["id"]] + ".json"))); assert x["stock"]["symbol"] == t["symbol"] and {t["id"] + "-in", t["id"] + "-out"} <= {m["id"] for m in x["chart"]["1m"]["marks"]}
    h = open(os.path.join(page, "index.html")).read(); assert h.index("copy.js") < h.index('type="module"') and "read-only" in open(os.path.join(page, "copy.js")).read()
    for f in os.listdir(os.path.join(page, "copy")): s = open(os.path.join(page, "copy", f)).read(); assert str(tmp_path) not in s and "NaN" not in s, f
    shutil.rmtree(os.path.join(a, "charts")); shutil.rmtree(os.path.join(a, "days"), ignore_errors=True); more = str(tmp_path / "more"); SP.main(more, a, os.path.join(page, "copy", "accounts.json")); B = json.load(open(os.path.join(more, "copy", "accounts.json")))      # another day, on a computer without the old candles
    assert B[SP.TEST] == test and B["Short bot 1"]["days"] == live["days"] and os.listdir(os.path.join(more, "copy")) == ["accounts.json"]


def test_the_days_log_only_speaks_of_moments_it_could_trade(tmp_path, monkeypatch, coaches):
    np.savez(tmp_path / "coach.npz", **coaches[len(C.NAMES)]); c = dict(account=25000, idea="k4", rule="top 2%", exit="none", need=9.0, slip=0.0, coach=str(tmp_path / "coach.npz"), sides="short"); monkeypatch.setattr(R, "W", {})
    def line(last):
        (tmp_path / "c.json").write_text(json.dumps(dict(c, last=last))); monkeypatch.setattr(PS, "load_config", lambda path=str(tmp_path / "c.json"), f=PS_LOAD: f(path)); d = str(tmp_path / str(last)); PS.run(d, lambda _: built(), at(D), quiet); return [l["msg"] for l in judge.read(d)[1] if l["what"] == "day"][0]
    for last in (400, 420): m = re.fullmatch(r"\d+ stocks up 30%\+, (\d+) moments looked at, best score \S+% \(\S+ at (\d\d:\d\d)\), needs \+900.00%", line(last)); assert m and PS.hm(330) <= m[2] < PS.hm(last)
    assert line(330) == "no stock was up 30% on 500,000+ shares before 09:30"


def test_the_two_keys_can_come_from_the_terminal_or_from_a_file(tmp_path, monkeypatch):
    """README.md says to set them in the terminal: the small-cap account's downloads once read only the file."""
    seen = []; monkeypatch.setattr(F.urllib.request, "urlopen", lambda r, timeout=0: seen.append({k.lower(): v for k, v in r.header_items()}) or io.BytesIO(b"{}")); [monkeypatch.delenv(k, raising=False) for k in ("ALPACA_HDR", "APCA_API_KEY_ID", "APCA_API_SECRET_KEY")]
    with pytest.raises(feed.FeedError): F.get("/x")
    monkeypatch.setenv("APCA_API_KEY_ID", "a"); monkeypatch.setenv("APCA_API_SECRET_KEY", "b"); F.get("/x"); monkeypatch.delenv("APCA_API_KEY_ID"); (tmp_path / "h").write_text("APCA-API-KEY-ID: c\nAPCA-API-SECRET-KEY: d\n"); monkeypatch.setenv("ALPACA_HDR", str(tmp_path / "h")); F.get("/x")
    assert [(s["apca-api-key-id"], s["apca-api-secret-key"]) for s in seen] == [("a", "b"), ("c", "d")]


def test_the_books_alone_are_enough_for_the_charts(cfg, tmp_path):
    """days/ is too big to commit, so the charts of traded stocks must work without it."""
    import shutil
    sys.path.insert(0, os.path.join(ROOT, "research", "bot", "dashboard")); import data as DD  # noqa: E401
    x = built(prints=tape(market())); d = str(tmp_path / "s"); PS.run(d, lambda _: x, at(D), quiet); T = judge.read(d)[0]; assert T and PS.BOOKS.endswith(os.path.join("books", "small")); names = sorted({t["symbol"] for t in T})
    look = lambda: [(DD.small_chart(d, m, s, "5m"), DD.small_stock(d, m, s)) for m in (DD.SavedDays(d),) for s in names]; full = look(); shutil.rmtree(os.path.join(d, "days")); small = look()
    def same(a, b, at=""):
        if isinstance(a, dict): assert a.keys() == b.keys(); [same(a[k], b[k], at + "/" + k) for k in a]
        elif isinstance(a, (list, tuple)): assert len(a) == len(b); [same(x, y, at + "/%d" % n) for n, (x, y) in enumerate(zip(a, b))]
        elif isinstance(a, (str, bool, type(None))): assert a == b, at
        else: assert a == pytest.approx(b, abs=3e-3, rel=1e-3 if "volume" in at else 1e-4), at
    same(full, small); assert os.path.getsize(os.path.join(d, "charts", D + ".json")) < 60000 * len(names); shutil.rmtree(os.path.join(d, "charts")); pytest.raises(LookupError, look)
