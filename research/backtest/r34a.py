"""Round 34 analysis: one- and two-feature rules on the A+ trades. Cut points are terciles of 2024-25.
Pick on 2024-25 by t-statistic (one rule: 150+ trades, two rules: 100+), then read 2026 and 2022-23."""
import pickle, itertools, numpy as np
T = pickle.load(open("r34.pkl", "rb"))
F = ("gap", "price", "dvol", "mins", "risk", "depth", "pblen", "run", "vw", "pmh", "rvol")
dev = [t for t in T if "2024" <= t["d"] < "2026"]
R = {}
for f in F:
    a = np.array([t[f] for t in dev if not np.isnan(t[f])]); q1, q2 = np.percentile(a, [33.3, 66.7])
    R["%s < %.3g" % (f, q1)] = (lambda f, q: lambda t: t[f] < q)(f, q1)
    R["%s < %.3g" % (f, q2)] = (lambda f, q: lambda t: t[f] < q)(f, q2)
    R["%s > %.3g" % (f, q1)] = (lambda f, q: lambda t: t[f] > q)(f, q1)
    R["%s > %.3g" % (f, q2)] = (lambda f, q: lambda t: t[f] > q)(f, q2)
R["5-min 9>20"] = lambda t: t["trend5"]; R["5-min 9<=20"] = lambda t: not t["trend5"]
R["first setup"] = lambda t: t["i"] == 0
def st(ts, key="R1.5"):
    a = np.array([t[key] for t in ts])
    return (len(a), a.mean(), a.mean() / a.std() * len(a) ** .5) if len(a) > 2 else (len(a), 0, 0)
def show(name, f, key="R1.5"):
    s = []
    for nm, lo, hi in (("24-25", "2024", "2026"), ("2026", "2026", "2027"), ("22-23", "2022", "2024")):
        n, m, t = st([x for x in T if lo <= x["d"] < hi and f(x)], key); s.append("%s n=%4d %+.2fR t%4.1f" % (nm, n, m, t))
    yrs = " ".join("%+.2f" % st([x for x in T if x["d"][:4] == y and f(x)], key)[1] for y in ("2022", "2023", "2024", "2025", "2026"))
    print("  %-44s %s | yrs %s" % (name, " | ".join(s), yrs))
show("all A+ (gap 30%+, up to 3/stock)", lambda t: True)
one = sorted(((st([t for t in dev if f(t)])[2], n) for n, f in R.items() if st([t for t in dev if f(t)])[0] >= 150), reverse=True)
print("\nOne rule, top 8 on 2024-25:")
for t, n in one[:8]: show(n, R[n])
two = []
for a, b in itertools.combinations(R, 2):
    if a.split()[0] == b.split()[0]: continue
    f = (lambda fa, fb: lambda t: fa(t) and fb(t))(R[a], R[b]); n, m, t = st([x for x in dev if f(x)])
    if n >= 100: two.append((t, a + " & " + b, f))
two.sort(key=lambda x: -x[0]); print("\nTwo rules, top 10 on 2024-25 (of %d):" % len(two))
for t, n, f in two[:10]: show(n, f)
print("\nPick (top two-rule) at other targets:"); t, n, f = two[0]
for k in ("R1.0", "R2.0"): show(n + " " + k, f, k)
