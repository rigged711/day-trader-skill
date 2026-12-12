exec(open("r30.py").read().split('if __name__')[0])
d = "2026-12-11"; M = json.load(open("alp/m1/%s.json" % d))
hm = lambda i: "%02d:%02d" % (4 + i // 60, i % 60)
for s, a, b in (("YSXT", 248, 300), ("XTLB", O - 3, O + 30)):
    A = ff(grid(M[s], d)); e9 = ema(A[:, 3], 9)
    print(s)
    for i in range(a, b): print(" ", hm(i), "o %.2f h %.2f l %.2f c %.2f v %6d e9 %.2f" % (A[i, 0], A[i, 1], A[i, 2], A[i, 3], np.nan_to_num(A[i, 4]), e9[i]))
