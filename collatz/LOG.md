# Collatz research log

Legend:
- **PROVED (Lean)**: machine-checked proof for *all* n in scope; `#print axioms` output recorded.
- **VERIFIED up to N**: checked by computer for finitely many cases only. Not a proof.
- **OBSERVED**: a pattern seen in data, with no proof.

None of the results below says anything about whether the full Collatz conjecture is true.

---

## Setup (2026-12-20)

- Lean 4 toolchain `v4.38.0-rc2` installed with elan (taken from GitHub releases, because
  release.lean-lang.org is blocked in this cloud environment).
- Mathlib is cloned in `proofs/.lake/packages/mathlib`, but its prebuilt cache host
  (cache.mathlib.org) is blocked, so Mathlib is not built. Milestone 1 uses only core Lean,
  so it did not need Mathlib.
- Rules: no `sorry` / `admit` / new `axiom` / `native_decide`. After each theorem, run
  `#print axioms`; the only allowed axioms are `propext`, `Classical.choice`, `Quot.sound`.

## Milestone 1: n = 4k+1 drops below n within 3 steps

**Definition used.** `T(n) = n/2` if n is even, `3n+1` if n is odd (`proofs/Collatz/Milestone1.lean`).
Sanity check in Lean, run with `decide`: T 5 = 16, T 16 = 8, T 8 = 4, T 7 = 22.

**The algebra.** If n = 4k+1:
1. n is odd (4k is even, plus 1), so T gives 3(4k+1)+1 = 12k+4.
2. 12k+4 = 2(6k+2) is even, so T gives 6k+2.
3. 6k+2 = 2(3k+1) is even, so T gives 3k+1.
Then 3k+1 < 4k+1 exactly when k > 0. So for k ≥ 1 the value after 3 steps is below n.
Roughly, it ends at 3/4 of where it started.

**PROVED (Lean)**, in `proofs/Collatz/Milestone1.lean`:
- `T3_four_k_add_one`: for every k, T(T(T(4k+1))) = 3k+1.
- `drops_after_three`: for every k ≥ 1, T(T(T(4k+1))) < 4k+1.
- `drops_within_three`: for every n with n mod 4 = 1 and n ≥ 5, there is some j ≤ 3 with Tʲ(n) < n.
- `k_zero_fails`: the k ≥ 1 hypothesis is necessary (n = 1 goes 1 → 4 → 2 → 1, which is not below 1).

`#print axioms` output:
```
'Collatz.T3_four_k_add_one' depends on axioms: [propext, Classical.choice, Quot.sound]
'Collatz.drops_after_three' depends on axioms: [propext, Classical.choice, Quot.sound]
'Collatz.drops_within_three' depends on axioms: [propext, Classical.choice, Quot.sound]
'Collatz.k_zero_fails' does not depend on any axioms
```
A text search of `proofs/` finds no `sorry`, `admit`, `axiom` or `native_decide`.

**VERIFIED up to k = 1,000,000** (`experiments/m1_four_k_plus_one.py`): T³(4k+1) = 3k+1 < 4k+1.
This is an independent cross-check of the Lean statement, not part of the proof.

**Limits.** This covers 1/4 of all positive integers. It does NOT show those numbers reach 1.
It shows only that each one eventually reaches a *smaller* number. That helps only if every
smaller number is already known to reach 1, which is the argument we would need for *all*
residue classes, and it does not exist. Even numbers drop in 1 step, so with this result
3/4 of numbers provably drop. The remaining 1/4 (n = 4k+3) is where the difficulty lives.
