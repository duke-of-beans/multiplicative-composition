# Nursing homes, "money in, care out": result of the pre-registered audit

**Run:** 2026-12-10. Rule fixed beforehand in `research/NH_MONEY_PREREG.md` (commit 55cf488, 19:51 PT).
**Script:** `data/tests/nh_money_audit.py`. **Results:** `data/results/nh_money_audit_results.json`

## Deviation from the pre-registration (field mapping)
Prediction 2 was written as "share of total costs on salaries plus contract labor". The public file's column named
"Total Costs" turned out to be about 10% of a home's operating expense, so it is not total costs. The analysis uses
"Total Operating Expense" instead (verified: net patient revenue minus it equals net income from patient services,
to the dollar). The first run, with the wrong column, produced shares above 100%; that run is not reported.
Medians were added alongside means because operating margins have extreme negative outliers.

## Who was flagged
13,533 homes in 49 states with FY2023 cost reports and July 2024 payroll-based staffing.
**810 homes** were in the top quarter of their state for revenue per resident-day (median $422) and the bottom
quarter for case-mix-adjusted nurse staffing (median **2.95 hours** per resident per day). Comparison: 2,579
homes in the same top revenue quarter with higher staffing (median $439, **4.12 hours**).

## Results

| Prediction | Flagged | Comparison | Verdict |
|---|---|---|---|
| 1. Higher operating margin | median **+3.5%** | median **-3.0%** | supported (regression p < 1e-30) |
| 2. Smaller labor share of spending | 49.2% | 49.7% | **not supported** (no difference) |
| 3a. Worse 2026 inspection rating | 2.75 stars | 3.27 stars | **supported** (-0.5 stars, p < 1e-20) |
| 3b. More fines (2026 release, last 3 years) | $27,900 avg | $19,400 avg | **supported** (p < 1e-5) |

Owners (descriptive, any owner with the flag): holding company **30%** against 17%; management services company
27% against 23%; created for acquisition 17% against 14%; REIT 4.4% against 2.9%. The private-equity flag is rare in
both groups (0.25% against 0.47%); owners self-designate it, so it is a weak signal. For-profit ownership is about
91% of flagged homes against about 55% of the comparison group.

## What this means
1. **Same money, less care, more profit, worse results for residents.** Homes paid like the top of their state but
   staffed like the bottom ran a positive margin while their same-revenue peers ran a loss, and they later had worse
   inspections and more fines.
2. **Prediction 1 is close to arithmetic:** at the same revenue, lower staffing lowers cost and raises margin. The
   non-trivial findings are 3a and 3b (what happened to residents) and the ownership pattern.
3. **Prediction 2 failed, and that is informative.** Flagged homes do not shift spending from labor to other costs on
   paper; they spend less overall and keep the difference as margin. Payments to related parties (rent, management
   fees) would appear as ordinary costs here. Seeing them needs raw cost-report worksheet A-8-1.
4. **Structure, not intent.** The flag marks where money and care diverge. Whether any of it is extraction or
   misconduct is a documents question for Tranche, starting with the holding-company concentration.
