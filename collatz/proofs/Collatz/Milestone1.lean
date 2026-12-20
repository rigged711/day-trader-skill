/-
Milestone 1: numbers of the form n = 4k+1 (k ≥ 1) drop below n within 3 steps.

Uses only core Lean (no Mathlib needed for this file).
-/

namespace Collatz

/-- One Collatz step: halve if even, otherwise 3n+1. -/
def T (n : Nat) : Nat := if n % 2 = 0 then n / 2 else 3 * n + 1

theorem T_even {n : Nat} (h : n % 2 = 0) : T n = n / 2 := by
  simp [T, h]

theorem T_odd {n : Nat} (h : n % 2 = 1) : T n = 3 * n + 1 := by
  simp [T, h]

/-- Sanity check that `T` is the function we mean, on concrete inputs. -/
example : T 5 = 16 ∧ T 16 = 8 ∧ T 8 = 4 ∧ T 7 = 22 := by decide

/-- The three steps written out: 4k+1 → 12k+4 → 6k+2 → 3k+1 (for every k, including 0). -/
theorem T3_four_k_add_one (k : Nat) : Nat.iterate T 3 (4 * k + 1) = 3 * k + 1 := by
  have h1 : T (4 * k + 1) = 12 * k + 4 := by
    rw [T_odd (by omega)]; omega
  have h2 : T (12 * k + 4) = 6 * k + 2 := by
    rw [T_even (by omega)]; omega
  have h3 : T (6 * k + 2) = 3 * k + 1 := by
    rw [T_even (by omega)]; omega
  show T (T (T (4 * k + 1))) = 3 * k + 1
  rw [h1, h2, h3]

/-- **Milestone 1.** If n = 4k+1 with k ≥ 1, then after 3 steps the value is below n. -/
theorem drops_after_three (k : Nat) (hk : 1 ≤ k) : Nat.iterate T 3 (4 * k + 1) < 4 * k + 1 := by
  rw [T3_four_k_add_one]; omega

/-- The same fact phrased as "within 3 steps": some j ≤ 3 has Nat.iterate T j n < n. -/
theorem drops_within_three (n : Nat) (hn : n % 4 = 1) (hpos : 5 ≤ n) :
    ∃ j, j ≤ 3 ∧ Nat.iterate T j n < n := by
  refine ⟨3, Nat.le_refl 3, ?_⟩
  have hn' : n = 4 * (n / 4) + 1 := by omega
  rw [hn']
  exact drops_after_three (n / 4) (by omega)

/-- The hypothesis k ≥ 1 is really needed: for k = 0 (n = 1) we come back to 1, not below. -/
theorem k_zero_fails : ¬ (Nat.iterate T 3 (4 * 0 + 1) < 4 * 0 + 1) := by decide

end Collatz

#print axioms Collatz.T3_four_k_add_one
#print axioms Collatz.drops_after_three
#print axioms Collatz.drops_within_three
#print axioms Collatz.k_zero_fails
