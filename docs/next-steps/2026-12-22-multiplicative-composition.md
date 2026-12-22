# Multiplicative-Composition — next step, 2026-12-22

Order: wo-20261220-005b0e3a. Intention 31: submit MC Paper 1 to arXiv econ.TH
(blocked on endorsement code 4EWXUO), submit MOIRÉ to cs.CR after David review,
then HIRM (prior-art deep-read).

## NEEDS DAVID

These two are the only things still standing between the paper and an arXiv
upload; both are yours to answer, and both were already open in
`docs/next-steps/2026-12-15-multiplicative-composition.md`. Nothing an agent can
do offline unblocks them.

1. **Approve the arXiv metadata abstract.** arXiv caps the abstract field at
   1920 plain characters; the paper's abstract is 3192. The preflight tool flags
   this as the one failing check. A 1665-character candidate is in the
   2026-12-15 note under "Abstract field (candidate)". Exact question:
   **approve that 1665-character cut as the metadata abstract (the PDF keeps the
   full abstract), or name the sentences to keep instead?**

2. **The endorsement email is drafted and ready; sending it is yours.** Text is
   in `research/ARXIV_ENDORSEMENT_ASK.md` (Pitz primary, one-line Ferraz
   variant); it needs the abstract from (1) pasted in. Exact question:
   **send to Pitz first, or to both on the same day?**

Also still open from 2026-11-29: keep both Table 1 (Δ Spearman) and Table 2 (ρ̂
intervals) in Paper 1, or replace Table 1's Δ column.

## What was done

Closed the leftover from the unit-invariance revision: the O-Ring section still
stated the marginal inversion in its old, imprecise form ("marginal returns are
steepest at the weakest dimension"), which is false when exponents differ. The
abstract and Section 1 already used the exact ratio form; the Section 5 body did
not. This run aligns the body with the abstract, with
`research/UNIT_INVARIANCE_THEOREM.md` §4.3, and with the repo's own check C7.

1. **`papers/paper1/paper_v2.tex`, Section 5 (The O-Ring Inversion), five
   sentences corrected** to the exact statement: at a common point
   `∂f/∂x_i = f · α_i / x_i` shares the factor `f`, so the marginals are ordered
   exactly as `α_i / x_i`. "Invest in the weakest dimension" is now "invest in
   the dimension weakest *relative to its weight*", with an explicit note that
   equal exponents reduce this to the weakest dimension. Fixed at: the paragraph
   after Eq. (marginal), the compassion/efficiency paragraph, the positive/
   normative remark, the quantitative illustration (now says "with equal
   exponents"), and the broader-implications paragraph (which had the flatly
   false "steepest when x_i is smallest"). The `x_i/α_i` statement in the
   Theory-of-Constraints paragraph was already correct and is unchanged.

2. **`data/tests/marginal_inversion_check.py`** — new numpy-only regression
   check (the existing `unit_invariance_checks.py` needs sympy, which is not
   installed in this sandbox, so its C7 cannot run here). Five checks pin the
   corrected claim: `argmax ∂f/∂x_i == argmax α_i/x_i` over 1000 random
   unequal-exponent draws; equal exponents reduce to `argmin x_i`; an explicit
   counterexample where the smallest `x_i` is **not** the max-marginal dimension
   (so the old wording names the wrong dimension); the sign of `d/dx(∂f/∂x_i)`
   follows `α_i` alone; and a budget-consistency check that a small equal-cost
   investment raises `f` most where `α_i/x_i` is largest.

3. **`STATUS.md`** — corrected three stale statements that said the paper was
   "not yet edited" / "ON HOLD: section 2 axioms to be revised". The Section 2
   unit-invariance revision (commit `ddb834b`) was already in `paper_v2.tex`;
   STATUS had not caught up. This matters because the 2026-12-15 note already
   wrongly recorded "no commits have changed `paper_v2.tex` since 2026-11-29".

## Evidence

New marginal-inversion checks (all pass, exit 0):

```
$ python3 data/tests/marginal_inversion_check.py
PASS  M1  argmax d f/d x_i == argmax alpha_i / x_i over 1000 random unequal-exponent draws
PASS  M2  with equal exponents, argmax marginal == argmin x_i
PASS  M3  smallest x is dim 0 but largest marginal is dim 1 (marginals [0.8, 12.0])
PASS  M4 alpha=2.0  d/dx (df/dx) sign 1 (concave when alpha<1, convex when alpha>1)
PASS  M4 alpha=0.5  d/dx (df/dx) sign -1 (concave when alpha<1, convex when alpha>1)
PASS  M5  equal-cost unit investment raises f most at argmax alpha_i/x_i (gains [0.4001, 0.04, 0.04])
```

arXiv preflight after the edits — no structural regression; the only failure is
the known metadata-abstract length, which needs David (above):

```
$ python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex
  [PASS] documentclass: \documentclass found
  [PASS] document environment: document environment opened and closed
  [PASS] environments balanced: all environments balanced
  [PASS] braces balanced: braces balanced
  [PASS] abstract present: 3192 plain characters
  [FAIL] abstract fits arXiv field: 3192 plain characters, limit 1920; needs a shorter metadata abstract
  [PASS] title present: \title
  [PASS] author present: \author
  [PASS] citations resolved: every \cite has a \bibitem
  [PASS] bibliography used: every \bibitem is cited
  [PASS] references resolved: every reference target has a \label
  [PASS] no shell escape: none
  [PASS] source files present: no external files referenced
  [PASS] ascii source: pure ASCII
14 checks, 1 failed, 0 warnings, 13 passed
VERDICT: NOT READY
```

Preflight test suite still green (unchanged by this run):

```
$ python3 -m unittest discover -s tools/arxiv_preflight
Ran 15 tests in 0.025s

OK
```

`unit_invariance_checks.py` could not be run: it imports `sympy`, which is not
installed and cannot be installed in this sandbox. `numpy` (2.3.5) is present,
which is why the new check is numpy-only.

No `pdflatex` in this sandbox, so the .tex was not compiled; the edits are plain
prose (no new commands, environments or macros) and the preflight balance/ref
checks above confirm structural integrity.

## Next step after this one

1. David answers the two questions above. That is the gate on submission.
2. On approval: paste the metadata abstract into `research/ARXIV_ENDORSEMENT_ASK.md`,
   send the endorsement email, and on endorsement upload `paper_v2.tex` as
   primary `econ.TH` (cross-list `econ.GN` if desired).
3. Independent of the endorsement wait, the HIRM prior-art deep-read remains the
   next research item: `research/HIRM_PRIOR_ART_DEEP_READ.md` still lists
   Balduzzi & Tononi 2008 (closest geometric precursor) and the primary texts of
   Dehaene & Changeux 2011 / Friston 2010 as unread — none readable in a
   no-network sandbox, so that needs a networked session, not this one.
