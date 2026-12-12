# HIRM dimensions, measured as different things: interim result (40 nights, 21 people)

**Run:** 2026-12-10 on G7, locally. **Script:** `data/tests/hirm_dimensions_full.py` (commit 69dd113).
**Data:** public Sleep-EDF Expanded cassette recordings, 40 nights from 21 people, 43,391 scored 30-s epochs (40,486 in the aware vs non-aware test).
**Full run:** all 153 nights (about 78 people) starts automatically on G7 when the download finishes; this note will be superseded by it.

## Why this run exists

In the pipeline behind HIRM's earlier Sleep-EDF results, Phi is Lempel-Ziv complexity per channel, R is the same algorithm at lower resolution clipped to 1, and D is spectral entropy. All three measure how irregular the signal is (see `research/HIRM_R_REFIT.md`). This run adds measures that are different in kind: permutation entropy (local pattern richness), and **symbolic mutual information between the front and back EEG channels**, an integration measure (raw SMI, and the weighted wSMI of King et al. 2013, which discounts common-source artefacts).

Speed: HIRM's Lempel-Ziv function took about 8 s per epoch on G7. It was replaced by a restructured version verified identical to the original (600 synthetic signals here, 40 epochs against the real function on G7, zero mismatches).

## Results (10-fold cross-validation by person; AUC = chance a random aware epoch outranks a random non-aware one)

| Model | Multiplicative | Additive |
|---|---|---|
| HIRM as currently measured: LZC x R_obs x SE | 0.865 | 0.862 |
| Separated: integration (SMI) x pattern richness (PE) x spectral entropy (SE) | 0.903 | 0.902 |
| Permutation entropy alone | 0.903 | |
| PE x SE | 0.905 | |
| Weighted integration (wSMI) + PE + SE (additive only, wSMI can be negative) | | 0.907 |

- **R_obs is at its ceiling in 77.8% of epochs** in these 21 people too.
- **One measure carries almost all of the signal.** Permutation entropy alone scores 0.903. Adding integration or spectral entropy adds 0.000 to 0.004.
- **Shared information between front and back of the head is HIGHER in sleep than in wakefulness** (raw SMI: wake 0.019; N2 0.068; N3 0.067; REM 0.062). Its exponent is negative in every model. This matches neuroscience: slow-wave sleep is hyper-synchronised, and synchrony is not the integration IIT or HIRM mean. The weighted measure, which removes common-source sharing, points the right way (higher when awake) but weakly (alone 0.63 to 0.71).
- **Multiplicative and additive are indistinguishable** (differences of 0.001 to 0.003).
- **No model has all exponents positive** in every fold. MC requires that for necessary dimensions.

## What this means

1. **HIRM's sleep evidence does not yet test HIRM.** With these data, awareness looks one-dimensional: signal complexity. The earlier "multiplicative beats additive" result (82.9% vs 80.1%) compared three readings of that one thing.
2. **This does not refute HIRM.** Two scalp EEG channels cannot measure integration across brain regions in HIRM's or IIT's sense. Shared information between two electrodes mostly measures synchrony, and synchrony peaks in deep sleep.
3. **The right next test needs richer data:** high-density EEG (dozens of channels) across states of consciousness, ideally with perturbation (the TMS-EEG perturbational complexity index, PCI). Public high-density sedation datasets exist and are the next candidates.
