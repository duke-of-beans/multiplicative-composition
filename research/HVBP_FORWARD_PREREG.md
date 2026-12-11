# Medicare HVBP forward test: pre-registered rule

**Written:** 2026-12-10, after reading only file lists, column names, program year and measurement
periods of the archived release; before any score or outcome values were examined.
**Order:** wo-20261211-dbdeb9cb.

## Question
Hospitals in the top half of Medicare's Total Performance Score are on the earning side of the
value-based purchasing program. Some of them earned **zero points for clinical outcomes**
(30-day mortality and complications). Did those hospitals go on to have higher death rates than
hospitals with the same Total Performance Score?

## Data
- Rule year: FY2024 HVBP Total Performance Score, CMS archive snapshot 2024-01-31 (`hvbp_tps.csv`).
- Outcome: 30-day mortality (MORT_30_AMI, _CABG, _COPD, _HF, _PN, _STK) from the current
  Complications and Deaths - Hospital release (dataset ynj2-r877), used only if its measurement window
  starts on or after 2022-07-01 (no overlap with the 2019-07 to 2022-06 window behind FY2024 scores).

## Rule (fixed now)
- **Primary flag:** FY2024 TPS >= FY2024 median AND Unweighted Normalized Clinical Outcomes Domain Score = 0.
- **Outcome:** per measure, z-score of the risk-standardised rate across hospitals; hospital outcome =
  mean of its available z-scores (higher = more deaths than peers).
- **Model:** outcome ~ flag + TPS (z) + state fixed effects; standard errors clustered by state.
- **Prediction:** positive coefficient (the average score paid these hospitals as good performers while
  their death rates stayed worse than same-score peers).
- **Secondary (reported whatever the result):**
  (a) the same model adding the hospital's own 2019-22 mortality z (does the flag predict beyond what
      mortality data already showed?);
  (b) flag on Efficiency and Cost Reduction = 0 instead (exploratory; MC makes no prediction about cost).

## Addendum: replication plan (written 2026-12-10 after the FY2024 result, before any FY2021 values were examined)
Same flag, outcome construction, model and secondary analyses, one program year earlier:
- Rule year: FY2021 HVBP TPS, CMS archive snapshot 2021-01-27 (scores built on July 2016 - June 2019 mortality).
- Outcome: 30-day mortality from the Complications and Deaths - Hospital file in archive snapshot 2024-01-31
  (window July 2019 - June 2022, no overlap).
- Reported whatever the result. If it does not replicate, the FY2024 finding is reported as a single-year result.

## Addendum 2: two more replication years (written 2026-12-10 20:13 PT, before any FY2019/FY2020 values were examined)
Same flag, outcome construction, model and secondary analyses:
- FY2020 HVBP TPS (CMS archive snapshot 2020-01-04, scores built on July 2015 - June 2018 mortality).
- FY2019 HVBP TPS (CMS archive snapshot 2019-04-04).
- Outcome for both: 30-day mortality, July 2019 - June 2022 (archive snapshot 2024-01-31). No overlap with either rule window.
- Pooled estimate across FY2019, FY2020, FY2021, FY2024 with hospital-clustered errors, reported alongside each year.
- Reported whatever the result.
