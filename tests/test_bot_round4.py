"""Round 4: stocks that can't be shorted are left out using only what was public, and real fills are copied from real trades."""
import os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import data_fetch as F, flush as FL, lab, regsho, run_round3 as R, run_round4 as Q  # noqa: E402
from test_bot_coach import market  # noqa: E402

LIST = "Symbol|Security Name|Market Category|Reg SHO Threshold Flag|Rule 3210|Filler\r\nABCD|A CORP|S|Y|N|\r\nEFGH|E CORP|S|N|N|\r\n20210104230033\r\n"


def test_the_list_is_read_and_used_only_the_next_morning():
    assert regsho.read(LIST) == {"ABCD"} and regsho.read("<!DOCTYPE html>") is None; pytest.raises(AssertionError, regsho.read, "nonsense")
    T = {"2021-01-04": {"ABCD"}, "2021-01-05": {"ZZ"}}; assert regsho.listed(T, "2021-01-05") == {"ABCD"} and regsho.listed(T, "2021-01-04") == set() and regsho.listed(T, "2021-01-06") == {"ZZ"}
    assert regsho.listed({"2021-01-08": {"A"}}, "2021-01-11") == {"A"}                        # Friday's list on Monday


def test_the_short_sale_restriction():
    low = np.full(720, 5.0); f = regsho.restricted; assert not f(low, 5.0, 4.6, 5.0, 400) and f(low, 5.0, 4.5, 5.0, 400)          # yesterday fell 10%
    low[340] = 4.5; assert not f(low, 5.0, 4.9, 5.0, 340) and f(low, 5.0, 4.9, 5.0, 341); low[340] = 5.0; low[300] = 4.0; assert not f(low, 5.0, 4.9, 5.0, 400) and not f(low, 5.0, 4.9, 5.0, 330)          # only from the next minute on, and not before the open


def test_yesterdays_low_comes_from_the_session_before(tmp_path, monkeypatch):
    os.makedirs(tmp_path / "table"); monkeypatch.setattr(F, "D", str(tmp_path)); rows = lambda y, L: np.save(tmp_path / "table" / ("%d.npy" % y), np.array([(d, s, 1, h, l, 1, 1e6, pc, pc, 1, 1e5, .1, 1e5, 14, False, 1) for d, s, h, l, pc in L], dtype=F.ROW))
    rows(2019, [("2019-12-31", "AA", 2, 1.5, 2.0), ("2019-12-31", "BB", 2, 1.9, 2.0)]); rows(2020, [("2020-01-02", "AA", 3, 1.8, 2.0), ("2020-01-03", "AA", 2.1, 2.0, 2.0), ("2020-01-06", "AA", 4, 2.0, 2.1), ("2020-01-06", "CC", 4, 2.0, 2.1)])
    assert Q.yesterday([2019, 2020]) == {("2020-01-02", "AA"): (1.5, 2.0), ("2020-01-06", "AA"): (2.0, 2.0)}


def test_blocked_moments_are_marked(monkeypatch):
    X = market(); day = FL.Day("2020-01-03", X); monkeypatch.setattr(R, "load", lambda d: day); a, b, c = day.names[:3]; monkeypatch.setattr(R, "W", dict(lists={"2020-01-02": {a}}, yesterday={("2020-01-03", b): (0.8, 1.0)}))
    assert list(Q.blocked_day(("2020-01-03", np.array([a, b, c]), np.array([400, 400, 400])))) == [1, 2, 0]


def trade(**k): return dict(dict(day="2020-01-03", s="A", k=400, x=420, e=5.0, stop=6.0, px=6.0 * 1.01, w=0.05, r=0.0, stopped=False, target=False, why=""), **k)


