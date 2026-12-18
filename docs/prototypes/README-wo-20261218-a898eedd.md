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

The per-epoch Sleep-EDF CSVs are **not in this repo**. `glob **/*.csv` returns
nothing and `git log --all -- '*.csv'` is empty; the existing recompute script
points at an external `HIRM/Empirical/Results/Sleep_EDF_Batch` directory. So the
full exponent refit and the 10-fold accuracy were not run here. The numbers
below come from the published summary outputs (`--from-audit`), not from a
fresh pass over epochs.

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

1. Run `--csv-dir` on the real 94,182-epoch batch and replace the aggregate
   estimates with the direct epoch-level exponent refit and 10-fold accuracy.
2. If the direct refit agrees, decide whether HIRM keeps D at all, or allows a
   signed/conditional D term (the residual association is negative, not zero).
3. Test the same residualisation on a replacement R proxy, since R is pinned at
   its clip and cannot be judged while that normalisation is in place.
