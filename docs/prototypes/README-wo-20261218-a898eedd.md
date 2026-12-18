# Prototype: residualise D on Phi in the Sleep-EDF audit (wo-20261218-a898eedd)

## What I built

`tools/phi_d_residual/phi_d_residual.py`, numpy only, with two modes:

- `--csv-dir DIR` — full per-epoch analysis. Loads the Sleep-EDF batch CSVs
  (`stage`, `Phi`, `D_eff`), residualises D on Phi (linear and log space),
  refits the multiplicative exponent grid (Phi and D each in [0.2, 2.0],
  step 0.1, exactly the audit's grid), and reports 10-fold logistic accuracy
  for base / residual-D / Phi-only, additive and multiplicative forms.
- `--from-audit` — moment decomposition of the published audit outputs. It
  recovers the within-stage Phi-D correlation implied by the aggregate
  `r = 0.822`, the stage means, the counts and Cohen's d, then computes the
  effect size of D after partialling Phi.

Tests: `tools/phi_d_residual/test_phi_d_residual.py` (5 tests, including a
synthetic recovery check of the decomposition and a check against the real
repo JSONs).

## What the data allowed

The per-epoch Sleep-EDF CSVs are **not in this repo**, but the fleet's HIRM
checkout has them at `Empirical/Results/Sleep_EDF_Batch` (17 files, 94,182
epochs). The full `--csv-dir` run has now been done on that batch and saved to
`data/results/phi_d_residual_full.json`. Direct results: 91,082 classified
epochs; residual-D Cohen's d **-0.606** (raw D +0.968); both exponent fits at
the grid corner Phi=2.0, D=0.2; 10-fold logistic accuracy **92.05%** for
Phi+D vs **86.56%** for Phi alone (+5.49 pp), with the linear residual-D model
identical to the base by construction. The moment decomposition below remains
the summary-level cross-check.

## Finding from the published outputs

Inputs: `data/prototypes/results/sleep_edf_audit_faithful_recompute.json`
(n = 94,182; Phi-D Pearson r = 0.8220; Cohen's d Phi = 1.877, D = 0.968) and
`data/results/hirm_r_refit_results.json` (per-stage Phi/D means and counts).

- The 0.822 correlation is not mostly a between-stage artefact. Removing the
  between-stage component leaves a within-stage Phi-D r of about **0.849**;
  about **72%** of D's variance is shared with Phi, leaving 28% independent.
- After partialling Phi, D's conscious-vs-unconscious effect **reverses**:
  Cohen's d goes from **+0.968 to -0.626** in original D units (standardised
  residual d = **-1.185**). At the most favourable possible collinearity
  (within r = 0.822, the overall r) it is still **-0.575**; it only reaches
  about **+0.03** if the within-stage r were as low as 0.5.
- The audit's own positive-exponent fit already sits at Phi = 2.0 (grid max)
  and D = 0.2 (grid min). A residual D with a non-positive conditional effect
  cannot rise above the 0.2 floor, so under that constraint the composite
  collapses to **Phi^2**. This is consistent with the audit's own result that
  Phi alone scores 86.6% vs 82.9% for the composite.

In short: D does not retain a positive independent effect once Phi is
controlled. It is not that D is statistically redundant (28% of its variance
is independent), but the independent part points the wrong way, so a
positive-exponent HIRM term cannot use it. That is a stronger statement than
"the R proxy is bad": the D term is also not doing the work.

## How to try it

Aggregate mode (works here, real published numbers):

```
python3 tools/phi_d_residual/phi_d_residual.py --from-audit
```

Full per-epoch mode, on the fleet machine with the HIRM checkout:

```
python3 tools/phi_d_residual/phi_d_residual.py \
  --csv-dir ../HIRM-Hierarchical-Information-Reality-Model-/Empirical/Results/Sleep_EDF_Batch \
  --json-out /tmp/phi_d_residual.json
```

Tests:

```
cd tools/phi_d_residual
python3 -m unittest -v test_phi_d_residual.py
```

## What I would do next

1. Add a signed/conditional D term behind a flag and re-run the 10-fold
   accuracy; the direct run shows D helps (+5.49 pp) only when its coefficient
   is allowed to be negative, which the positive-exponent form forbids.
2. Repeat the 10-fold comparison with folds grouped by subject/recording, since
   random epoch folds can overstate D's added value.
3. Test the same residualisation on a replacement R proxy, since R is pinned at
   its clip and cannot be judged while that normalisation is in place.
