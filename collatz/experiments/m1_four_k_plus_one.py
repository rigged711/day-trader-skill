"""Milestone 1 experiment: numbers of the form n = 4k+1.

Claim checked here (by computer, for finitely many k only):
    for k >= 1, after exactly 3 steps of T, n = 4k+1 becomes 3k+1, which is < n.

This is NOT a proof. It is a sanity check that the algebra and the Lean
statement describe the same thing. The proof is in proofs/Collatz/Milestone1.lean.
"""


def T(n: int) -> int:
    return n // 2 if n % 2 == 0 else 3 * n + 1


def trajectory(n: int, steps: int) -> list[int]:
    out = [n]
    for _ in range(steps):
        n = T(n)
        out.append(n)
    return out


def main(limit: int = 1_000_000) -> None:
    print("A few examples (n -> T(n) -> T(T(n)) -> T(T(T(n)))):")
    for k in range(0, 6):
        n = 4 * k + 1
        print(f"  k={k}: n={n:3d}  ->  {trajectory(n, 3)}   (3k+1 = {3 * k + 1})")

    bad = []
    for k in range(1, limit + 1):
        n = 4 * k + 1
        t = trajectory(n, 3)
        if t[3] != 3 * k + 1 or not t[3] < n:
            bad.append(k)
    print(f"\nChecked k = 1..{limit}: {len(bad)} failures of T^3(4k+1) = 3k+1 < 4k+1.")

    # The hypothesis k >= 1 matters: k = 0 gives n = 1, which returns to 1 (not below).
    print(f"k = 0 (n = 1): {trajectory(1, 3)}  -> ends at 1, NOT below 1.")


if __name__ == "__main__":
    main()
