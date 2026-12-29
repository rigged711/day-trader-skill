"""Round 7's two paper accounts next to F1's: each keeps its own books and rule, all three trade the same data, a buy counts only when the exchange tape shows it, and F1's frozen rule hasn't changed."""
import json, os, pickle, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); BOT = os.path.join(ROOT, "research", "bot"); sys.path.insert(0, BOT)
import coach as C, fails, freeze as FZ, judge, lab, late_reports as LR, newday, paper_small as PS, run_round3 as R, run_round7 as Z, signs as SG  # noqa: E402
from test_bot_coach import market  # noqa: E402
from test_bot_paper_small import at, quiet  # noqa: E402

D = "2026-12-29"; N = len(C.NAMES) + len(SG.NAMES)


def built(d=D, made=("shorts", "signs"), **k):
    X = market(); return dict(dict(day=d, X=X, daily={}, heat=(5, 0.7, 0.7), filed={s: None for s in X}, prints=None, listed=6, threshold=set(), yesterday={}, own=[5, 0.7], past={s: (3.0, 0.8, 12.0, 0.4) for s in X}, fails={s: None for s in X}, made={x: x in made for x in ("tape", "shorts", "signs")}), **k)


@pytest.fixture(scope="module")
def small_coaches():
    old = dict(C.FIT); C.FIT.update(max_iter=15); r = np.random.default_rng(0); out = {n: C.pack(C.learn(r.normal(size=(1500, n)).astype(np.float32), r.normal(0, 0.05, 1500), 50)) for n in (len(C.NAMES), N, N + 1)}; C.FIT.update(old); return out


@pytest.fixture
def three(tmp_path, monkeypatch, small_coaches):
    """Three made-up rules that take every moment they're offered, in a folder of their own."""
    base = dict(account=25000, need=-1.0, slip=0.0, text="t"); rules = dict(small=dict(base, idea="k4", rule="top 2%", exit="2R", last=420, borrow_check=True, sides="short"), signs=dict(base, book="signs", idea="m4", rule="top 2%", exit="2R", unit="risk", first=260, last=420, borrow_check=True, sides="short"),
                                                                               bids=dict(base, book="bids", idea="m5", rule=[2.5, 1.0, "top 2%"], exit="", unit="risk", tape=True, sides="long"))
    for n, c in rules.items():
        np.savez(tmp_path / ("paper_%s_coach.npz" % n), **small_coaches[len(C.NAMES) if n == "small" else N + (n == "bids")]); (tmp_path / ("paper_%s.json" % n)).write_text(json.dumps(dict(c, coach=str(tmp_path / ("paper_%s_coach.npz" % n)))))
    monkeypatch.setattr(PS, "HERE", str(tmp_path)); monkeypatch.setattr(R, "W", {}); monkeypatch.setattr(Z, "W", {}); monkeypatch.setattr(PS, "due", lambda last, now, f=PS.due: f(last, at(D)())); monkeypatch.setattr(LR, "tape", falling); return rules


def falling(s, d, j0, j1, pages=8, asof=None):
    """A tape that falls through every bid two seconds into the minute and comes all the way back a minute later."""
    assert asof == d; return np.array([(0.5, 1e4, 100, 1), (2.0, 0.01, 500, 1), (61.0, 1e5, 100, 1)])


