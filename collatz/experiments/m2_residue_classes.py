"""Milestone 2: which residue classes r mod 2^m provably drop below their start?

Method (symbolic, exact integer arithmetic):
  Write n = 2^m * k + r. Track the value after each step as A*k + B.
  Start: A = 2^m, B = r.
  - The parity of A*k + B is known for every k only while A is even; then it equals B's parity.
  - even step: (A, B) -> (A/2, B/2)      odd step: (A, B) -> (3A, 3B+1)
  - If A becomes odd, the parity now depends on k: the class is UNDECIDED at this m.
  - The class DROPS at step j if A_j < 2^m and B_j <= r. Then for every k >= 1:
        A_j*k + B_j  <  2^m*k + r   (since A_j*k < 2^m*k and B_j <= r).
This script only *finds* the classes and the step counts. The real proofs are the
Lean theorems generated from this data (gen_lean_m2.py), which Lean checks itself.
The brute-force cross-check below is "verified up to N", not a proof.
"""
from fractions import Fraction


def T(n: int) -> int:
    return n // 2 if n % 2 == 0 else 3 * n + 1


def analyze(r: int, m: int):
    """Return ('drop', j, path) or ('undecided', steps, path). path = list of (A, B)."""
    M = 2 ** m
    A, B = M, r
    path = [(A, B)]
    j = 0
    while A % 2 == 0:
        if B % 2 == 0:
            A, B = A // 2, B // 2
        else:
            A, B = 3 * A, 3 * B + 1
        j += 1
        path.append((A, B))
        if A < M and B <= r:
            return ("drop", j, path)
    return ("undecided", j, path)


def coverage_table(max_m: int = 10):
    rows = []
    for m in range(1, max_m + 1):
        M = 2 ** m
        covered = [r for r in range(M) if analyze(r, m)[0] == "drop"]
        rows.append((m, M, len(covered), Fraction(len(covered), M)))
    return rows


def brute_force_check(max_m: int = 10, N: int = 200_000) -> int:
    """For every class that 'drops' at step j, check T^j(n) < n for all n = 2^m k + r, 1 <= k, n <= N."""
    failures = 0
    for m in range(1, max_m + 1):
        M = 2 ** m
        for r in range(M):
            res = analyze(r, m)
            if res[0] != "drop":
                continue
            j = res[1]
            A, B = res[2][-1]
            for n in range(M + r, N + 1, M):
                x = n
                for _ in range(j):
                    x = T(x)
                k = (n - r) // M
                if x != A * k + B or not x < n:
                    failures += 1
    return failures


if __name__ == "__main__":
    print(" m   2^m  classes that drop   fraction   still undecided")
    for m, M, c, f in coverage_table(10):
        print(f"{m:2d} {M:5d}  {c:6d}            {float(f):7.4%}   {M - c:4d} ({float(1 - f):.4%})")

    print("\nUndecided classes mod 16:", [r for r in range(16) if analyze(r, 4)[0] != "drop"])
    print("Undecided classes mod 32:", [r for r in range(32) if analyze(r, 5)[0] != "drop"])

    print("\nBrute-force cross-check (verified up to n = 200,000, k >= 1):",
          brute_force_check(10, 200_000), "failures")
