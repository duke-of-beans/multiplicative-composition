# Machine-checked proof of Theorem 1 (Lean 4 + Mathlib)

Statement source: `research/UNIT_INVARIANCE_THEOREM.md`, section 2.
File: `lean/MC/Basic.lean`. Order: wo-20261211-ddf91d5b. First compiled 2026-12-10.

## What is proven

| Lean name | Plain statement |
|---|---|
| `MC.power_law_of_unitInvariant` | Positive + continuous on the positive orthant + unit invariant (Axiom U) implies `f x = k * prod x_i ^ alpha_i` with `k > 0`. The product form is derived. Any finite number of dimensions. |
| `MC.exponent_pos_of_increasing` | If doubling dimension `i` from the all-ones state raises the output, then `alpha_i > 0`. |
| `MC.zero_collapse` | If `alpha_i > 0` and `x_i = 0`, the power law is 0. |
| `MC.multiplicative_composition` | The three above assembled: the statement to cite. |
| `MC.unitInvariant_of_power_law` | Converse: every power law satisfies Axiom U. |
| `MC.harmonic_mean_not_unitInvariant` | The harmonic mean `2xy/(x+y)` fails Axiom U. |

No `sorry`. Each result depends only on Lean's three standard axioms
(`propext`, `Classical.choice`, `Quot.sound`), as printed by `#print axioms` at build time.

## What the formal statement needed (less than the paper assumes)

- Continuity only on the open positive orthant, nothing at the boundary.
- For positive exponents: one test per dimension (doubling it from the all-ones state
  raises the output). Full strict monotonicity is not needed.
- Positivity of `f` on the positive orthant is a hypothesis and must be stated in the paper.

## What is NOT proven here

- Theorem 2 (ordinal form) and Proposition 3 (CES classification) of the research note.
- That Axiom U holds for any real system. That is an empirical claim.
- Any data fit.

## Reproduce

```
cd lean
lake exe cache get     # downloads prebuilt Mathlib
lake build             # must end "Build completed successfully"
```

Toolchain is pinned in `lean-toolchain` (Lean 4.36.0) and Mathlib in `lake-manifest.json`
(branch `stable`, commit fc4f59e577fe).
