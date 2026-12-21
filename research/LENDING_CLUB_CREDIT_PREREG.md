# Lending Club credit audit — pre-registration

Status: **pre-data**. Written 2026-12-20 before any Lending Club outcome file was
read in this repo. The only run so far is the tool's synthetic demo
(`--demo`), whose generator is fixed in code. This document fixes the dimensions,
constants, sample rules, hypotheses and decision rules so the audit cannot be
steered after seeing the outcome.

Tool: `tools/lending_club_audit/lending_club_audit.py` (standard library + numpy).
Tests: `tools/lending_club_audit/test_lending_club_audit.py`.

## Question

Paper 4's prediction in consumer credit: repayment history, capacity to pay and
a clean credit record are not substitutes. An additive score lets two strong
pillars carry a zero on the third; a geometric score collapses when any pillar
hits zero. Does the multiplicative score rank defaulters better than the
additive score, and does the gap concentrate where the additive score hides a
zero?

## Data

Public Lending Club loan-level export, 2007–2018 (about 2.2M funded loans), or a
CSV with the same canonical columns. Expected canonical names:

| Pillar | Columns |
|---|---|
| history | `fico_range_low`, `fico_range_high` |
| capacity | `annual_inc`, `installment` |
| clean | `delinq_2yrs`, `pub_rec`, `pub_rec_bankruptcies`, `tax_liens` |
| outcome | `loan_status` |
| id | `id` |

A `--columns-file map.json` remaps names without changing the analysis.

The export contains **funded** loans only. It is not a random sample of
applicants, and the 2007–2018 window mixes the financial crisis with the
recovery. Both limit external validity; neither is corrected here. Results are
conditional on Lending Club's funding decision.

## Dimensions (fixed before the run)

All three maps are monotone in the direction of credit quality and bounded in
[0, 1]. No constant below is estimated from the outcome.

1. **History** — FICO midpoint mapped linearly from 300 to 850:

   `history = clip01((midpoint - 300) / (850 - 300))`, where `midpoint` is the
   mean of the available `fico_range_low` and `fico_range_high`.

2. **Capacity** — monthly income coverage of the installment:

   `coverage = (max(annual_inc, 0) / 12) / installment`
   `capacity = clip01((coverage - 2) / (10 - 2))`.

   That is, coverage at or below 2 months maps to 0, at or above 10 months maps
   to 1. If `installment <= 0`, capacity is 1.0 (no payment due).

3. **Clean** — adverse marks, summed when positive:

   `marks = delinq_2yrs + pub_rec + pub_rec_bankruptcies + tax_liens`
   `clean = 1 / (1 + marks)`.

4. **Additive score** — arithmetic mean of the three pillars.

5. **Multiplicative score** — geometric mean of the three pillars, and exactly
   0 if any pillar is 0 or below.

The structural difference is the zero rule: the additive score can stay high
with a collapsed pillar; the multiplicative score cannot.

## Outcome

`default = 1` for `Charged Off` or `Default`; `0` for `Fully Paid`. Everything
else (`Current`, `Late (...)`, `In Grace Period`, issues) is unresolved and
excluded from the primary analysis. `--include-late` is a robustness variant
that also counts `Late (...)` and `In Grace Period` as defaults; it is not the
primary outcome.

Scores are oriented so that higher means safer. The reported AUC is the
probability that a randomly chosen defaulter scores lower than a randomly chosen
non-defaulter, i.e. `AUC(-score, default)`.

## Sample rules

- Read the file once; never fit anything on the outcome.
- Drop rows with neither FICO bound, or with missing `annual_inc` or
  `installment`.
- Drop rows whose status is not terminal (`Fully Paid`, `Charged Off`,
  `Default`).
- Keep the first row per `id` if duplicate ids appear.
- Report every exclusion count next to `n`.

## Hypotheses and decision rules

Three hypotheses, tested in this order. Family-wise alpha 0.05, Holm-corrected;
report raw and adjusted p where a bootstrap p is available.

**H1 (ranking).** The multiplicative score ranks defaulters better than the
additive score: `AUC_mult - AUC_add > 0`.
- Estimate: difference in AUC on the full scored sample.
- Uncertainty: percentile bootstrap over loans, 1,000 resamples, seed
  `20261220`; report the 95% CI and the one-sided share of resamples with a
  difference at or below 0.
- Support: CI excludes 0 and one-sided p < 0.05/3.

**H2 (hidden zeros).** Among loans in the top half of the additive score, those
with a pillar at or below 0.05 default more than top-half loans without one.
- Report counts, share, both default rates, and the weakest-pillar breakdown.
- Support: the hidden-zero default rate is higher, with a two-proportion
  bootstrap 95% CI for the difference excluding 0.

**H3 (within-band).** Holding the additive score fixed inside deciles, the
lower-multiplicative half defaults more than the upper-multiplicative half.
- Primary statistic: sample-size-weighted mean of the within-decile default-rate
  gaps (low minus high).
- Support: bootstrap 95% CI excludes 0. Bands with an empty side are reported
  but do not contribute a gap.

A result contrary to an hypothesis is reported as contrary. H1 without H2/H3
means the scores differ for reasons other than zero-collapse; H2/H3 without H1
means the mechanism is visible locally but does not move global ranking.

## Pillar-independence diagnostic (required, not a hypothesis)

The HIRM audit (2026-12-18) found its R dimension inert because it was nearly
collinear with Phi (r = 0.822): a three-dimension model was effectively 1D. The
same failure is possible here, so the run must report:

- pairwise Pearson correlations of the three pillars;
- the AUC of each two-pillar score (drop one pillar, recompute additive and
  multiplicative), so a pillar that adds nothing to ranking is visible.

This does not change the hypotheses. It is reported even when H1–H3 hold, and a
pillar with near-unit correlation to another is called out explicitly.

## Leakage and degrees of freedom

- `grade`, `sub_grade`, `int_rate`, `loan_amnt`, `purpose`, and every other
  Lending Club model output or pricing field are **not** inputs. Using them
  would test Lending Club's score, not the composition rule.
- No coefficient, cut point or scaling constant is fitted on the outcome.
- The three constants that could be moved (FICO floor/ceiling, coverage 2/10,
  zero threshold 0.05) are fixed here; robustness runs may vary the zero
  threshold to 0.02 and 0.10, and report the primary result unchanged.

## Robustness (reported, not used to pick the headline)

- `--include-late` outcome.
- zero threshold 0.02 and 0.10.
- excluding the 2007–2009 crisis vintages, if an issue-date column is mapped.
- a random 10% subsample to confirm the bootstrap is not driven by n alone.

## Falsifiers

The credit-domain claim fails if, on the full public file, the multiplicative
score does **not** beat the additive score on default ranking (H1 unsupported),
or if the hidden-zero and within-band gaps are absent (H2/H3 unsupported) while
pillar correlations are far from collinear. A finding that `clean` is inert
because it is collinear with `history` would be a genuine negative result for
using three pillars here, and would be reported as such.

## What cannot be done in this sandbox

The data file is not in the repo and there is no network, so the real run is
deferred. Nothing in this document depends on having seen it.
