"""Independent cross-check of milestone 2 (does not reuse the symbolic code).

For each r < 1024, pick 40 random huge n = 1024k + r (k ~ 10^30) and run T directly
until the value first drops below n (the 'stopping time'). For a class that the symbolic
method marks as dropping at step j, every huge sample should stop at exactly step j.
For an undecided class, the stopping time should depend on k (vary between samples).
This is evidence only ("verified on samples"), not a proof.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from m2_residue_classes import analyze  # only used for the comparison at the end


def T(n):
    return n // 2 if n % 2 == 0 else 3 * n + 1


def stopping_time(n, cap=10_000):
    x, j = n, 0
    while True:
        x, j = T(x), j + 1
        if x < n:
            return j
        if j > cap:
            return None


random.seed(1)
M, mismatches, und_const = 1024, 0, []
for r in range(M):
    times = {stopping_time(M * random.randrange(10**29, 10**30) + r) for _ in range(40)}
    sym = analyze(r, 10)
    if sym[0] == "drop":
        if times != {sym[1]}:
            mismatches += 1
    elif len(times) == 1:
        und_const.append(r)
print("covered classes whose huge samples did not all stop at the predicted step:", mismatches)
print("undecided classes whose samples all had the same stopping time:", und_const)
