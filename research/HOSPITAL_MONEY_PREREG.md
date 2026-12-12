# Hospital money-in / care-out audit: pre-registration

Filed 2026-12-10, before any outcome value was looked at. Only column names and
category counts of the FY2022 cost report were read (to define the sample).

## Question

Do hospitals that take in top-tier money per patient but staff at the bottom
tier look different on care, profit and community benefit? This is the hospital
version of the nursing-home audit (NH_MONEY_PREREG.md). Revenue and staffing
added together hide the gap; multiplied, a near-zero in staffing shows.

## Data

- CMS Hospital Provider Cost Report, FY2022 (primary) and FY2021 (replication),
  data.cms.gov.
- CMS Care Compare Hospital General Information (overall star rating) and
  Complications and Deaths (30-day mortality), the most recent release available
  on the day of the run. Measurement periods there end after FY2022, so outcomes
  are later than the money.

## Sample

- CCN Facility Type = STH (short-term acute). Cost-report periods of 300 to 400
  days. One row per CCN (longest period kept if duplicated).
- Net Patient Revenue > 0, Total Days > 0, Inpatient Total Charges > 0,
  FTE - Employees on Payroll > 0.

## Measures

- Adjusted patient days = Total Days x (Combined charges / Inpatient charges).
- Money in = Net Patient Revenue / adjusted patient days.
- Care out = (FTE on payroll) / (adjusted patient days / 365): staff per
  adjusted occupied bed.
- Flag = top quartile of money in AND bottom quartile of care out, quartiles
  within state (states with fewer than 8 hospitals pooled nationally).
- Comparison group = other hospitals in the top quartile of money in.

## Primary outcomes (flagged vs comparison)

1. Overall hospital star rating (1-5). Prediction: lower.
2. Mortality composite: mean z-score of the 30-day mortality measures available
   (AMI, HF, PN, COPD, CABG, stroke). Prediction: higher.
3. Operating margin = Net Income from Service to Patients / Net Patient Revenue.
   Prediction: higher.

Tests: Welch t-test, two-sided, alpha 0.05 each; also a regression of each
outcome on the flag with state fixed effects and log beds.

## Secondary

- Charity-care share = Cost of Charity Care / Total Costs, among nonprofit
  hospitals (Type of Control 1-2). Prediction: lower in flagged.
- Contract labor share (Contract Labor: Direct Patient Care / Total Salaries),
  to check whether low payroll FTE is just staffing through agencies. If flagged
  hospitals' contract labor share is much higher, the staffing gap is partly an
  artefact; reported either way.
- Ownership mix of flagged vs comparison.

## What would count as failure

The rule fails if flagged hospitals are not worse on stars or mortality. A
margin difference alone would show money handling, not hidden harm.

## Deviations

Any change after this file is committed is logged below with the reason.
