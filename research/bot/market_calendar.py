"""NYSE sessions 2016-2027: holidays, one-off closures and 1:00 pm closes. Checked against the days that have SPY bars."""
import datetime

EARLY = {"2016-11-25", "2017-07-03", "2017-11-24", "2018-07-03", "2018-11-23", "2018-12-24", "2019-07-03", "2019-11-29",
         "2019-12-24", "2020-11-27", "2020-12-24", "2021-11-26", "2022-11-25", "2023-07-03", "2023-11-24", "2024-07-03",
         "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24", "2026-11-27", "2026-12-24", "2027-11-26"}
ONE_OFF = {"2018-12-05", "2025-01-09"}                     # days of mourning
FIRST, LAST = 2016, 2027


def _nth(y, m, wd, n):
    d = datetime.date(y, m, 1); d += datetime.timedelta(days=(wd - d.weekday()) % 7)
    return d + datetime.timedelta(weeks=n - 1)


def _observed(d):
    return d - datetime.timedelta(days=1) if d.weekday() == 5 else d + datetime.timedelta(days=1) if d.weekday() == 6 else d


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100; d, e = divmod(b, 4); g = (8 * b + 13) // 25; h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    n, p = divmod(h + l - 7 * m + 114, 31); return datetime.date(y, n, p + 1)


def holidays(y):
    last_may = datetime.date(y, 5, 31); last_may -= datetime.timedelta(days=last_may.weekday())
    out = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _easter(y) - datetime.timedelta(days=2), last_may, _observed(datetime.date(y, 7, 4)),
           _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _observed(datetime.date(y, 12, 25))}
    if datetime.date(y, 1, 1).weekday() != 5: out.add(_observed(datetime.date(y, 1, 1)))     # a Saturday Jan 1 is not observed
    if y >= 2022: out.add(_observed(datetime.date(y, 6, 19)))
    return {d.isoformat() for d in out}


def is_session(day):
    d = datetime.date.fromisoformat(day) if isinstance(day, str) else day
    if not FIRST <= d.year <= LAST: raise ValueError("the market calendar covers %d-%d; add %d first" % (FIRST, LAST, d.year))
    return d.weekday() < 5 and d.isoformat() not in holidays(d.year) and d.isoformat() not in ONE_OFF


def close_minute(day):
    """Minutes from 9:30 to the close: 390, or 210 on a 1:00 pm close."""
    d = day if isinstance(day, str) else day.isoformat()
    return 210 if d in EARLY else 390


def previous_sessions(day, n):
    d = datetime.date.fromisoformat(day); out = []
    while len(out) < n:
        d -= datetime.timedelta(days=1)
        if is_session(d): out.append(d.isoformat())
    return out[::-1]
