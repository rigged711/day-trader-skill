/-
Milestone 3: why the hard classes resist.

Main result: for EVERY m and every k ≥ 1,
    T^(2m) (2^m · k − 1) = 3^m · k − 1.
So the class n ≡ −1 (mod 2^m) — e.g. 4k+3, 8k+7, 16k+15, ... — ends up multiplied by roughly
(3/2)^m after 2m steps. (Lean proves only the value at step 2m; that the intermediate values also
stay above n is observed in experiments/m3_hard_cases.py, not proved here.)
-/
import Collatz.Milestone1

namespace Collatz

theorem iterate_two_more (j x : Nat) :
    Nat.iterate T (j + 2) x = T (T (Nat.iterate T j x)) := rfl

/-- Two steps from an odd number of the form 2P − 1 (P ≥ 1): 2P−1 → 6P−2 → 3P−1. -/
theorem two_steps_odd (P : Nat) (hP : 1 ≤ P) : T (T (2 * P - 1)) = 3 * P - 1 := by
  have h1 : T (2 * P - 1) = 6 * P - 2 := by rw [T_odd (by omega)]; omega
  have h2 : T (6 * P - 2) = 3 * P - 1 := by rw [T_even (by omega)]; omega
  rw [h1, h2]

/-- **Milestone 3, main theorem.** For all m and all k ≥ 1: T^(2m)(2^m·k − 1) = 3^m·k − 1. -/
theorem minus_one_class (m : Nat) : ∀ k, 1 ≤ k →
    Nat.iterate T (2 * m) (2 ^ m * k - 1) = 3 ^ m * k - 1 := by
  induction m with
  | zero => intro k _; simp [Nat.iterate]
  | succ m ih =>
    intro k hk
    have e1 : 2 ^ (m + 1) * k = 2 ^ m * (2 * k) := by
      rw [Nat.pow_succ, Nat.mul_assoc, Nat.mul_comm 2 k]
    have e2 : 3 ^ m * (2 * k) = 2 * (3 ^ m * k) := by
      rw [Nat.mul_left_comm]
    have e3 : 3 ^ (m + 1) * k = 3 * (3 ^ m * k) := by
      rw [Nat.pow_succ, Nat.mul_assoc, Nat.mul_left_comm]
    have hpos : 1 ≤ 3 ^ m * k := Nat.mul_pos (Nat.pow_pos (by decide)) hk
    rw [show 2 * (m + 1) = 2 * m + 2 by omega, iterate_two_more, e1,
        ih (2 * k) (by omega), e2, two_steps_odd _ hpos, e3]

/-- Consequence: after those 2m steps the value is at least the start (strictly larger once m ≥ 1). -/
theorem minus_one_class_grows (m k : Nat) (hk : 1 ≤ k) (hm : 1 ≤ m) :
    2 ^ m * k - 1 < Nat.iterate T (2 * m) (2 ^ m * k - 1) := by
  rw [minus_one_class m k hk]
  have h23 : 2 ^ m < 3 ^ m := Nat.pow_lt_pow_left (by decide) (by omega)
  have : 2 ^ m * k < 3 ^ m * k := Nat.mul_lt_mul_of_pos_right h23 hk
  have : 1 ≤ 2 ^ m * k := Nat.mul_pos (Nat.pow_pos (by decide)) hk
  omega

/-- The 4k+3 case (m = 2, written with k+1 so that 4(k+1) − 1 = 4k+3), matching the quiz answer:
    4k+3 → 12k+10 → 6k+5, and after 4 steps in total, 9k+8 — still bigger than 4k+3. -/
theorem four_k_three (k : Nat) :
    Nat.iterate T 2 (4 * k + 3) = 6 * k + 5 ∧ Nat.iterate T 4 (4 * k + 3) = 9 * k + 8 := by
  have h := minus_one_class 2 (k + 1) (by omega)
  refine ⟨?_, ?_⟩
  · show T (T (4 * k + 3)) = 6 * k + 5
    have h1 : T (4 * k + 3) = 12 * k + 10 := by rw [T_odd (by omega)]; omega
    have h2 : T (12 * k + 10) = 6 * k + 5 := by rw [T_even (by omega)]; omega
    rw [h1, h2]
  · have e : 2 ^ 2 * (k + 1) - 1 = 4 * k + 3 := by simp [Nat.pow_succ]; omega
    have e' : 3 ^ 2 * (k + 1) - 1 = 9 * k + 8 := by simp [Nat.pow_succ]; omega
    rw [e, e'] at h; exact h

end Collatz

#print axioms Collatz.two_steps_odd
#print axioms Collatz.minus_one_class
#print axioms Collatz.minus_one_class_grows
#print axioms Collatz.four_k_three
