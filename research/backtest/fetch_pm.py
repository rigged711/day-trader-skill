"""Fair pre-market universe: 5-minute pre-market bars (4:00-9:30 ET) for every stock with a prior close of $1-20
and prior-day volume >= 200k shares, every day since Jan 2024. Stock-days that traded >= 10% above the prior close
before 9:25 get full 1-minute bars (if not already downloaded)."""
import json, os, time, collections, datetime
exec(open("fetch_alpaca.py").read().split("syms = sorted")[0])
daily = json.load(open("alp/daily.json"))
def et_off(d):
    y = int(d[:4]); dt = datetime.date.fromisoformat(d)
    m3 = datetime.date(y, 3, 1); s2 = m3 + datetime.timedelta(days=(6 - m3.weekday()) % 7 + 7)
    n1 = datetime.date(y, 11, 1); s1 = n1 + datetime.timedelta(days=(6 - n1.weekday()) % 7)
    return 4 if s2 <= dt < s1 else 5
uni = collections.defaultdict(dict)   # date -> sym -> prev close
for s, R in daily.items():
    for i in range(1, len(R)):
        if R[i][0] >= "2024-01-02" and 1 <= R[i - 1][4] < 20 and R[i - 1][5] >= 2e5: uni[R[i][0]][s] = R[i - 1][4]
print("universe stock-days:", sum(map(len, uni.values())), flush=True)
movers = collections.defaultdict(list)
for n, d in enumerate(sorted(uni)):
    f = "alp/pm5/%s.json" % d
    if not os.path.exists(f):
        off = et_off(d); ss = sorted(uni[d]); got = {}
        st = "%sT%02d:00:00Z" % (d, 4 + off); en = "%sT%02d:25:00Z" % (d, 9 + off)
        for i in range(0, len(ss), 200):
            got.update(bars(ss[i:i + 200], "5Min", st, en)); time.sleep(0.31)
        hits = {s: [[b["t"][11:16], b["h"], b["c"], b["v"]] for b in v] for s, v in got.items()
                if max(b["h"] for b in v) >= uni[d][s] * 1.10}
        json.dump(hits, open(f, "w"))
    hits = json.load(open(f)); movers[d] = sorted(hits)
    if n % 50 == 0: print("pm day", n, d, len(hits), flush=True)
print("pre-market movers (>=10% before 9:25):", sum(map(len, movers.values())), flush=True)
for n, d in enumerate(sorted(movers)):
    f = "alp/m1/%s.json" % d; have = json.load(open(f)) if os.path.exists(f) else {}
    need = [s for s in movers[d] if s not in have]
    if not need: continue
    got = {}
    for i in range(0, len(need), 50):
        got.update(bars(need[i:i + 50], "1Min", d + "T08:00:00Z", d + "T21:00:00Z")); time.sleep(0.31)
    have.update({s: [[b["t"][11:16], b["o"], b["h"], b["l"], b["c"], b["v"]] for b in v] for s, v in got.items()})
    json.dump(have, open(f, "w"))
    if n % 50 == 0: print("1min extra day", n, d, len(need), flush=True)
print("DONE", flush=True)
