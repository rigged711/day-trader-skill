"""SEC filings as facts for the coach: right counts, and nothing is seen before the minute it was public."""
import datetime, json, os, sys
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import coach as C, data_fetch as F, filings as FI, flush as FL  # noqa: E402
from test_bot_coach import DAILY, market  # noqa: E402

D = "2021-02-10"; CLOSED = FI.minute("2021-02-09", 720); ks = list(FI.KINDS)


def comp(rows, **k):
    """rows: (days before 4:00 that morning, kind) or (exact UTC second, kind)."""
    R = sorted((int(FI.minute(D, 0) - a * 86400) if a < 1e6 else int(a), FI.WARNING if x == "warning" else ks.index(x)) for a, x in rows); return dict(dict(sic=2834, place="F4", first="2016-02-11", T=np.array([r[0] for r in R], np.int64), K=np.array([r[1] for r in R], np.int8)), **k)


def fact(X, n, m=0): return float(X[FI.NAMES.index(n), m])


def test_new_york_minutes_become_utc():
    assert datetime.datetime.fromtimestamp(FI.minute("2021-02-10", 330), datetime.timezone.utc).strftime("%H:%M") == "14:30" and datetime.datetime.fromtimestamp(FI.minute("2021-07-01", 330), datetime.timezone.utc).strftime("%H:%M") == "13:30"


def test_counts():
    X = FI.known(comp([(5, "offer"), (29, "offer"), (31, "offer"), (364, "offer"), (366, "offer"), (100, "resale"), (40, "register"), (20, "effect"), (3, "report"), (6.9, "report"), (7.1, "report"), (200, "warning"), (10, "late"), (300, "foreign")]), D, CLOSED)
    assert [fact(X, n) for n in ("offers30", "offers365", "resale365", "effect90", "reports7", "late365", "warnings365", "foreign", "china", "biotech", "blank_check")] == [2, 4, 1, 1, 2, 1, 1, 1, 1, 1, 0]
    assert fact(X, "since_offer") == pytest.approx(5) and fact(X, "since_register") == pytest.approx(40) and fact(X, "years_public") == pytest.approx(5, abs=0.01) and fact(X, "fresh_reports", 500) == 0 and np.isnan(fact(X, "since_report", 500))
    assert np.isnan(fact(FI.known(comp([]), D, CLOSED), "since_offer")) and np.isnan(FI.known(None, D, CLOSED)).all()


def test_a_report_counts_from_the_minute_after_it_is_public():
    at = FI.minute(D, 250) + 30; X = FI.known(comp([(at, "report"), (FI.minute(D, -300), "report"), (at, "offer")]), D, CLOSED)          # 8:10:30 this morning, and 23:00 last night
    assert [fact(X, "fresh_reports", m) for m in (0, 250, 251, 400)] == [1, 1, 2, 2] and fact(X, "since_report", 250) == pytest.approx(550) and fact(X, "since_report", 251) == pytest.approx(0.5) and fact(X, "since_report", 260) == pytest.approx(9.5)
    assert fact(X, "reports7") == 0 and fact(X, "offers30", 700) == 0 and np.isnan(fact(X, "since_offer", 700))                           # filed today: not used before tomorrow


def test_filings_made_later_never_change_what_was_known():
    r = np.random.default_rng(1); base = [(float(a), ks[int(k)]) for a, k in zip(r.uniform(0, 700, 60), r.integers(0, len(ks), 60))]; X = FI.known(comp(base), D, CLOSED)
    for m in (0, 100, 330, 600):
        later = [(FI.minute(D, m) + float(x), k) for x in (0, 61, 5000, 90000) for k in ks]; np.testing.assert_array_equal(FI.known(comp(base + later), D, CLOSED)[:, :m + 1], X[:, :m + 1])


def test_reading_the_sec_page(monkeypatch):
    recent = dict(form=["4", "8-K", "424B5", "8-K", "S-3"], acceptanceDateTime=["2021-02-10T12:00:00.000Z", "2021-02-09T21:05:00.000Z", "2021-01-05T22:00:00.000Z", "2020-12-01T13:00:00.000Z", "2020-06-01T13:00:00.000Z"], items=["", "3.01,9.01", "", "8.01", ""], filingDate=["2021-02-10", "2021-02-09", "2021-01-05", "2020-12-01", "2020-06-01"])
    old = dict(form=["424B4"], acceptanceDateTime=["2015-03-03T21:00:00.000Z"], items=[""], filingDate=["2015-03-03"]); asked = []
    page = dict(sic="2834", addresses=dict(business=dict(stateOrCountry="F4")), filings=dict(recent=recent, files=[dict(name="x-001.json", filingFrom="2015-03-03", filingTo="2015-12-31", filingCount=1), dict(name="x-002.json", filingFrom="2001-01-01", filingTo="2009-12-31", filingCount=9)]))
    monkeypatch.setattr(FI.SH, "web", lambda u: asked.append(u) or json.dumps(old if "x-001" in u else page).encode()); c = FI.company(5)
    assert [FI.WARNING if k == FI.WARNING else ks[k] for k in c["K"]] == ["offer", "register", "report", "offer", "report", FI.WARNING] and (np.diff(c["T"]) >= 0).all() and c["sic"] == 2834 and c["place"] == "F4" and c["first"] == "2001-01-01" and len(asked) == 2


def test_the_coach_gets_them_in_the_right_place():
    X = market(); day = FL.Day("2020-01-02", X); f = FI.known(comp([(5, "offer")]), D, CLOSED); A = C.facts(day, DAILY, (1, 0.5, 0.5), {"S1": f}); k = C.NAMES.index("offers30")
    assert (A[1, :, k] == 1).all() and np.isnan(A[0, :, k]).all() and C.NAMES[-len(FI.NAMES):] == FI.NAMES and A.shape[2] == len(C.NAMES)
    assert (A[2, 300:, C.NAMES.index("merged")] == 1).all() and (A[0, 300:, C.NAMES.index("merged")] == 0).all()


def test_share_merges():
    h = [("2020-01-02", 10.0), ("2020-06-01", 10.0), ("2020-06-02", 1.0), ("2021-02-10", 1.0)]; assert F.merged(h, "2021-02-10", 1.0) == pytest.approx(1.0) and F.merged(h, "2020-05-01", 10.0) == 0 and F.merged(h[2:], "2021-02-10", 1.0) == 0 and np.isnan(F.merged([], "2021-02-10", 1.0))
    assert F.merged([("2020-06-01", 0.5), ("2020-06-05", 1.0)], "2020-06-05", 1.0) < 0
