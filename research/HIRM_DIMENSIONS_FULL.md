# HIRM dimensions on the full public Sleep-EDF cassette set (78 people)

**Run:** 2026-12-10 on G7, locally, `data/tests/hirm_dimensions_full.py` (commit 69dd113), all 153 nights,
195,767 scored epochs (173,947 in the aware vs non-aware test). Supersedes the 21-person interim
(`research/HIRM_DIMENSIONS_INTERIM.md`); every interim conclusion holds.
**Numbers:** `data/results/hirm_dimensions_full_summary.json`.

| Model (10-fold cross-validation by person, AUC) | Multiplicative | Additive |
|---|---|---|
| HIRM as currently measured: LZC x R_obs x SE | 0.930 | 0.929 |
| Separated: integration (SMI) x pattern richness (PE) x spectral entropy (SE) | 0.902 | 0.901 |
| Permutation entropy alone | 0.901 | |
| Lempel-Ziv (HIRM's current Phi) alone | 0.894 | |

- **R_obs is at its ceiling in 81% of epochs** across 78 people.
- **Exponents:** HIRM-as-measured gives R_obs and SE negative weights; the only model with every weight positive
  in every fold is PE x SE (AUC 0.901), two complexity measures.
- **Shared information between front and back electrodes rises in sleep** (wake 0.019, N2 0.059, N3 0.060, REM 0.051)
  and takes a negative weight everywhere. The common-source-corrected version points the right way, weakly.
- **Multiplicative and additive differ by 0.001 to 0.002** in every comparison.

## Conclusion
With two scalp electrodes, awareness across sleep stages looks one-dimensional: how complex the signal is.
HIRM's earlier sleep result does not test its three dimensions, and these data cannot test them either way.
R as currently computed should not be used (stuck gauge). A test of HIRM needs data that can see integration:
high-density EEG across states of consciousness, ideally with perturbation (TMS-EEG).