def test_the_three_accounts_trade_the_same_day_and_keep_their_own_books(three, monkeypatch, capsys):
    asked = []; monkeypatch.setattr(newday, "build", lambda d, **k: asked.append((d, k)) or built(d)); PS.main(["run"]); b = {n: judge.read(PS.files(n)["books"]) for n in PS.ACCOUNTS}
    assert len(asked) == 1 and asked[0][1]["signs"] and asked[0][1]["shorts"]                                                       # fetched once, by the account that needs the most
    for n, (T, L, S) in b.items(): assert T and {t["book"] for t in T} == {n} and all(t["id"].startswith(n + "-" + D) for t in T) and list(S["books"]) == [n] and S["last_day"] == D and S["books"][n]["equity"] == pytest.approx(25000 + sum(t["pnl"] for t in T), abs=0.02)
    assert {t["side"] for t in b["signs"][0]} == {t["side"] for t in b["small"][0]} == {"short"} and {t["side"] for t in b["bids"][0]} == {"long"} and min(t["entry_time"] for t in b["small"][0]) >= "09:30" and "08:20" <= min(t["entry_time"] for t in b["signs"][0]) and max(t["entry_time"] for t in b["signs"][0]) < "11:00"
    for n, (T, _, _) in b.items():
        for t in T: assert abs(t["entry"] - t["stop"]) * t["shares"] <= 0.005 * 25000 + 1e-4 * t["shares"] and t["exit_time"] <= "15:55" and t["why_in"] and t["why_out"]
    assert "times the risk after costs" in b["signs"][0][0]["why_in"] and "times the risk" in b["bids"][0][0]["why_in"] and "%" in b["small"][0][0]["why_in"].split("after costs")[0]
    PS.main(["run"]); assert len(asked) == 1 and all(len(judge.read(PS.files(n)["books"])[0]) == len(b[n][0]) for n in PS.ACCOUNTS)                                       # nothing twice
    capsys.readouterr(); PS.main(["status"]); out = capsys.readouterr().out; assert all(" %s " % n in out for n in PS.ACCOUNTS) and out.count("Books in ") == 3


def test_f1_never_takes_a_day_that_was_fetched_without_the_borrow_list(three, tmp_path, monkeypatch):
    """A day fetched without it has an empty list, which would read as "everything can be borrowed"."""
    f = tmp_path / "other"; os.makedirs(f / "days"); save = lambda x: pickle.dump(x, open(f / "days" / (D + ".pkl"), "wb")); asks = dict(tape=False, shorts=True, signs=False); assert PS.stored(D, asks, [str(f)]) is None
    save(built(made=("signs",))); assert PS.stored(D, asks, [str(f)]) is None; x = built(); x.pop("made"); save(x); assert PS.stored(D, asks, [str(f)]) is None; save(built(made=("shorts",))); assert PS.stored(D, asks, [str(f)])["day"] == D and PS.stored(D, dict(asks, signs=True), [str(f)]) is None


def test_when_the_signs_cant_be_fetched_f1_still_trades(three, monkeypatch):
    def build(d, signs=False, **k):
        if signs: raise RuntimeError("the SEC's list of failed deliveries looks wrong")
        return built(d, made=("shorts",))
    monkeypatch.setattr(newday, "build", build); PS.main(["run"]); S = {n: judge.read(PS.files(n)["books"]) for n in PS.ACCOUNTS}; assert S["small"][2]["last_day"] == D and S["small"][0] and not S["signs"][0] and S["signs"][2]["last_day"] is None and any("looks wrong" in x["msg"] for x in S["signs"][1])


def test_new_books_start_with_the_next_session(three, tmp_path, monkeypatch, capsys):
    PS.main(["open", "--after", "2026-12-28"]); assert capsys.readouterr().out.count("opened with $25,000") == 3; days = []; monkeypatch.setattr(newday, "build", lambda d, **k: days.append(d) or built(d)); PS.main(["run", "--account", "signs"]); assert days == [D]
    PS.main(["open", "--account", "signs", "--after", "2026-12-29"]); assert "nothing changed" in capsys.readouterr().out and judge.read(PS.files("signs")["books"])[2]["last_day"] == D
    with pytest.raises(SystemExit): PS.open_books(str(tmp_path / "x"), PS.load_config(PS.files("signs")["config"]), "2026-12-27")            # a Sunday
    PS.main(["kill"]); assert all(os.path.exists(os.path.join(PS.files(n)["books"], "KILL")) for n in PS.ACCOUNTS); PS.main(["resume"]); assert not any(os.path.exists(os.path.join(PS.files(n)["books"], "KILL")) for n in PS.ACCOUNTS)


def test_an_account_without_a_day_says_when_it_starts(three, monkeypatch):
    sys.path.insert(0, os.path.join(BOT, "dashboard")); import data as DA  # noqa: E401
    PS.main(["open", "--after", "2026-12-31"]); d, c = DA.small_accounts()[0]; s = DA.state(d, c, now=at("2026-12-31")().timestamp()); assert s["status"]["label"] == "Ready" and "first day is January 4." in s["status"]["reason"] and s["data_day"] is None and s["account"]["value"] == 25000        # New Year's Day and a weekend in between