def test_real_fills_by_hand():
    T = {400: (np.array([200, 900, 1500, 30000]), np.array([4.99, 4.95, 4.90, 5.2])), 420: (np.array([100, 500, 2000]), np.array([4.0, 4.1, 4.5])), 410: (np.array([5000, 9000, 9800, 10500]), np.array([5.5, 6.0, 6.2, 7.0]))}; tape = lambda m: T[m]; b = Q.BORROW
    g = Q.real_fill(trade(px=4.02), tape); assert g["e"] == 4.95 and g["px"] == 4.1 and g["r"] == pytest.approx(0.05 * (1 - 4.1 / 4.95 - b)) and g["why"] == "close" and g["slip_in"] == pytest.approx(0.01)
    g = Q.real_fill(trade(stopped=True, x=410), tape); assert g["px"] == 6.2 and g["why"] == "stop" and g["r"] == pytest.approx(0.05 * (1 - 6.2 / 4.95 - b)) and g["slip_out"] == pytest.approx(6.2 / 6.06 - 1)          # the highest price in the second after the stop is hit
    g = Q.real_fill(trade(target=True, px=3.0, x=430), tape); assert g["px"] == 3.0 and g["why"] == "target"
    T[400] = (np.array([200, 1500, 2400, 2600]), np.array([4.99, 6.1, 6.3, 9.0])); g = Q.real_fill(trade(px=4.02), tape); assert g["why"] == "stop" and g["x"] == 400 and g["px"] == 6.3                                  # squeezed in the first minute
    T[400] = (np.array([4000, 5000]), np.array([5.1, 5.0])); assert Q.real_fill(trade(px=4.02), tape)["e"] == 5.1; T[400] = (np.array([]), np.array([])); assert Q.real_fill(trade(), tape) is None


def test_a_target_counts_only_when_an_exchange_traded_past_it():
    """A short's target at $2.00: a trade at $1.99 on an exchange counts, one at $2.00 doesn't, and one at $1.90 that was only reported off exchange is shown apart."""
    tape = lambda *rows: np.array([(1.0, p, 100, ex) for p, ex in rows], float).reshape(-1, 4); got = [tape((1.99, 1)), tape((2.00, 1)), tape((1.90, 0), (2.00, 1)), tape()]
    assert Q.reached([dict(px=2.0, n=i) for i in range(4)], lambda t: got[t["n"]]) == (1, 1, 2)


def test_the_second_version_of_the_short_by_hand():
    """Yesterday's close $2.00. From 8:00 it trades at $3.00, 10,000 shares a minute, with one spike to $3.30. Short at 9:30 for $3.00: stop $3.30 (10% away), so 5% of the account, target $2.40."""
    import check_f1 as K, math
    nan = float("nan"); base = [[nan] * 5] * 240 + [[3.0, 3.0, 3.0, 3.0, 10000.0]] * 480; base[300] = [3.0, 3.3, 3.0, 3.0, 10000.0]; day = lambda **c: [c.get("m%d" % i, b) for i, b in enumerate(base)]; b = K.B; cost = 2 * math.exp(b[0] + b[1] * math.log(3) + b[2] * math.log(150000)) + 0.03
    t = K.short(day(m331=[3.1, 3.35, 3.1, 3.2, 1.0]), 2.0, 330, 715, True); assert (t["entry"], t["x"]) == (3.0, 331) and [t[k] for k in ("stop", "px", "size", "cost")] == pytest.approx([3.3, 3.333, 0.05, cost])
    assert K.one_day([dict(t)])[0]["r"] == pytest.approx(0.05 * (1 - 3.333 / 3 - cost)); w = K.short(day(m340=[2.5, 2.5, 2.39, 2.4, 1.0]), 2.0, 330, 715, True); assert (w["x"], w["px"]) == (340, pytest.approx(2.4)) and K.short(day(m340=[2.5, 2.5, 2.395, 2.4, 1.0]), 2.0, 330, 715, True)["x"] == 715
    assert K.short(base, 2.5, 330, 715, True) == "not up 30%" and K.short(base[:280] + base[:49] + base[329:], 2.0, 330, 715, True) == "under 500,000 shares"
    L = K.one_day([dict(K.short(day(m350=[3.0, 3.29, 3.0, 3.1, 1.0], m351=[3.2, 3.2, 3.2, 3.2, 1.0]), 2.0, 330, 715, True), size=0.2)]); assert (L[0]["x"], L[0]["px"]) == (351, 3.2)          # 20% of the account, up 9.7%: down 2.6% with costs, so out at the next open


def test_two_week_blocks_count_every_trade_once():
    days = ["2025-01-%02d" % d for d in range(1, 13)]; T = [dict(day=days[0], pnl=100.0), dict(day=days[9], pnl=-350.0), dict(day=days[10], pnl=495.0)]
    assert Q.blocks(T, days) == [(days[0], days[9], 2, -250.0, -1.0), (days[10], days[11], 1, 495.0, pytest.approx(2.0))] and Q.blocks([], days[:3]) == [(days[0], days[2], 0, 0.0, 0.0)]


