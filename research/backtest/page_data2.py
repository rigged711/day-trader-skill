"""Page datasets for the later rounds: Momentum filters (mom2), the pick model (runner), runner anatomy,
morning gap-and-go and pre-market trading. Reads each script's saved results; appends to rounds.json."""
import json, numpy as np, os
me = open(os.path.abspath(__file__)).read()
meta = lambda *extra: [{"label": "page_data2.py", "value": me, "type": "code", "lang": "python"}, *extra]
def first(fname, a, b, lab):
    z = json.load(open(fname)); top = z[0]
    both = sum(1 for v in z if v[a]["avg"] > 0 and v[b]["avg"] > 0)
    top10 = sum(1 for v in z[:10] if v[b]["avg"] > 0)
    return dict(versions=len(z), both_positive=both, top10_held=top10, pick=lab(top["key"]),
                first_avg_pct=round(100 * top[a]["avg"], 2), first_trades=int(top[a]["n"]),
                second_avg_pct=round(100 * top[b]["avg"], 2), second_trades=int(top[b]["n"]), second_win_pct=round(100 * top[b]["win"]))
latest = []
m2 = first("mom2.json", "dev", "hold", lambda k: "%s, exit %s%s%s%s, gap %s" % (k[0], k[1], ", IWM trend" if k[2] else "", ", green day" if k[3] else "", ", closed near high" if k[4] else "", k[5]))
latest.append(dict(order=1, test="Momentum screener + filters to skip bad trades", data="Hourly, 2,257 picks; chosen on 2024-25, checked on 2026", **m2))
latest.append(dict(order=2, test="A model that learns which picks run (SEC offerings and news filings, momentum, first hour)", data="Hourly, 2,257 picks; retrained monthly, checked on 2025 and 2026",
                   versions=24, both_positive=0, top10_held=None, pick="Best 2026 line: 10:30 entry, 'trade wins' model, strongest days",
                   first_avg_pct=-1.58, first_trades=56, second_avg_pct=1.17, second_trades=70, second_win_pct=53))
gg = first("gapgo.json", "a", "b", lambda k: "gap >= %d%%, %s, %s, exit %s, %d a day" % (k[0] * 100, k[2], k[3], k[4], k[5]))
latest.append(dict(order=3, test="Morning gap-and-go: 5 entries, 6 exits, 4 rankings", data="5-min, ~1,000 small caps, 55 sessions; first half vs second half", **gg))
pm = first("premarket.json", "a", "b", lambda k: "up >= %d%% from %s, %s, exit %s, %d a day" % (k[0] * 100, k[2][5:], k[3], k[4], k[6]))
latest.append(dict(order=4, test="Buying inside the pre-market (4:00-9:25)", data="5-min with pre-market, ~1,000 small caps, 58 sessions; first half vs second half", **pm))
json.dump({"rows": latest, "meta": meta({"label": "Inputs", "value": "mom2.json, gapgo.json, premarket.json (runner.py printed output for row 2)"})}, open("page/latest.json", "w"))
# runner anatomy, recomputed here
D = json.load(open("daily3y.json")); P = json.load(open("screener_picks.json")); on = {(p["sym"], p["d"]) for p in P}
ev = []; gaps = []
for s, R in D.items():
    if s in ("SPY", "QQQ", "IWM"): continue
    for i in range(21, len(R)):
        d, o, p1030, p1530, c, v, h, l = R[i]; pc = R[i - 1][4]
        if not (0.5 <= pc < 20) or not o: continue
        if o / pc - 1 > 5: continue                    # > +500% gaps are almost all reverse splits
        if h / pc - 1 >= 1.0: ev.append((o / pc - 1, (s, d) in on, c / o - 1))
        if o / pc - 1 >= 0.30 and v * c >= 2e6: gaps.append(c / o - 1)
ev = np.array(ev, float); gaps = np.array(gaps)
facts = [dict(order=1, fact="Days a stock under $20 traded 100% above its prior close", value="{:,}".format(len(ev)), note="3 years, all listed stocks; gaps over +500% left out as likely reverse splits"),
         dict(order=2, fact="Of those, on Momentum's screener the night before", value="%.0f%%" % (100 * ev[:, 1].mean()), note="%d days" % ev[:, 1].sum()),
         dict(order=3, fact="Typical gap at the open on those days", value="+%.0f%%" % (100 * np.median(ev[:, 0])), note="much of the move happens before 9:30"),
         dict(order=4, fact="Buying every liquid +30% gap-up at the open, selling at the close", value="%+.1f%%" % (100 * gaps.mean()), note="average trade over %s gap-ups; typical trade %+.1f%%" % ("{:,}".format(len(gaps)), 100 * np.median(gaps)))]
json.dump({"rows": facts, "meta": meta({"label": "Inputs", "value": "daily3y.json, screener_picks.json"})}, open("page/runner_facts.json", "w"))
# extend the rounds table
r = json.load(open("page/rounds.json")); rows = [x for x in r["rows"] if x["order"] <= 8]
rows += [dict(order=9, round="Momentum selective, round 2: market trend, green day, close near high, gap size, trailing stop", data="Hourly, 2,257 picks", combos=m2["versions"], held_up=m2["both_positive"], script="momentum/mom2.py"),
         dict(order=10, round="Model that learns which picks run, with SEC offering and news filings", data="Hourly, 2,257 picks, walk-forward", combos=24, held_up=0, script="momentum/runner.py"),
         dict(order=11, round="Morning gap-and-go", data="5-min, ~1,000 small caps, 55 sessions", combos=gg["versions"], held_up=gg["both_positive"], script="gapgo.py"),
         dict(order=12, round="Buying in the pre-market", data="5-min with pre-market, 58 sessions", combos=pm["versions"], held_up=pm["both_positive"], script="premarket.py")]
r["rows"] = rows; r["meta"] = r["meta"] + [{"label": "page_data2.py (rows 9-12)", "value": me, "type": "code", "lang": "python"}]
json.dump(r, open("page/rounds.json", "w"))
for x in latest: print(x)
for x in facts: print(x)
print(sum(x["combos"] for x in rows), "versions in all")
