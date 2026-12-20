"""Milestone 3: why the hard classes (4k+3, then mod 16, mod 32, ...) resist.

Everything here is EXPERIMENT ("verified up to N" / "observed"), except where it points
to a Lean theorem in proofs/Collatz/Milestone3.lean.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from m2_residue_classes import T, analyze  # noqa: E402


def show_path(r, m):
    status, j, path = analyze(r, m)
    M = 2 ** m
    A, B = path[-1]
    o = sum(1 for (a, b), (a2, _) in zip(path, path[1:]) if a2 > a)  # odd steps multiply A by 3
    e = sum(1 for (a, b), (a2, _) in zip(path, path[1:]) if a2 < a)
    print(f"  {M}k+{r}: {status} after {j} steps, now {A}k+{B};"
          f" 3^{o}/2^{e} = {3**o / 2**e:.3f} (drop needs < 1)")


def part1_paths():
    print("1) Symbolic paths of the undecided classes (where the residue information runs out)")
    for m in (2, 3, 4, 5):
        und = [r for r in range(2 ** m) if analyze(r, m)[0] != "drop"]
        print(f" mod {2**m}: undecided = {und}")
        for r in und:
            show_path(r, m)


def part2_minus_one_class():
    print("\n2) The class n = 2^m k - 1 (Lean: minus_one_class): after 2m steps it is 3^m k - 1.")
    print("   Observed: every value in between is also >= n (checked below for k=1..2000, m=1..20).")
    bad = 0
    for m in range(1, 21):
        for k in range(1, 2001):
            n = 2 ** m * k - 1
            x = n
            for _ in range(2 * m):
                x = T(x)
                if x < n:
                    bad += 1
            assert x == 3 ** m * k - 1
    print(f"   cases where some intermediate value went below n: {bad}")
    for m in (2, 4, 8, 16):
        print(f"   m={m:2d}: growth factor after 2m steps ≈ (3/2)^m = {1.5**m:,.1f}")


def shortcut_parity_vector(n, m):
    """Parity of n, U(n), U(U(n)), ... where U(x) = x/2 or (3x+1)/2 (an odd step + its forced halving)."""
    v = []
    for _ in range(m):
        b = n % 2
        v.append(b)
        n = (3 * n + 1) // 2 if b else n // 2
    return tuple(v)


def part3_parity_bijection(max_m=16):
    print("\n3) Every pattern of odd/even steps happens, in exactly one class mod 2^m.")
    print("   (The first m 'shortcut' parities of n depend only on n mod 2^m, and all 2^m")
    print("    patterns occur — a theorem of Terras/Everett; here only VERIFIED for m <= %d.)" % max_m)
    ok = True
    for m in range(1, max_m + 1):
        M = 2 ** m
        vecs = {shortcut_parity_vector(r, m) for r in range(M)}
        same = all(shortcut_parity_vector(r, m) == shortcut_parity_vector(r + 7 * M, m) for r in range(0, M, max(1, M // 64)))
        ok &= len(vecs) == M and same
    print(f"   bijection holds for m = 1..{max_m}: {ok}")
    print("   So the all-odd pattern (class 2^m - 1, the worst case) exists at every m:")
    print("   NO finite modulus can make every class drop.")


def undecided_by_dp(m):
    """Count parity patterns of length m whose running 3^(#odd) stays > 2^(#steps) at every prefix.
    Independent of analyze(): pure counting of patterns."""
    counts = {0: 1}  # number of odd steps so far -> number of patterns still undecided
    for e in range(1, m + 1):
        new = {}
        for o, c in counts.items():
            for o2 in (o, o + 1):  # this step even (no new odd) or odd
                if 3 ** o2 > 2 ** e:
                    new[o2] = new.get(o2, 0) + c
        counts = new
    return sum(counts.values())


def undecided_by_tree(max_m):
    """Count undecided classes by refining only undecided classes (r -> r, r + 2^m)."""
    out, live = [], [0, 1]
    for m in range(1, max_m + 1):
        live = [r for r in live if analyze(r, m)[0] != "drop"]
        out.append(len(live))
        live = [x for r in live for x in (r, r + 2 ** m)]
    return out


def part4_counts():
    print("\n4) How fast does the undecided share shrink?")
    tree = undecided_by_tree(24)
    print("    m   undecided (symbolic)   (pattern count)   share of numbers")
    for m in range(1, 41):
        dp = undecided_by_dp(m)
        sym = tree[m - 1] if m <= len(tree) else None
        flag = "" if sym is None or sym == dp else "  <-- MISMATCH"
        print(f"   {m:2d}   {str(sym) if sym is not None else '-':>12}   {dp:>18,}   {dp / 2**m:9.4%}{flag}")
    print("   (symbolic count computed to m=24; pattern count is an independent method, run to m=40)")


def stopping_time(n):
    x, j = n, 0
    while x >= n:
        x, j = T(x), j + 1
    return j


def part5_stopping_times(N=10**6):
    print(f"\n5) Stopping time (steps until first value < n), all 1 < n <= {N:,} (VERIFIED range only):")
    by_res = {1: [], 3: []}
    records, best = [], 0
    for n in range(2, N + 1):
        s = stopping_time(n)
        if n % 4 in by_res:
            by_res[n % 4].append(s)
        if s > best:
            best = s
            records.append((n, s))
    for r, v in by_res.items():
        print(f"   n = 4k+{r}: mean {sum(v)/len(v):6.2f}, max {max(v)}")
    print("   record holders (n, stopping time):", records)
    print("   every record holder after n=2 is 3 mod 4:", all(n % 4 == 3 for n, _ in records[1:]))


def part6_heuristic():
    print("\n6) The 'random coin' heuristic (NOT a proof):")
    print("   one shortcut step multiplies by about 3/2 (odd) or 1/2 (even).")
    print(f"   If odd/even were fair coin flips, the average log-change per step would be")
    print(f"   (log(3/2) + log(1/2))/2 = log(3/4)/2 = {math.log(0.75)/2:.4f}  (< 0, so 'shrinks on average').")
    print("   Each class mod 2^m pins down m coin flips exactly; after that the flips depend on")
    print("   higher bits of n, which no fixed modulus controls. The danger is the rare long run of")
    print("   'odd' flips — and part 3 shows such runs exist for every length.")


if __name__ == "__main__":
    part1_paths()
    part2_minus_one_class()
    part3_parity_bijection()
    part4_counts()
    part5_stopping_times()
    part6_heuristic()