def test_the_best_version_is_picked_by_sharpe():
    days = ["2020-01-%02d" % d for d in range(2, 12)]; flat = [dict(day=d, r=0.001 + 0.0001 * (i % 2)) for i, d in enumerate(days)]; wild = [dict(day=d, r=0.01 * (-1) ** i + 0.004) for i, d in enumerate(days)]; assert Q.best({"a": wild, "b": flat}, days) == "b"


def test_a_stray_web_page_is_asked_again_and_never_counts_as_an_empty_list(monkeypatch):
    import io, urllib.error
    page, L = "<!DOCTYPE html><html>busy</html>", iter(()); monkeypatch.setattr(regsho, "PAUSE", 0.0)
    def fake(answers):
        A = iter(answers)
        def urlopen(req, timeout):
            a = next(A)
            if a == 404: raise urllib.error.HTTPError(req.full_url, 404, "no", {}, None)
            return io.BytesIO(a.encode())
        monkeypatch.setattr(regsho.urllib.request, "urlopen", urlopen)
    fake([page, page, LIST]); assert regsho.evening("2021-01-04") == {"ABCD"}
    fake([404]); assert regsho.evening("2021-01-04") is None
    fake([page] * 9); pytest.raises(RuntimeError, regsho.evening, "2021-01-04")


def test_round_4_refuses_to_run_with_missing_lists(monkeypatch, tmp_path):
    import pickle
    monkeypatch.setattr(lab, "DATA", str(tmp_path)); monkeypatch.setattr(regsho, "PATH", str(tmp_path / "t.pkl")); monkeypatch.setattr(R, "init", lambda *a: None); monkeypatch.setattr(R, "W", {}); days = ["2020-01-%02d" % d for d in (2, 3, 6, 7, 8, 9, 10, 13)]; monkeypatch.setattr(R, "sessions", lambda: days)
    pickle.dump(dict(D=dict(d=np.array(days), s=np.array(["A"] * 8), t=np.arange(8)), S={}), open(tmp_path / "k4_scores.pkl", "wb")); pickle.dump({}, open(tmp_path / "t.pkl", "wb")); pytest.raises(RuntimeError, Q.moments)


def test_warning_signs_by_hand(monkeypatch):
    import coach as C, warning_signs as W
    X = np.zeros((3, len(C.NAMES)), np.float32); X[:, W.N["up"]] = np.log([1.81, 2.5, 1.79]); X[:, W.N["from_high"]] = (-0.2, -0.05, -0.2); X[:, W.N["vs_ema9"]] = (-0.01, 0.01, np.nan); X[:, W.N["usual_dollars"]] = (5.5, 7, 5.5); X[:, W.N["shares"]] = (6.5, np.nan, 7.5)
    bars = np.full((720, 5), np.nan); bars[:, 4] = 0; bars[345:716] = (2.0, 2.1, 1.9, 2.0, 1e4); bars[400, 1] = 2.5; bars[715, 0] = 1.5
    day = type("D", (), dict(A=np.stack([bars] * 3))); monkeypatch.setattr(R, "load", lambda d: day); m = dict(X=X, t=np.array([345, 345, 345]), i=np.arange(3), hf=np.zeros(3)); monkeypatch.setattr(R, "moments", lambda a: m)
    S, Y, t, _ = W.look("2020-01-03"); assert S.sum(1).tolist() == [5, 1, 2] and Y[0].tolist() == pytest.approx([-0.25, 0.25]) and lab.holdout_open("nothing like this") is False                                        # a missing fact is never a sign


def test_the_list_of_versions_is_what_the_saved_outputs_say():
    """No number in VERSIONS.md is typed by hand, and an account that lost everything never shows +0.0% a year."""
    import versions as V
    text = open(V.OUT, encoding="utf-8").read(); assert text == V.page(), "run python3 versions.py"
    for l in text.splitlines():
        if "| -$25,000 |" in l: assert l.split("-$25,000 |")[1].strip().startswith("-"), l
    assert lab.metrics([dict(day="a", pnl=-1000.0)], ["a", "b"], 1000.0)["cagr"] == -1.0
