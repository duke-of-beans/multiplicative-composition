# Multiplicative-Composition — next step, 2026-12-20

Order: wo-20261220-dbbf0e7c. Intention 45 (Multiplicative Composition), step (2):
Lending Club credit audit.

## NEEDS DAVID

The audit tool and its pre-registration are ready, but the loan file is not in the
repo and this sandbox has no network. Exact question: **place the public Lending
Club loan-level export (2007–2018, `loan.csv`) at
`data/lending_club/loan.csv`, or name the path you want it read from — and
confirm the full file rather than a sample, so the headline AUC uses all
terminal-status loans?**

## What was done

The previous attempt left `tools/lending_club_audit/` untracked: a working
audit tool and 20 passing tests, but no pre-registration (the tool's own
docstring cites a file that did not exist) and no record. This run closed that
gap and added the check the HIRM audit showed was missing.

1. **`research/LENDING_CLUB_CREDIT_PREREG.md`** — fixes the three credit
   pillars (history from FICO midpoint, capacity from income/installment
   coverage, clean from adverse-mark count), their exact monotone maps and
   constants, the outcome rule, sample exclusions, three hypotheses (ranking,
   hidden zeros, within-band), Holm-corrected decision rules, a bootstrap seed,
   leakage exclusions (`grade`, `sub_grade`, `int_rate` are not inputs), and
   robustness variants.

2. **Pillar-independence diagnostic** in `lending_club_audit.py`. The HIRM audit
   found R inert because it was nearly collinear with Phi (r = 0.822), making a
   three-dimension model effectively 1D. The credit audit now reports pairwise
   pillar correlations and drop-one, two-pillar AUCs, so an inert pillar cannot
   hide behind a three-pillar headline. Confirmed by test
   `test_inert_pillar_adds_nothing_when_it_is_a_copy`.

3. **Bootstrap CI for the AUC difference** (`bootstrap_auc_difference`), opt-in
   via `--bootstrap N --seed S`. The primary comparison is a point estimate
   today (82.9% vs 80.1% in the HIRM case had no interval); the credit audit
   pre-registers a percentile CI and a one-sided p instead.

4. **Five new tests** (25 total, all pass) cover the correlation shape, the inert
   copy, bootstrap determinism, the zero-resample path, and inclusion of the
   diagnostic in the JSON and Markdown report even without a bootstrap.

## Evidence

```
$ python3 -m unittest discover -s tools/lending_club_audit -v
...
Ran 25 tests in 0.317s

OK
```

Synthetic demo (fixed generator, not real loans) with the new diagnostics:

```
$ python3 tools/lending_club_audit/lending_club_audit.py --demo --bootstrap 500 --seed 20261220
...
pillar_diagnostics:
  pillar_correlations:
    history_capacity: 0.2178
    history_clean:    0.7178
    capacity_clean:   0.2888
  drop_one_pillar:
    history:    additive 0.6694  multiplicative 0.8189
    capacity:   additive 0.2748  multiplicative 0.2747
    clean:      additive 0.6173  multiplicative 0.8205
bootstrap_auc_difference:
  n_boot: 500
  mean_difference: 0.2279
  ci95: [0.165, 0.2843]
  excludes_zero: true
  p_one_sided_multiplicative_not_better: 0.0

AUC additive 0.5911, multiplicative 0.8197, difference 0.2286.
Hidden zeros: 68 of 203 top-half loans (33.5%), default 75.0% vs 3.0%.
Within-band pooled gap: 0.1224.
```

The demo proves the machinery, not the credit claim: the generator is built with
a zero-collapse group, so a large gap is expected by construction.

## Next step after this one

1. David answers the data-placement question above.
2. Run the pre-registered audit:
   `python3 tools/lending_club_audit/lending_club_audit.py data/lending_club/loan.csv --out data/results/lending_club_audit --bootstrap 1000 --seed 20261220`
3. Record the result against H1–H3 in `research/LENDING_CLUB_CREDIT_AUDIT.md`,
   together with the pillar-correlation and drop-one table. If `clean` is
   collinear with `history`, report that as the credit analogue of HIRM's inert
   R rather than burying it.
4. Only then move to step (3), the ESG audit, or step (4), ACLED outcome
   validation. arXiv endorsement (step 1) still waits on David's two answers in
   `docs/next-steps/2026-12-15-multiplicative-composition.md`.
