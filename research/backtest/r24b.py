exec(open("r24.py").read().split("show(\"every")[0])
T = hot(top, lambda x: x["vw"]); r = np.array([x for d, x in T])
w = r[r > 0]; l = r[r <= 0]
print("trades", len(r), "win", round(100 * len(w) / len(r)), "avg win", round(100 * w.mean(), 1), "avg loss", round(100 * l.mean(), 1), "best", round(100 * r.max(), 1), "worst", round(100 * r.min(), 1))
s = 0; m = 0
for x in r: s = s + 1 if x <= 0 else 0; m = max(m, s)
print("longest losing streak", m, "t", round(r.mean() / r.std() * len(r) ** .5, 1))
print("signals per year", {y: sum(d[:4] == y for d, _ in T) for y in ("2022","2023","2024","2025","2026")})
for f in (0.1, 0.2, 0.4):
    for lo, hi in (("2022", "2024"), ("2024", "2027"), ("2022", "2027")):
        eq = 25000; pk = eq; dd = 0
        for d, x in T:
            if lo <= d < hi: eq *= 1 + f * x; pk = max(pk, eq); dd = min(dd, eq / pk - 1)
        print("size", f, lo, hi, round(eq), round(100 * dd))
