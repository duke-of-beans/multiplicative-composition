# Nursing homes, "money in, care out": pre-registered audit

**Written:** 2026-12-10, after reading only file and column names; before any values were examined.
**Order:** wo-20261211-dbdeb9cb.

## Idea (David, 2026-12-10)
"just because the hospital has money doesnt mean it was spent on care ... following the money ... can
also point out corruption or identify it." Care is the product; money only counts if it reaches the
things that make care. A home paid well per resident whose care inputs are near the bottom is a hidden
zero in "care per dollar", and the gap is where the money went. The audit shows structure, not intent.

## Data
- Money: CMS Skilled Nursing Facility Cost Report, FY2023 (CostReportsnf_Final_23.csv).
- Care: Reported and case-mix Adjusted Total Nurse Staffing Hours per Resident per Day (payroll-based
  journal) from Care Compare snapshot 2024-07-31 (NH_ProviderInfo_Jul2024.csv).
- Owners: SNF All Owners 2026-11 + SNF Enrollments (ENROLLMENT ID -> CCN).
- Later outcomes: Care Compare release 2026-11-01 (health inspection rating, fines) .

## Definitions (fixed now)
- revenue_per_day = Net Patient Revenue / Total Days Total (cost report).
- staffing = Adjusted Total Nurse Staffing Hours per Resident per Day (Reported total as a check).
- Quartiles are computed **within state** (Medicaid rates differ by state).
- **Flag ("money without care"):** revenue_per_day in the top quartile of its state AND staffing in the bottom quartile of its state.
- Comparison group: homes in the top revenue quartile of their state with staffing NOT in the bottom quartile.

## Predictions (MC + follow-the-money)
1. Flagged homes have a higher operating margin (Net Income from service to patients / Net Patient Revenue).
2. Flagged homes spend a smaller share of total costs on salaries plus contract labor.
3. Flagged homes have worse later outcomes: lower 2026-11 health inspection rating, more fines (dollars, last 3 years).
4. Descriptive only: share of flagged homes with any owner flagged private equity, REIT, holding company,
   management services company, or created for acquisition, compared with the comparison group.
Tests 1-3: difference in means with bootstrap 95% intervals (resampling homes); also regression with state
fixed effects and Medicare share of days as a control. Reported whatever the result.

## Known limits (stated before running)
- The public cost-report file does not separate payments to related parties (that needs raw worksheet A-8-1).
- Revenue per day partly reflects resident acuity and payer mix; adjusted staffing and the Medicare-share control address part of this.
- Outcomes are partly concurrent with FY2023 (inspection cycles overlap); this is not a clean forward test.

## Addendum: related-party money (written 2026-12-10 20:22 PT, before any worksheet values were examined)
The first run found flagged homes do not shift spending from labor on paper (prediction 2 failed). Payments to
companies related to the owners appear as ordinary costs, so they need the raw cost report.
- Data: raw HCRIS SNF 2540-10, FY2023 (snf10fy2023.zip), Worksheet A-8-1 Part A (code A810001):
  column 5 = amount the home booked as cost from related organizations; column 4 = the related organization's
  allowable (actual) cost. Linked to CCN through the RPT file.
- Same flagged and comparison groups as the main audit.
- Predictions: flagged homes have
  (a) a higher share of total operating expense booked to related organizations (sum col 5 / operating expense);
  (b) a higher related-party markup per resident-day (sum of col 5 minus col 4, where positive);
  (c) a higher share reporting any related-party cost.
- Tests: difference in means with bootstrap 95% intervals; regression with state fixed effects and Medicare share.
- Reported whatever the result. A markup is a cost-report fact, not proof of misconduct.

## Addendum 2: FY2022 replication (written 2026-12-10, before any FY2022 values were examined)
Same definitions, flag, comparison group, predictions 1-3 and related-party predictions (a)-(c), one year earlier:
- Money: SNF Cost Report FY2022 (CostReportsnf_Final_22.csv); raw HCRIS snf10fy2022.zip for Worksheet A-8-1.
- Care: payroll-based staffing from the Care Compare snapshot nearest mid-2023 (one year after FY2022, as July 2024 is for FY2023).
- Outcomes: Care Compare 2026-11 release (inspection rating, fines), as before.
- Reported whatever the result, side by side with FY2023.
