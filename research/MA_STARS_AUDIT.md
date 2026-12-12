# Medicare Advantage star ratings: result of the pre-registered audit

**Run:** 2026-12-10. Rule fixed beforehand in `research/MA_STARS_AUDIT_PREREG.md` (commit 7ffd691, 19:07 PT).
**Script:** `data/tests/ma_stars_audit.py`. **Results:** `data/results/ma_stars_audit_results.json`
**Verdict: the predicted hidden zero is rare, and where it exists, nothing follows from it. Prediction not supported.**

## Result

| Star year | Contracts rated | Bonus tier (4+ stars) | Primary: 1 star on complaints or appeals | Secondary: 2 stars or below |
|---|---|---|---|---|
| 2024 | 545 | 242 | **1** | 11 |
| 2025 | 521 | 213 | **2** | 17 |

- **Pre-registered forward test: not interpretable.** One or two flagged contracts cannot support a coefficient, whatever its p-value. The script records this in `forward_validity`.
- **Secondary rule (exploratory, labelled as such):** the 20 flagged contract-years with outcome data lost members two years later at the same rate as other plans with the same rating and the same current disenrollment (-0.3 percentage points, p = 0.82).
- **Audit tool across all ~38 measures:** order flips for 4% of pairs. About half the contracts in the top half by average carry at least one 1-star measure, but rarely on the member-protection measures. The common ones are drug-price accuracy, fall-risk reduction, flu vaccination, osteoporosis management and readmissions.

Measures were matched by name across years because CMS renumbers measure codes between years.

## What this means

1. **Medicare Advantage does not hide bonus-tier failures on complaints and appeals often enough to matter.** Plans earning bonuses almost all score acceptably on those measures.
2. **One-star measures inside bonus plans are common, but they sit on narrower clinical and administrative measures.** Whether those are hidden zeros depends on whether each is a necessary part of a good plan. That is an argument to make case by case, not something to assume.
3. **Second pre-registered prediction tonight that the data did not support** (nursing homes: falsified; Medicare Advantage: not supported). Both fields already have guards or rarely diverge on the measures that matter most. The one field where hidden zeros are common, Medicare hospital value-based purchasing, still needs a forward test.
