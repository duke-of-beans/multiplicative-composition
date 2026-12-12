# Hospital money-in / care-out audit: results

Rule: research/HOSPITAL_MONEY_PREREG.md (commit 5806d18), filed before outcomes
were looked at. Code: data/tests/hospital_money_audit.py. Results:
data/results/hospital_money_audit_fy2022.json (primary),
data/results/hospital_money_audit_fy2021.json (replication).

## Verdict: the pre-registered test failed

Hospitals paid in their state's top quarter per adjusted patient day but staffed
in the bottom quarter were **not** reliably worse on later quality in the
primary year. Unlike nursing homes, the hidden-zero pattern did not show up in
hospital outcomes with this measure.

## Numbers

| | FY2022 (primary) | FY2021 (replication) |
|---|---|---|
| Short-term acute hospitals | 3,084 | 3,099 |
| Top money quarter / flagged | 788 / 51 | 789 / 43 |
| Staff per adjusted occupied bed, flagged vs comparison (median) | 3.07 vs 6.33 | 3.00 vs 6.43 |
| Overall star rating, flagged vs comparison | 3.21 vs 3.41 (p = 0.22; state FE p = 0.63) | 2.97 vs 3.47 (p = 0.012; state FE p = 0.018) |
| 30-day mortality composite (z) | +0.04 (p = 0.65) | +0.12 (p = 0.30) |
| Operating margin (mean) | +2.8 pts (p = 0.82) | +7.2 pts (p = 0.45) |
| Charity-care share, nonprofits | 2.7% vs 2.0% (p = 0.20) | 2.0% vs 2.1% (p = 0.79) |
| Contract (agency) labor share of salaries | 12.3% vs 7.7% (state FE p = 0.004) | 12.9% vs 6.7% (state FE p = 0.005) |
| Proprietary share | 43% vs 30% | 40% vs 29% |

## What it means

- **Primary prediction (lower stars, higher mortality): not supported in
  FY2022.** FY2021 shows lower star ratings (about half a star) but no mortality
  difference. A replication year cannot rescue a failed primary; it is recorded,
  not counted.
- **Why the measure is weaker here than for nursing homes:** flagged hospitals
  lean much harder on agency staff in both years. Payroll FTE undercounts their
  real bedside staffing, so "bottom quarter staffing" partly reflects how staff
  are hired, not how many there are. Nursing-home staffing data (PBJ) counts
  agency hours; the hospital cost report's FTE line does not.
- Margins: means are dominated by outliers. Medians favour flagged hospitals
  (+10.3% vs -2.3% in FY2022), but the pre-registered test used means and is not
  significant. Not claimed.
- Charity care: no difference. Nonprofit hospitals in the flagged group do not
  give less charity care than their high-revenue peers.

## Next, if pursued

A fair hospital test needs a staffing measure that includes agency hours
(for example nursing hours from state staffing disclosures) or uses salaries
plus contract labor as the care-out measure. That would be a new
pre-registration, not a fix to this one.
