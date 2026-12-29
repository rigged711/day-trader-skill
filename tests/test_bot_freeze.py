"""Freezing a rule for the paper account: same model as the backtest would use, honest pass marks, and a description of the right rule."""
import os, pickle, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, freeze as Z, judge, lab, limits, run_round3 as R  # noqa: E402


@pytest.fixture
def small(monkeypatch): old = dict(C.FIT); C.FIT.update(max_iter=10); yield; C.FIT.update(old)


def test_the_model_sees_2016_to_2024_and_the_bar_comes_from_an_unseen_2024(small, monkeypatch):
    r = np.random.default_rng(0); year = np.repeat([2021, 2022, 2023, 2024], 600); X = r.normal(size=(2400, 5)).astype(np.float32); y = X[:, 0] * 0.02 + r.normal(0, 0.02, 2400); use = np.arange(2400) % 3 == 0; monkeypatch.setattr(Z, "lessons", lambda k, x: (X, y, year, use)); seen = []
    learn = C.learn; monkeypatch.setattr(C, "learn", lambda X, y, leaf: seen.append(len(y)) or learn(X, y, leaf)); P, need, n = Z.coach("k3", "top 2%", "2R"); assert seen == [600, 800] and n == 800
    a = use & (year < 2024); assert need == pytest.approx(np.percentile(C.expect(learn(X[a], y[a], 200), X[year == 2024]), 98)) and Z.coach("k3", "profit", "2R")[1] == 0.0
    np.testing.assert_allclose(C.unpacked(P, X[:50]), C.expect(learn(X[use], y[use], 200), X[:50]), rtol=1e-6)


def test_pass_marks_come_from_the_backtest(monkeypatch, capsys):
    monkeypatch.setattr(limits, "RUNS", 300); draw = limits.draw; monkeypatch.setattr(limits, "draw", lambda D, rng: draw(D, rng, 300)); r = np.random.default_rng(1); days = ["2020-01-%02d" % d for d in range(2, 30)]
    T = [dict(day=d, r=x) for d in days for x in r.normal(0.001, 0.004, 3)]; lim = Z.marks(T, days, "Shorts need shares to borrow."); assert lim["max_drop"] < 0 and lim["min_trades"] == 100 and "Shorts need" in lim["pass_means"] and "min_match" not in lim
    bad = Z.marks([dict(t, r=-abs(t["r"])) for t in T], days, ""); assert "about 0%" in bad["pass_means"].split("backtest about")[1] or "0%" in bad["pass_means"]; assert "lost money" in capsys.readouterr().out
    t = dict(id="a", book="small", mode="live", day="2026-12-29", symbol="A", side="long", shares=10, entry=2.0, stop=1.9, exit=2.2, exit_time="10:00", why_out="target", costs=0.1, pnl=2.0, pnl_pct=0.008, equity_after=25002.0); names = [c[0] for c in judge.checks([t], [], lim, 25000)]
    assert len(names) == 8 and not any("replay" in n or "live" in n for n in names)


@pytest.mark.parametrize("kind", list(Z.GRIDS))
def test_every_version_has_its_own_words(kind):
    W = [Z.text(kind, g) for g in Z.GRIDS[kind]]; assert len(set(W)) == len(W) and all("0.5%" in w for w in W) and (("short" in W[0]) == (kind in ("k4", "f1", "m4")))
