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

## Addendum result: related-party money (pre-registered, commit d4bc14b)
Raw FY2023 cost reports, Worksheet A-8-1 Part A: what each home booked as cost from companies related to its
owners (column 5), and those companies' own allowable cost (column 4). Script `data/tests/nh_related_party.py`,
results `data/results/nh_related_party_results.json`. 10,645 of 13,533 homes report some related-party cost.

| Prediction | Flagged (810) | Comparison (2,579) | Verdict |
|---|---|---|---|
| (a) Share of operating expense booked to related companies | median **20.2%** (mean 23.2%) | median 13.5% (mean 17.6%) | **supported** (+5.6 points, 95% CI 4.1 to 7.1) |
| (b) Markup above the related company's own cost, per resident-day | median **$18.88** (mean $32.12) | median $5.02 (mean $25.18) | supported as pre-registered (+$6.94, CI 3.5 to 10.4; regression p = 0.04) |
| (c) Any related-party cost | **86%** | 74% | **supported** |

In FY2023 the 810 flagged homes booked **$2.98 billion** as costs paid to companies related to their owners.

**Sensitivity check on (b), added after the pre-registered run:** in 14% of flagged homes' related-party lines the
related company's own cost is blank, and the measure then counts the whole payment as markup. These lines account
for about half of the measured markup. Ignoring them, the flagged homes' markup is **$533 million** (not $1.04 billion);
the median gap remains ($5.34 against $0.93 per resident-day) but the mean gap is small and not significant
(+$1.99, CI -0.55 to 4.45). So (a) and (c) are robust; (b) is supported in medians and sensitive to how blank
entries are read.

**Reading.** Homes paid like the top of their state and staffed like the bottom send a larger share of their spending
to companies their owners also control, and more of them do it at all. That is where prediction 2 of the main audit
went: the money does not disappear from costs, it moves to related parties. A related-party payment is legal and
reportable; this shows where money and care diverge, not misconduct. The A-8-1 Part B worksheet names the related
companies for every home, which is the hand-off to Tranche.

## Addendum 2 result: FY2022 replication (pre-registered, commit 9740ffa)
Same rules on FY2022 cost reports and July 2023 payroll staffing (`data/results/nh_money_audit_fy2022.json`,
`data/results/nh_related_party_fy2022.json`). The flagged sets overlap partly across years (see below), so this is a
stability check as much as an independent replication.

| | FY2023 | FY2022 |
|---|---|---|
| Flagged homes (top revenue, bottom staffing) | 810 | 594 |
| Nurse hours, flagged vs comparison | 2.95 vs 4.12 | 2.95 vs 4.06 |
| Operating margin (median) | +3.5% vs -3.0% | +4.5% vs -5.7% |
| Labor share of spending | no difference | no difference |
| Later inspection rating | -0.52 stars | -0.43 stars (CI -0.54 to -0.32) |
| Later fines (log) | +0.70 | +0.90 (CI 0.45 to 1.36) |
| Share of spending to related companies (median) | 20.2% vs 13.5% | 20.3% vs 12.6% |
| Any related-party cost | +12 points | +12 points |
| Markup per resident-day (as registered) | +$6.94 | +$7.87 (CI 3.9 to 12.0) |
| Markup, excluding blank related-cost lines | +$1.99 (n.s.) | **+$4.88 (CI 1.8 to 7.9)** |
| Booked to related companies by flagged homes | $2.98B | $2.00B |

Every pre-registered result reproduces. The conservative markup, not significant in FY2023, is significant in FY2022.

Overlap: 282 homes flagged in both years; 312 only in FY2022; 528 only in FY2023.
