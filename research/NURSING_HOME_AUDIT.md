# Nursing-home star ratings: result of the pre-registered audit

**Run:** 2026-12-10, rule fixed beforehand in `research/NURSING_HOME_AUDIT_PREREG.md` (commit e8ed4d6, 19:01 PT).
**Script:** `data/tests/nursing_home_audit.py` (uses `tools/additive_audit/`). **Results:** `data/results/nursing_home_audit_results.json`
**Verdict: prediction falsified. Medicare's formula already blocks this hidden zero.**

## Result

14,395 homes rated on all four ratings (release 2026-11-01).

- **Primary rule (overall >= 4 with a 1-star inspection): 0 homes.** Secondary (overall >= 3): **0 homes.**
- How inspection stars map to overall stars, all homes:

| Inspection \ Overall | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| 1 star | 2,049 | 674 | 0 | 0 | 0 |
| 2 stars | 645 | 1,835 | 1,064 | 73 | 0 |
| 3 stars | 48 | 395 | 1,526 | 1,189 | 103 |
| 4 stars | 0 | 22 | 312 | 1,450 | 1,573 |
| 5 stars | 0 | 0 | 2 | 118 | 1,474 |

A 1-star inspection can be lifted to 2 at most, and a 2-star inspection to 4 at most. Staffing and quality measures can move the overall rating only a bounded distance from the inspection rating. That is a non-compensatory guard: partial compensation with a cap. It is the behaviour MC argues for, already in production.

- The audit tool agrees: the three ratings flip order for 1.9% of pairs ("little room").
- The ownership and chain breakdowns are empty because there is nothing to break down.

## What this means

1. **The arithmetic is not where this field hides failure.** Documented problems with nursing-home stars have been about the inputs, chiefly facility-reported quality measures and, before payroll-based staffing data, self-reported staffing. That is measurement integrity, not aggregation, and it is outside what an additive audit can detect.
2. **The prediction came from where the investigative interest is, and it was wrong.** Writing the rule down first is what makes this a finding rather than a search that keeps going until something turns up.
3. **A regulator already chose a capped, non-compensatory rule for a high-stakes rating.** That is useful precedent for arguing the same for other Medicare programs (HVBP, Medicare Advantage stars).
