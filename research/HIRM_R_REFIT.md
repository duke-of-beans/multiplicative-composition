# HIRM R refit: was R dead, or was the gauge stuck?

**Created:** 2026-12-10
**Order:** wo-20261211-998b565e
**Ran on:** G7, locally (17 recordings, 10 cores, about 4 minutes). No packages installed.
**Script:** `data/tests/hirm_r_refit.py` (on G7 as `D:\Projects\HIRM\Empirical\Analysis\r_refit.py`)
**Results:** `data/results/hirm_r_refit_results.json` (per-epoch values on G7: `D:\Projects\HIRM\Empirical\Results\R_refit\r_refit_epochs.csv`)

---

## The finding that started this

HIRM's fitted exponent for R was near zero (Sleep-EDF audit: best fit Phi^2 x R^0 x D^0.2), which was read as "R may not be an independent dimension".

R_obs is Lempel-Ziv complexity of the median-split signal, normalised and then **clipped to [0, 1]** (`consciousness_measure.py`, `calculate_R_obs`). Over the 37,677 trimmed epochs from 17 recordings, R_obs sits exactly at the ceiling of 1.0 in **73.9%** of them. A measure pinned at its maximum cannot vary, so its exponent will be near zero whatever the truth about self-reference. Recomputing the original measure from the raw EEG reproduces the stored values exactly (rank correlation 1.000).

**Conclusion 1: the "R exponent is about zero" result is a measurement artifact. It is not evidence for or against R.**

## The test

Expert-scored aware epochs (Wake, REM) against non-aware (N2, N3, N4). N1 is excluded as transitional. Wake is trimmed to 30 minutes either side of sleep (standard for Sleep-EDF). 34,556 test epochs, 42% aware. Logistic regression on logged components (the multiplicative form), **leave-one-person-out**: every score comes from a person the model never saw. Nine people.

Baseline, Phi and D only: AUC 0.893.

| R measure | What it captures | Adds to Phi and D | Direction | Stable across all 9 people |
|---|---|---|---|---|
| R_obs (original, clipped) | complexity, stuck at ceiling | +0.003 | wrong (lower when aware) | yes |
| R_lzc (same, unclipped) | complexity | +0.017 | wrong | yes |
| R_ais (self-prediction) | how much the signal's past predicts its present | +0.000 | wrong: highest in deep sleep | yes |
| R_self (moment-to-moment self-similarity) | spectrum vs 30 s earlier | -0.000 | wrong: highest in deep sleep | no |
| **R_pe (permutation entropy)** | richness of ordinal patterns | **+0.041 (0.893 to 0.933)** | **right: W 0.94 > REM 0.90 > N2 0.85 > N3 0.80 > N4 0.78** | **yes** |

AUC is the chance that a random aware moment scores higher than a random non-aware one. 0.5 is a coin flip, 1.0 is perfect.

## What this means

1. **R is not dead.** With a working gauge, an R-type measure carries information Phi and D do not: permutation entropy lifts the detection of awareness from 89% to 93% in people the model never saw, with the right sign, in every one of the nine folds. Alone it scores 0.926, better than Phi and D together.
2. **But the winning measure is a complexity measure, not obviously self-reference.** Permutation entropy correlates 0.79 with Phi. It may be measuring differentiation rather than the system referring to itself. Calling it R needs an argument, not just the result.
3. **"Self-reference = the signal compared with its own past" fails in its simple form.** Both measures that literally compare the brain's signal with its own recent past (self-prediction, self-similarity) are highest in deep sleep. The unconscious brain is the most self-similar: slow, rhythmic, repeating. This rules out the simple version of the "self-interference" idea from 2026-12-10. If self-reference lives in the signal, it is at a different time scale or in a different structure.
4. **D has a negative coefficient whenever Phi is present** (all models). D and Phi correlate 0.81, so once Phi is known, more D predicts less awareness. In multiplicative terms a negative exponent is an inhibitor, not a necessary dimension. This needs its own look.
5. **This test does not separate adding from multiplying.** With permutation entropy the additive version scores the same (0.934 against 0.933).
6. **Nine people.** Every claim here needs the full public Sleep-EDF set.

## Next

- Run on the full public Sleep-EDF set (153 recordings), on G7.
- Test the part of permutation entropy that is not explained by Phi and D.
- Look for self-reference at longer time scales (seconds to minutes), where rhythm stops dominating.
- Separate check on the negative D coefficient.
