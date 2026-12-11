# Medicare HVBP forward test: result

**Run:** 2026-12-10. Rule fixed beforehand in `research/HVBP_FORWARD_PREREG.md` (commit 477a54b, 19:44 PT).
**Script:** `data/tests/hvbp_forward.py`. **Results:** `data/results/hvbp_forward_results.json`
**Verdict: pre-registered prediction supported.**

## Setup
- FY2024 Hospital Value-Based Purchasing scores, CMS archive snapshot 2024-01-31: 2,037 hospitals, median Total Performance Score (TPS) 20.25.
- **62 hospitals in the top half by TPS (6.0% of the top half) earned zero points for clinical outcomes** (30-day mortality and complications).
- Outcome: 30-day death rates for six conditions measured **July 2022 to June 2025**, after the July 2019 to June 2022 window behind the FY2024 scores. 2,011 hospitals matched, 61 of them flagged.

## Result

| | Effect on later death rates (SD units) | 95% interval | p |
|---|---|---|---|
| **Primary: zero clinical-outcomes points, same TPS, same state** | **+0.41** | +0.18 to +0.63 | 0.0004 |
| Secondary (a): also holding the hospital's own 2019-22 death rates fixed | +0.07 | | 0.44 |
| Secondary (b): zero efficiency/cost points instead (exploratory) | -0.13 | | 0.03 |

In plain numbers, among top-half hospitals, 30-day heart-failure death rate in 2022-25:
**12.5% at the 61 flagged hospitals against 10.75% at the other 950**, with nearly the same average TPS (29.6 against 28.3).

## What this means

1. **The averaged score hid a mortality problem that persisted.** Hospitals scored in the top half while earning nothing on death rates went on to have markedly higher death rates over the next three years than hospitals with the same score.
2. **The information was already there.** Secondary (a) shows the flag adds nothing once the hospital's own earlier death rates are known. The zero was visible in the mortality data; the average discarded it. That is exactly what a hidden zero is.
3. **Not every zero is a failure.** Zero points on cost went with slightly *lower* later death rates. Spending is not a necessary part of keeping patients alive, so it is not a zero-collapse dimension. The audit separates a true hidden zero (outcomes) from a non-dimension (cost), as MC's scope condition says it should.
4. **Scale:** 62 hospitals in one program year. The result is a clear signal on a small group, not a sweeping claim about all hospitals.

## Not yet established
- **Money: established 2026-12-10 (descriptive, not pre-registered).** Medicare's FY2024 actual adjustment factors
  (IPPS final rule Table 16B; `data/tests/hvbp_payments.py`, `data/results/hvbp_payments_fy2024.json`):
  **57 of the 62 flagged hospitals (92%) received a net bonus** (factor above 1), averaging **+0.81%** of base
  operating DRG payments (largest +3.0%). Other top-half hospitals: 92% net bonus, average +0.69%. Bottom half: none.
  Dollar amounts need each hospital's Medicare base payments, which are not in these files.
- **Replication.** Pre-registered for FY2021 (addendum, commit 103a431): FY2021 scores (2016-19 mortality) against
  2019-22 death rates. Only **3** top-half hospitals had zero clinical-outcomes points that year (0.3% of the top
  half). Same direction (+0.30 SD; heart-failure deaths 13.1% against 11.5%), but not significant (p = 0.24) and
  far too few cases to count as a replication. The FY2024 result therefore stands as a **single-year finding**,
  as the addendum said it would. Results: `data/results/hvbp_forward_replication_fy2021.json`.