def test_the_words_of_a_trade_name_his_signs():
    X = np.zeros(N); X[C.NAMES.index("up")] = np.log(1.5); put = lambda k, v: X.__setitem__(len(C.NAMES) + SG.NAMES.index(k), v); say = lambda: PS.words({}, None, 0, 0, X); assert "VWAP by 0%" in say() and "turned" not in say()
    put("vwap_rejections", 1); put("m5_lower_highs", 3); put("tails", 2); put("pauses", 1); s = say(); assert s.endswith("turned away at VWAP once, 3 lower highs in a row on the 5-minute chart, 2 topping tails, paused once")
    assert PS.worth(dict(unit="risk"), 0.25) == "+1.50 times the risk" and PS.worth({}, 0.051) == "+5.1%" and PS.words({}, None, 0, 0, X[:len(C.NAMES)]).startswith("up 50% on the day")


# ---- M5 on the tape
def one_stock(monkeypatch, rows):
    """A day of bids in one stock: rows of (minute, score, hit on the candles, minute it's sold)."""
    class Day: names = ["AAA"]; n = 1
    t = np.array([r[0] for r in rows]); k = len(rows); s = np.array([r[1] for r in rows], float); D_ = {"d": np.array(["2020-01-02"] * k), "i": np.zeros(k, int), "t": t, "hf": np.full(k, 0.002), "hit 2.5": np.array([r[2] for r in rows]), "x 2.5 1.0": np.array([r[3] for r in rows], float), "st 2.5 1.0": np.zeros(k), "w 2.5": np.full(k, 0.1)}
    monkeypatch.setattr(R, "W", dict(D=D_, S={(2.5, 1.0): s})); monkeypatch.setattr(R, "load", lambda d: Day()); monkeypatch.setattr(Z.RS, "orders", lambda day, z, w: (np.full((1, 720), 3.0), np.full((1, 720), 3.3)))
    monkeypatch.setattr(Z.RS, "one", lambda day, i, m, e, d, b, end, hf: dict(day="2020-01-02", s="AAA", i=i, k=m, x=m + 3, side=1, e=e, px=3.3, stop=e - d, dist=d / e, up=0.1, w=0.1, cost=0.0, r=0.01, r2=0.0, stopped=False, why="target", hf=hf, lost=0.0))


def test_a_buy_nobody_filled_never_happened(monkeypatch):
    """The candles say 10:00 was hit and sold at 10:05, so the bid of 10:03 wasn't sent. On the tape nobody traded under 3.00 at 10:00: that buy is gone, and the one at 10:03 is real."""
    one_stock(monkeypatch, [(360, 0.9, True, 365), (363, 0.8, True, 366), (364, 0.1, True, 366)]); up = [(10.0, 2.98, 100, 1), (20.0, 3.32, 100, 1)]; tapes = {360: [(10.0, 2.98, 100, 0), (11.0, 3.05, 100, 1)], 363: up, 364: up}; asked = []
    T = Z.on_tape("2020-01-02", 2.5, 1.0, 0.5, lambda t: asked.append(t["k"]) or np.array(tapes[t["k"]])); assert asked == [360, 363] and [(t["k"], t["x"], t["px"], t["why"], t["stopped"]) for t in T] == [(363, 363, pytest.approx(3.3), "target", False)] and T[0]["r"] == pytest.approx(0.01) and "lost" not in T[0]
    tapes[360] = up; T = Z.on_tape("2020-01-02", 2.5, 1.0, 0.5, lambda t: np.array(tapes[t["k"]])); assert [t["k"] for t in T] == [360, 363]                        # sold within the minute on the tape, not at 10:05 as on the candles, so the next bid goes out as well
    assert Z.on_tape("2020-01-02", 2.5, 1.0, 0.95, None) == []


def test_a_bid_that_arrives_late(monkeypatch):
    t = dict(k=360, x=360, e=3.0, stop=2.7, up=0.1, w=0.1, px=3.3, r=0.01); a = np.array([(1.0, 2.98, 100, 1), (3.0, 3.1, 100, 1), (30.0, 3.4, 100, 1)]); assert LR.replay_bid(t, a)["why"] == "target" and LR.replay_bid(t, a, 2) is None


