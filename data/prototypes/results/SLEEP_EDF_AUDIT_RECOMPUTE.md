# Sleep-EDF additive audit: independent recompute on the real data

Run 2026-11-29 on the 17 per-epoch CSVs in
`HIRM/Empirical/Results/Sleep_EDF_Batch/` (94,182 epochs, 9 subjects).

## Verdict

The audit's headline numbers are real. An independent recompute, written from
the method the audit report states and never running the audit's own JS,
reproduces every one of them to the reported precision. The per-epoch CSVs
behind them are also real: recomputing Phi, D_eff and R_obs from the raw
Sleep-EDF EEG with a separate loader reproduces the CSV values (see the HIRM
repo, `Empirical/Results/Phase_Randomization/README.md`, "Pipeline check").

| Metric | Reported | Recomputed |
|---|---|---|
| Epochs | 94,182 | 94,182 |
| Multiplicative (norm) accuracy | 82.9% | 82.89% |
| Additive (norm) accuracy | 80.1% | 80.07% |
| Raw C accuracy | 84.7% | 84.70% |
| Cohen's d, R conscious vs unconscious | -0.020 | -0.0202 |
| Cohen's d, Phi / D | 1.877 / 0.968 | 1.877 / 0.968 |
| R_obs means (conscious / unconscious) | 0.9903 / 0.9908 | 0.9903 / 0.9908 |
| Phi-D Pearson r | 0.822 | 0.8220 |
| R-Phi / R-D Pearson r | 0.300 / 0.477 | 0.300 / 0.477 |
| Phi alone Spearman rho (500 per stage) | 0.807 | 0.814 +/- 0.005 (20 draws) |

Details: `sleep_edf_audit_faithful_recompute.json`, script
`../faithful_recompute_sleep_edf_audit.py`.

## What the recompute adds

- **The accuracy win is small against the right baseline.** 78.0% of the
  labelled epochs are conscious (W or REM), so "always say conscious" scores
  78.0%. Multiplicative beats that by 4.9 points and additive by 2.1. Balanced
  accuracy is 65.8% vs 62.8%; specificity is 35% vs 32%.
- **Phi alone beats both composites:** 86.6% accuracy, 60.0% specificity,
  77.1% balanced accuracy.
- **R is inert because it is pinned at its ceiling.** R_obs equals the 1.0 clip
  in 70.4% of all epochs, so it cannot vary between stages. That is a property
  of the normalisation and clip in `calculate_R_obs`, not evidence that
  self-reference is absent.
- **rho = 0.807 depends on the 500-per-stage sample.** On all 94,182 epochs,
  Phi's Spearman rho against stage is 0.685 (unit-exponent C: 0.618).
- **The fitted exponents sit on the grid's edge.** `mc_exponent_fit.js`
  searches Phi in [0.2, 2.0] and D in [0.2, 2.0]; the reported best
  (Phi^2.0 x D^0.2) is the largest Phi and smallest D allowed, i.e. "as close
  to Phi alone as the grid permits".

## Why `recompute_sleep_edf_audit.py` reported DRIFT

The 2026-11-28 prototype does not compute the audit's quantities, so its DRIFT
lines are a defect in the check, not in the audit:

- Its "accuracy" predicts whether the *next* epoch changes stage (2.5% of
  epochs do), so every model predicts "no change" and scores 97.5% with 50%
  balanced accuracy. The audit's accuracy is conscious vs unconscious.
- Its Cohen's d for R compares Wake vs N4 only (1.945); the audit compares
  {W, REM} vs {N2, N3, N4}.
- Phi-D r (0.822), n_epochs and the R exponent (0) do match.

Output kept as `recompute_prototype_output.txt`. Using `--r-column R_obs`
gives the same result (R_theory = 1 + 2 R_obs).

## Reproduce

With the HIRM repo checked out next to this one:

    python data/prototypes/faithful_recompute_sleep_edf_audit.py --input ../HIRM-Hierarchical-Information-Reality-Model-/Empirical/Results/Sleep_EDF_Batch --json-out /tmp/faithful.json

Needs numpy only.
