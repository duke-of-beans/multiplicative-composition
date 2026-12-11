# Medicare Advantage star ratings: pre-registered audit rule

**Written:** 2026-12-10, after reading only file layouts and measure names, before any measure values,
ratings or outcomes were examined. **Order:** wo-20261211-dbdeb9cb.

## Why this field
Medicare Advantage contracts rated 4 stars or more overall earn quality bonus payments. The overall
rating is a weighted average of about 40 measure stars (plus adjustments). Insurers take part in
setting the measures and their weights. If a plan can fail the measures that protect members when care
is denied (complaints, appeals) and still average to 4 stars, the bonus pays for a hidden zero.

## Data
CMS Part C & D Star Ratings Data Tables, star years 2024, 2025 (rules), 2026, 2027 (outcomes).
Tables: Summary Ratings (overall), Measure Stars, Measure Data.

## Rule (fixed now)
- Population: contracts with a numeric Overall rating in star year Y (Y = 2024 and 2025, analysed separately and pooled).
- Protection measures: C25 Complaints about the Health Plan, C28 Plan Makes Timely Decisions about Appeals,
  C29 Reviewing Appeals Decisions.
- **Hidden zero (primary):** Overall >= 4.0 AND 1 star on at least one protection measure.
- Secondary: Overall >= 4.0 AND <= 2 stars on at least one protection measure.
- Audit tool on all measure stars (equal weights), zero threshold 1 star.

## Forward test (the validation)
- Outcome: C26 Members Choosing to Leave the Plan (measure value, % of members who left) in star year Y+2.
  C26 is not in the rule, and its Y+2 measurement period does not overlap the year-Y measurement period.
- Model: outcome ~ hidden-zero flag + Overall(Y) + C26 value(Y), OLS with robust errors.
- **MC prediction:** at the same overall rating and the same current disenrollment, hidden-zero plans lose
  more members two years later (positive coefficient). Additive-is-enough predicts zero.
- Secondary outcome: change in Overall rating from Y to Y+2.
- Also reported whatever the result: counts of hidden-zero bonus contracts and their parent organisations.