# ---- the data and the frozen rules
def test_the_newest_files_of_undelivered_shares(monkeypatch):
    import io, zipfile, shares as SH
    def pack(name, day, body):
        b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); z.writestr(zipfile.ZipInfo(name, day + (0, 0, 0)), "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE\n" + body); z.close(); return b.getvalue()
    Fs = {"cnsfails202611a": pack("a.txt", (2026, 11, 18), "20261103|1|AAA|100|x|1\n20261104|1|AAA|300|x|1\n"), "cnsfails202611b": pack("b.txt", (2026, 12, 4), "20261120|1|BBB|50|x|1\n"), "cnsfails202612a": pack("c.txt", (2026, 12, 18), "20261203|1|CCC|7|x|1\n"), "cnsfails202601a": b"never asked for"}; asked = []
    page = "".join('<a href="/files/data/%s.zip">' % k for k in Fs).encode(); monkeypatch.setattr(SH, "web", lambda u: page if u == fails.PAGE else asked.append(u) or Fs[os.path.basename(u)[:-4]]); G = fails.recent(D)
    assert G == {"AAA": [("2026-12-02", "20261104", 300, 300, 2)], "BBB": [("2026-12-17", "20261120", 50, 50, 1)]} and len(asked) == 2 and asked[0].startswith("https://www.sec.gov/files/data/")           # the December file counts from January 2 on
    monkeypatch.setattr(SH, "web", lambda u: b"<html>nothing</html>")
    with pytest.raises(RuntimeError, match="looks wrong"): fails.recent(D)


def test_a_new_day_knows_each_stocks_own_past(monkeypatch):
    from test_bot_newday import DAY, world
    raw, adj = world(monkeypatch); U = {s: s == "FUND" for s in raw}; monkeypatch.setattr(fails, "recent", lambda d: {"RUN": [("2024-02-17", "20240131", 5, 9, 2)]}); x = newday.build(DAY, U, {}, signs=True)
    assert x["past"]["RUN"] == pytest.approx(SG.own_past(adj["RUN"], DAY), nan_ok=True) and x["fails"] == {"RUN": [("2024-02-17", "20240131", 5, 9, 2)], "FADE": None} and x["made"] == dict(tape=False, shorts=False, signs=True); assert newday.build(DAY, U, {})["past"] is None


