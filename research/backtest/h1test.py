"""3-year test of the small-cap spike fade on hourly bars.
Signal at the close of hourly bar k (10:30..14:30 ET closes): stock is $1-20, in play
(|day change| >= 10%), cumulative volume today >= RV x its 20-day average daily volume,
and that hour's bar rose >= RISE. Trade at the OPEN of bar k+1, exit at its close (60 min).
One trade per stock per day. Cost per side COST."""
import os, json, glob, math, collections, datetime, sys
import numpy as np
B = os.path.dirname(os.path.abspath(__file__))
COST = float(os.environ.get("COST", "0.002"))
def eoff(ts):
    d = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ts)); y = d.year
    def nsun(m, n):
        x = datetime.datetime(y, m, 1); x += datetime.timedelta(days=(6 - x.weekday()) % 7)
        return x + datetime.timedelta(weeks=n - 1)
    return -4 if nsun(3, 2) + datetime.timedelta(hours=7) <= d < nsun(11, 1) + datetime.timedelta(hours=6) else -5
SLOTS = {(9, 30): 0, (10, 30): 1, (11, 30): 2, (12, 30): 3, (13, 30): 4, (14, 30): 5, (15, 30): 6}

def snapshots():
    out = []
    for f in sorted(glob.glob(B + "/h1/*.json")):
        d = json.load(open(f)); sym = os.path.basename(f)[:-5]
        days = collections.OrderedDict()
        for i, ts in enumerate(d["t"]):
            if i >= len(d["c"]) or d["c"][i] is None or d["o"][i] is None: continue
            loc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + 3600 * eoff(ts))
            k = SLOTS.get((loc.hour, loc.minute))
            if k is None: continue
            days.setdefault(loc.date(), {})[k] = (d["o"][i], d["h"][i], d["l"][i], d["c"][i], d["v"][i] or 0)
        dates = [x for x, b in days.items() if len(b) == 7]
        vol = [sum(b[4] for b in days[x].values()) for x in dates]
        for j in range(20, len(dates)):
            if (dates[j] - dates[j - 1]).days > 5: continue
            avg = np.mean(vol[j - 20:j])
            if avg <= 0: continue
            b = days[dates[j]]; pc = days[dates[j - 1]][6][3]
            cum = 0
            for k in range(0, 5):
                o, h, l, c, v = b[k]; cum += v
                if not 1 <= c <= 20: continue
                dc = c / pc - 1
                if abs(dc) < 0.10: continue
                rise = c / o - 1
                e = b[k + 1][0]; x1 = b[k + 1][3]; xc = b[6][3]
                out.append((sym, dates[j].isoformat(), k, c, dc, cum / avg, rise, e, x1 / e - 1,
                            b[min(k + 2, 6)][3] / e - 1, xc / e - 1, b[k + 1][1] / e - 1))
    return out

P = B + "/h1_snap.json"
if not os.path.exists(P):
    json.dump(snapshots(), open(P, "w"))
S = json.load(open(P))
# fields: sym date k close daychg rvol rise entry r60 r120 rclose mfe(high of next bar)
print("in-play hourly snapshots:", len(S), " stocks:", len({s[0] for s in S}), " days:", len({s[1] for s in S}),
      " %s .. %s" % (min(s[1] for s in S), max(s[1] for s in S)))

def pick(rv, rise, extra=lambda s: True):
    seen = set(); out = []
    for s in S:
        if s[5] >= rv and s[6] >= rise and extra(s) and (s[0], s[1]) not in seen:
            seen.add((s[0], s[1])); out.append(s)
    return out

def st(tr, col=8, side=-1, cost=COST):
    if len(tr) < 5: return "n=%4d" % len(tr)
    r = np.array([side * s[col] - 2 * cost for s in tr])
    by = collections.defaultdict(list)
    for s, x in zip(tr, r): by[s[1]].append(x)
    dr = np.array([np.mean(v) for v in by.values()])
    t = dr.mean() / (dr.std(ddof=1) / math.sqrt(len(dr))) if len(dr) > 2 and dr.std() > 0 else 0
    return "n=%5d %+6.2f%% w%3.0f%% t%+5.1f" % (len(r), r.mean() * 100, (r > 0).mean() * 100, t)

def q(d): return d[:4] + "Q%d" % ((int(d[5:7]) - 1) // 3 + 1)
quarters = sorted({q(s[1]) for s in S})

print("\n== A. Grid, SHORT, hold 60 min, %d bps/side (all ~3 years)" % (COST * 1e4))
for rv in (2, 3, 5):
    print("  " + "  ".join("rvol>=%d rise>=%2d%%: %s" % (rv, r * 100, st(pick(rv, r))) for r in (.03, .05, .10)))

base = pick(3, .05)
print("\n== B. Base rule (rvol>=3, hour rise>=5%%) by quarter, SHORT 60 min")
pos = 0
for qq in quarters:
    tr = [s for s in base if q(s[1]) == qq]
    line = st(tr)
    if len(tr) >= 5 and np.mean([-s[8] - 2 * COST for s in tr]) > 0: pos += 1
    print("  %s  %s" % (qq, line))
print("  profitable quarters: %d / %d" % (pos, len(quarters)))
print("\n== C. Base rule by exit (SHORT) and the LONG mirror")
for col, nm in ((8, "60 min"), (9, "120 min"), (10, "to close")):
    print("  %-8s SHORT %s   | LONG (chase) %s" % (nm, st(base, col, -1), st(base, col, 1)))
print("\n== D. Cost sensitivity (SHORT 60 min):", "  ".join("%d bps: %s" % (c * 1e4, st(base, 8, -1, c)) for c in (.001, .002, .004, .006)))
print("\n== E. Splits")
for nm, f in (("price < $5", lambda s: s[3] < 5), ("price >= $5", lambda s: s[3] >= 5),
              ("stock UP >= 10% on day", lambda s: s[4] >= .1), ("stock DOWN >= 10% on day (SSR)", lambda s: s[4] <= -.1),
              ("up >= 30% on day", lambda s: s[4] >= .3), ("signal 10:30", lambda s: s[2] == 0), ("signal after 12:30", lambda s: s[2] >= 3)):
    print("  %-32s %s" % (nm, st([s for s in base if f(s)])))
r = np.array([-s[8] - 2 * COST for s in base])
print("\n== F. Tails: median %+.2f%%  5th pct %+.1f%%  1st pct %+.1f%%  worst %+.1f%%  best %+.1f%%" % (
    np.median(r) * 100, np.percentile(r, 5) * 100, np.percentile(r, 1) * 100, r.min() * 100, r.max() * 100))
print("   worst 5:", ["%s %s %+.0f%%" % (s[0], s[1], (-s[8] - 2 * COST) * 100) for s in sorted(base, key=lambda s: -s[8])[:5]])
print("   share where the next hour's HIGH was >= +20%% above entry (squeeze risk for a stop): %.1f%%" % (100 * np.mean([s[11] >= .2 for s in base])))
# equity: $1,000 per trade, all trades
by = collections.defaultdict(float)
for s, x in zip(base, r): by[s[1][:7]] += 1000 * x
eq = np.cumsum([by[m] for m in sorted(by)])
dd = (eq - np.maximum.accumulate(eq)).min()
print("\n== G. $1,000 per trade, every signal: total $%.0f over %d trades, %d months; worst drawdown $%.0f; losing months %d / %d" % (
    eq[-1], len(base), len(by), dd, sum(1 for m in by if by[m] < 0), len(by)))
