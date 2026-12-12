# additive_audit

Checks whether a composite score (a rating, ranking, index or rubric that averages its parts) is hiding failures.

When the parts are different things that cannot stand in for each other (patient safety and cost, press freedom and elections), an average lets a strong part cover for a failing one. The weighted geometric mean is the only way to combine such parts whose result does not depend on the units each part is measured in. That theorem is machine-checked in Lean 4 in this repo: `lean/MC/Basic.lean`, theorem `MC.multiplicative_composition`.

## What it answers

1. **Can this score hide a zero at all?** How often the order of two rows flips between averaging and multiplying. If it almost never flips, the tool says so, and the scoring choice does not matter for that index.
2. **Where is it hiding zeros?** Rows in the top group by average with a part at or below a threshold you set.
3. **Who moves?** Rows in the top half by average that fall to the bottom half when multiplied.
4. **Does it matter? (optional)** Given an outcome measured independently, does the weakest part predict it once the average is known?

## Run it

```
python additive_audit.py scores.csv --parts safety outcomes experience cost --id hospital \
    [--weights 1 1 1 1] [--zero 0] [--top 0.5] [--outcome readmissions --lower-is-better] [--out report]
```

Writes `report.json` and `report.md`. Needs numpy and pandas; statsmodels for question 4.

Zeros are kept visible on the log scale with a small floor (by default 1% of the observed range; set it with `--floor`).

## Worked examples (2026-12-10)

| Index | Money it steers | Order flips | Hidden zeros in the top half | Verdict |
|---|---|---|---|---|
| Medicare Hospital Value-Based Purchasing, FY2026 (2,299 hospitals) | the 2% payment withhold | 17.3% of pairs | 382 of 1,154 (33.1%) | real room |
| World Bank CPIA, 16 criteria, 2005-2024 (2,270 country-years) | IDA allocation | 1.1% of pairs | 73 of 1,159 at or below 2 on a 1-6 scale (6.3%) | little room |

Details: `research/AUDIT_MONEY_FIELDS.md`.