def test_the_bar_of_a_frozen_model_is_the_tests_own(monkeypatch, tmp_path):
    """freeze.py and run_round7.py must agree on what counts as one of the best moments."""
    monkeypatch.setattr(lab, "DATA", str(tmp_path)); depths = Z.RS.DEPTHS; old = dict(C.FIT); C.FIT.update(max_iter=10); r = np.random.default_rng(4); n = 2000; year = np.repeat([2016, 2017, 2023, 2024], n // 4); X = r.normal(size=(n, 6)).astype(np.float32); t = r.integers(52, 132, n) * 5; dist = r.uniform(0.05, 0.25, n); res = X[:, 0] * 0.03 + r.normal(0, 0.05, n)
    T = {"r 2R": res, "dist": dist, "t": t}; monkeypatch.setattr(Z, "init", lambda: None); monkeypatch.setattr(Z, "together", lambda one, days: (T, X, year, None)); monkeypatch.setattr(R, "sessions", lambda: []); y = Z.in_risk(res, dist); s = R.score_by_year(X, y, year, np.ones(n, bool), 200)
    P, need, k = FZ.with_signs("m4", ("risk", "from 9:30", "top 2%")); assert need == pytest.approx(Z.bar(np.where(t >= 330, s, np.nan), year, 2025, 2)) and k == n; np.testing.assert_allclose(C.unpacked(P, X[:20]), C.expect(C.learn(X, y), X[:20]), rtol=1e-6)
    q = r.uniform(0.01, 0.1, n); q[::7] = np.nan; hit = np.where(r.random(n) < 0.3, res, np.nan); hit[::7] = np.nan; T = {"depth 2.5": q, "r 2.5 1.0": hit}; real = np.isfinite(q); A = np.concatenate([X, q[:, None]], 1); s = np.full(n, np.nan); s[real] = R.score_by_year(A[real], Z.in_risk(hit, q / (1 - q))[real], year[real], np.isfinite(hit[real]), 200)
    P, need, k = FZ.with_signs("m5", ("2.5", "1.0", "top 2%")); C.FIT.update(old); assert need == pytest.approx(Z.bar(s, year, 2025, 2)) and k == np.isfinite(hit).sum() and Z.RS.DEPTHS == depths and {x.name for x in tmp_path.iterdir()} == {"m4_before_2024.npz", "m5_before_2024.npz"}


def test_f1s_frozen_rule_has_not_changed_and_the_new_ones_are_complete():
    assert PS.load_config()["id"] == "0e7cee6a" and [b["name"] for b in PS.load_config()["books"]] == ["small"]
    for n, idea, facts in (("signs", "m4", N), ("bids", "m5", N + 1)):
        f = PS.files(n); c = PS.load_config(f["config"]); lim = json.load(open(f["limits"])); P = PS.coach(c); assert c["idea"] == idea and [b["name"] for b in c["books"]] == [n] and c["unit"] == "risk" and P["feature"].max() < facts and lim["min_trades"] == 100 and lim["max_drop"] < 0 and "0.5%" in c["text"] and "%" in lim["pass_means"]
        assert c.get("borrow_check", False) == (n == "signs") and c.get("tape", False) == (n == "bids") and 0 < c["need"] < 0.5


# ---- the dashboard
def test_the_dashboard_shows_all_three_and_one_button_stops_them_all(three, tmp_path, monkeypatch, capsys):
    import http.client, threading
    sys.path.insert(0, os.path.join(BOT, "dashboard")); import serve, share_page as SP  # noqa: E401
    monkeypatch.setattr(newday, "build", lambda d, **k: built(d)); PS.main(["run"]); own = {n: judge.read(PS.files(n)["books"])[0] for n in PS.ACCOUNTS}; both = {t["symbol"] for t in own["signs"]} & {t["symbol"] for t in own["small"]}; assert both                    # the same stock on the same day in two accounts
    src = serve.pick(); r, c = serve.servers(src, 0, 0); [threading.Thread(target=x.serve_forever, daemon=True).start() for x in (r, c)]
    def ask(port, method, path, body=None):
        h = http.client.HTTPConnection("127.0.0.1", port, timeout=20); h.request(method, path, body and json.dumps(body), {"Content-Type": "application/json", "X-Breakwater": "1", "Origin": "http://127.0.0.1:%d" % r.server_port} if body else {}); a = h.getresponse(); return a.status, json.loads(a.read())
    try:
        s = ask(r.server_port, "GET", "/api/state")[1]; assert s["book"] == "signs" and [(b["name"], b["label"]) for b in s["books"]] == [("signs", "Short bot 2"), ("bids", "Dip buyer"), ("small", "Short bot 1")]
        for n, T in own.items():
            s = ask(r.server_port, "GET", "/api/state?book=" + n)[1]; assert s["book"] == n and s["stats"]["trades"] == len(T) and len(s["books"]) == 3 and s["rule"]["text"] == "t"; x = next((t for t in T if t["symbol"] in both), T[0])
            m = ask(r.server_port, "GET", "/api/chart/%s?tf=5m&book=%s&trade=%s-in" % (x["symbol"], n, x["id"]))[1]["marks"]; assert {k["id"].rsplit("-", 1)[0] for k in m} == {t["id"] for t in T if t["symbol"] == x["symbol"]}
        for act, f, on in (("pause", "PAUSE", True), ("resume", "PAUSE", False), ("kill", "KILL", True), ("unkill", "KILL", False)): assert ask(c.server_port, "POST", "/" + act, {"source": "bot"})[0] == 200 and {os.path.exists(os.path.join(PS.files(n)["books"], f)) for n in PS.ACCOUNTS} == {on}
        assert serve.pick(PS.files("bids")["books"]).now()[2]["idea"] == "m5" and serve.pick(str(tmp_path / "nothing")).small == []
    finally: r.shutdown(); c.shutdown()
    page = tmp_path / "page"; SP.main(str(page)); A = json.load(open(page / "copy" / "accounts.json")); assert list(A) == ["Short bot 2", "Dip buyer", "Short bot 1"] and all([b["name"] for b in x["state"]["books"]] == list(A) for x in A.values())
    for (name, x), T in zip(A.items(), own.values()):
        assert len(x["days"]) >= len(T) and x["equity"]["All"]["points"]
        for t in T: m = json.load(open(page / "copy" / (x["days"][t["id"]] + ".json")))["chart"]["5m"]["marks"]; assert {k["id"].rsplit("-", 1)[0] for k in m} == {u["id"] for u in T if u["symbol"] == t["symbol"]}
    assert str(tmp_path) not in open(page / "copy" / "accounts.json").read()
