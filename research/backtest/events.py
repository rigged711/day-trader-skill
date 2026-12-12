"""Every moment a small cap 'ignites' in the regular session -> features + forward outcomes.
Ignition: bar k makes a new regular-session high of day, is green, its volume is >= 2x the
stock's average 5m bar volume over prior days, and the stock is >= +5% on the day.
Entry: OPEN of bar k+1 (you cannot buy the close you just saw). Costs applied later."""
import os, json, glob, datetime, collections, sys
import numpy as np
B = os.path.dirname(os.path.abspath(__file__))
NS = 78; PRE = 66  # 4:00 -> 9:30 = 66 five-minute slots
def eoff(ts):
    d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ts)); y = d.year
    def nsun(m, n):
        x = datetime.datetime(y, m, 1); x += datetime.timedelta(days=(6 - x.weekday()) % 7)
        return x + datetime.timedelta(weeks=n - 1)
    return -4 if nsun(3, 2) + datetime.timedelta(hours=7) <= d < nsun(11, 1) + datetime.timedelta(hours=6) else -5

def load(path):
    d = json.load(open(path)); days = collections.OrderedDict()
    for i, ts in enumerate(d["t"]):
        if d["c"][i] is None or d["o"][i] is None: continue
        loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
        k = (loc.hour * 60 + loc.minute - 570) // 5
        if not -PRE <= k < NS: continue
        days.setdefault(loc.date(), {})[k] = (d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0)
    dates = [x for x, b in days.items() if sum(1 for k in b if k >= 0) >= 40 and 0 in b]
    if len(dates) < 25: return None
    A = np.full((len(dates), NS, 5), np.nan); P = []
    for j, dt in enumerate(dates):
        for k, v in days[dt].items():
            if k >= 0: A[j, k] = v
        P.append([v for k, v in sorted(days[dt].items()) if k < 0])
        for k in range(1, NS):
            if np.isnan(A[j, k, 3]): c = A[j, k - 1, 3]; A[j, k] = (c, c, c, c, 0)
    return dates, A, P

def outcomes(A, j, k, e):
    """Forward results from entry price e at open of bar k+1. Gross returns."""
    fl = 76
    out = {}
    for n in (3, 6, 12):  # 15, 30, 60 min
        m = min(k + n, fl); out["h%d" % (n * 5)] = A[j, m, 3] / e - 1
    out["close"] = A[j, fl, 3] / e - 1
    # stop at signal bar low, target 2R, else flat 15:55
    stop = A[j, k, 2]; risk = e - stop
    def br(stop, tgt):
        for m in range(k + 1, fl + 1):
            o, h, l, c = A[j, m, :4]
            if m > k + 1 or True:
                if l <= stop: return min(stop, o) / e - 1
                if tgt and h >= tgt: return max(tgt, o) / e - 1
        return A[j, fl, 3] / e - 1
    out["br2R"] = br(stop, e + 2 * risk) if risk > 0 else np.nan
    # trailing: exit at close of first bar that closes below the prior bar's low
    x = A[j, fl, 3]
    for m in range(k + 2, fl + 1):
        if A[j, m, 3] < A[j, m - 1, 2]: x = A[j, m, 3]; break
    out["trail"] = x / e - 1
    out["mfe"] = np.nanmax(A[j, k + 1:fl + 1, 1]) / e - 1
    out["mae"] = np.nanmin(A[j, k + 1:fl + 1, 2]) / e - 1
    return out

rows = []
for f in sorted(glob.glob(B + "/small/*.json")):
    sym = os.path.basename(f)[:-5]
    x = load(f)
    if not x: continue
    dates, A, P = x
    barvol = np.nanmean(A[:, :, 4], axis=1)          # avg bar volume per day
    dayvol = np.nansum(A[:, :, 4], axis=1)
    for j in range(1, len(dates)):
        if (dates[j] - dates[j - 1]).days > 5: continue
        lo = max(0, j - 20); avgbar = np.mean(barvol[lo:j]); avgday = np.mean(dayvol[lo:j])
        if not avgbar or avgbar <= 0: continue
        pc = A[j - 1, NS - 1, 3]; op = A[j, 0, 0]
        pre = P[j]
        pre_hi = max((b[1] for b in pre), default=np.nan); pre_vol = sum(b[4] for b in pre)
        pre_chg = (pre[-1][3] / pc - 1) if pre else 0.0
        c5 = A[max(0, j - 5), NS - 1, 3]
        prev_rng = (np.nanmax(A[j - 1, :, 1]) - np.nanmin(A[j - 1, :, 2])) / pc
        hod = A[j, 0, 1]; breaks = 0; last = -99
        cumv = 0.0; cumpv = 0.0
        for k in range(0, 72):  # signals through 15:30
            o, h, l, c, v = A[j, k]
            cumv += v; cumpv += v * (h + l + c) / 3
            newhigh = h > hod and k > 0
            if newhigh: breaks += 1
            fire = (newhigh and c > o and v >= 2 * avgbar and c / pc - 1 >= 0.05 and k - last >= 6)
            hod = max(hod, h)
            if not fire: continue
            last = k
            e = A[j, k + 1, 0]
            if not e or np.isnan(e): continue
            vw = cumpv / cumv if cumv else c
            feat = dict(gap=op / pc - 1, pre_chg=pre_chg, pre_rvol=pre_vol / avgday if avgday else 0,
                        above_pre_hi=(c / pre_hi - 1) if pre_hi == pre_hi else 0,
                        day_chg=c / pc - 1, from_open=c / op - 1, bar_ret=c / o - 1, bar_rng=(h - l) / o,
                        wick=(h - c) / (h - l) if h > l else 0, bar_rvol=v / avgbar, day_rvol=cumv / avgday,
                        vwap_dev=c / vw - 1, slot=k, logp=np.log(c), breaks=breaks,
                        ret5d=pc / c5 - 1, prev_rng=prev_rng, ret3=c / A[j, max(0, k - 3), 0] - 1,
                        gap_slip=e / c - 1)
            out = outcomes(A, j, k, e)
            rows.append(dict(sym=sym, date=dates[j].isoformat(), price=float(e), **{a: float(b) for a, b in feat.items()},
                             **{a: float(b) for a, b in out.items()}))
json.dump(rows, open(B + "/events.json", "w"))
print("events", len(rows), "stocks", len({r["sym"] for r in rows}), "days", len({r["date"] for r in rows}))
