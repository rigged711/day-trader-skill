"""Failed deliveries: read right, scaled right, and never used before the file was public."""
import datetime, os, pickle, sys, zipfile
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "research", "bot"))
import fails as X  # noqa: E402

day = datetime.date


def test_files_count_from_the_day_they_were_posted():
    assert X.came_out("cnsfails202006a.zip", day(2020, 7, 1)) == day(2020, 7, 2) and X.came_out("cnsfails202006b.zip", day(2020, 7, 15)) == day(2020, 7, 17)
    assert X.came_out("cnsfails202311a.zip", day(2023, 11, 16)) == day(2023, 12, 2) and X.came_out("cnsfails202312b.zip", day(2024, 1, 4)) == day(2024, 1, 17) and X.came_out("cnsfails202312a_0.zip", day(2023, 12, 18)) == day(2024, 1, 2)          # made early, posted on schedule
    assert X.came_out("cnsfails201704b.zip", day(2017, 7, 20)) == day(2017, 7, 21)                                                                                           # posted late


def test_reading_and_what_is_known_when(tmp_path, monkeypatch):
    monkeypatch.setattr(X, "D", str(tmp_path)); [os.makedirs(tmp_path / d) for d in ("ftd", "sec")]; info = zipfile.ZipInfo("cnsfails202006a.txt", (2020, 7, 1, 18, 0, 0))
    with zipfile.ZipFile(tmp_path / "ftd" / "cnsfails202006a.zip", "w") as z: z.writestr(info, "SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE\n20200601|1|ABCD|1000|A|2.0\n20200610|1|ABCD|50000|A|2.0\n20200612|1|ABCD|20000|A|2.0\n20200612|2|ZZ|7|Z|1\nTrailer record count 4\n")
    X.build(); F = pickle.load(open(tmp_path / "sec" / "fails.pkl", "rb")); assert F["ABCD"] == [("2020-07-02", "20200612", 20000, 50000, 3)]
    k = lambda d, r=F["ABCD"]: X.known(r, d, 1e6, 2e5); assert k("2020-07-02") == (0.0,) * 4 and k("2020-07-03") == (0.02, 0.05, 0.25, 3.0) and k("2020-09-01") == (0.0,) * 4 and k("2020-07-03", None) == (0.0,) * 4
    assert np.isnan(X.known(F["ABCD"], "2020-07-03", float("nan"), 2e5)[0]) and X.known(F["ABCD"], "2020-07-03", float("nan"), 2e5)[2] == 0.25
