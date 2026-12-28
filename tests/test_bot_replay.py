"""The final test runs the paper account's own code, makes the backtest's trades, and can be opened once."""
import json, os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, data_fetch as F, flush as FL, lab, replay as RP, run_round3 as R  # noqa: E402
from test_bot_coach import market  # noqa: E402

D = "2020-01-03"


@pytest.fixture
def stored(monkeypatch):
    X = market(); monkeypatch.setattr(F, "movers", lambda d: X); monkeypatch.setattr(R, "W", {"b": json.load(open(C.SPREAD))["b"]}); base = dict(daily={}, heat={D: (5, 0.7, 0.7)}, prev={}, who={}, filed={}, P=None); monkeypatch.setattr(RP, "B", base); return base


def test_a_replay_makes_the_backtests_trades(stored):
    for v in ((1.5, "any", 1.0), (2.5, "trend", 0.5)):
        stored["cfg"] = dict(idea="k5", rule=list(v), exit="", slip=0.0, need=0.0); T = RP.one_day(D); R.W.pop("new"); want = R.bids(D)[0][v]; assert [(t["s"], t["k"], t["r"]) for t in T] == [(t["s"], t["k"], t["r"]) for t in want] and all(t["why_in"] for t in T)
    assert len(want) or len(T) == 0


def test_random_entries_come_from_the_minutes_the_rule_watched(stored):
    day = FL.Day(D, market())
    for kind in ("k3", "k4"):
        stored["cfg"] = dict(idea=kind, exit="2R", rule="profit", slip=0.0, need=0.0); U = RP.watched(D); lo, hi, step = C.HOURS[kind]; assert U and all(lo <= t < hi and (t - lo) % step == 0 and day.q[i, t] and h > 0 for _, i, t, h in U)
    stored["cfg"] = dict(idea="k6", rule=[1.5, 1.0, "profit"], exit="", slip=0.0, need=0.0); assert RP.watched(D) == R.waiting((D, (1.5, "any", 1.0)))


def test_a_company_with_two_tickers_counts_once():
    row = lambda s, n, c=2.0: dict(s=s, o=1.0, h=3.0, l=0.9, c=c, v=5e6, n=n); assert F.twice([row("OLD", 14), row("NEW", 6), row("OTHER", 14, 2.5)]) == {"NEW"} and F.twice([row("A", 14), row("B", 14, 2.1)]) == set()


def test_the_final_tests_books_wait_for_the_final_test(monkeypatch, tmp_path):
    monkeypatch.setattr(lab, "HOLDOUT_LOG", str(tmp_path / "none.jsonl")); pytest.raises(lab.HoldoutLocked, RP.books, str(tmp_path / "b")); assert not os.path.exists(tmp_path / "b")


def test_the_last_two_years_stay_locked(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "W", {}); monkeypatch.setattr(F, "movers", lambda d: market()); pytest.raises(lab.HoldoutLocked, R.load, "2025-03-03"); R.W["final"] = True; assert R.load("2025-03-03").n
    monkeypatch.setattr(lab, "HOLDOUT_LOG", str(tmp_path / "h.jsonl")); (tmp_path / "h.jsonl").write_text(json.dumps(dict(what="S1", at="x")) + "\n"); lab.open_holdout("round 3 k4", "small caps"); lab.open_holdout("round 3 k4", "small caps")
    pytest.raises(lab.HoldoutLocked, lab.open_holdout, "round 3 k5", "small caps"); pytest.raises(lab.HoldoutLocked, lab.open_holdout, "S2"); monkeypatch.setattr(sys, "argv", ["replay.py", "2024-2025"]); monkeypatch.setattr(RP.PS, "load_config", lambda: dict(idea="k5", id="x")); pytest.raises(AssertionError, RP.main)
