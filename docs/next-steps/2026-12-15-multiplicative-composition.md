# Multiplicative-Composition — next step, 2026-12-15

Order: wo-20261212-b6e2a0b4 (also serves wo-20261213-189a5bf0). Intention 31: submit MC Paper 1 to arXiv econ.TH (blocked on endorsement code 4EWXUO), submit MOIRÉ to cs.CR after David review, then HIRM (prior-art deep-read).

## NEEDS DAVID

Two questions, both about the arXiv submission form, neither answerable by an agent:

1. **The metadata abstract must be shortened.** arXiv's abstract field is capped at 1920 characters (plain text, no LaTeX). The paper's abstract is **3192** plain characters — 1272 over. A candidate at **1665** characters is in this note under "Abstract field (candidate)". Exact question: **approve the 1665-character candidate as the arXiv metadata abstract (the PDF keeps the full abstract), or name the sentences you want kept instead?** My cut drops the "nine independent derivations ... it is a law" paragraph and the policy/O-Ring paragraph from the metadata, and keeps the theorem, the unit-invariance contrast and the empirical record.

2. **The endorsement email is drafted and ready; sending it is yours.** Exact text in `research/ARXIV_ENDORSEMENT_ASK.md`, addressed to Pitz with a one-line variant for Ferraz. It needs the abstract from (1) pasted in. Question: **send to Pitz first (as STATUS.md prefers), or to both on the same day?**

Also still open from 2026-11-29 and unanswered: keep both Table 1 (Δ Spearman) and Table 2 (ρ̂ intervals) in Paper 1, or replace Table 1's Δ column. Not touched here — no commits have changed `papers/paper1/paper_v2.tex` since 2026-11-29.

## What was done

Two artifacts, both aimed at the one step that actually unblocks submission rather than at more research:

1. **`tools/arxiv_preflight/preflight.py` + `tools/arxiv_preflight/test_preflight.py`** — an offline arXiv upload preflight (standard library only; this sandbox has no `pdflatex`, so an upload check that needs TeX would be untestable here). Fourteen checks: `\documentclass`, document environment, environment balance, brace balance, abstract present, abstract fits the 1920-character metadata field, `\title`/`\author`, every `\cite` has a `\bibitem`, every `\bibitem` is cited (warning), every `\ref`/`\eqref`/`\autoref` target has a `\label`, no `\write18`/`\openout`, `\input`/`\includegraphics` targets exist and are relative, body is ASCII. Comments are stripped before every check, so a commented-out `\cite{ghost}` is not a finding. `--json` for machine use; `--abstract-field` prints the longest sentence-prefix of the abstract that fits 1920 characters.

2. **`research/ARXIV_ENDORSEMENT_ASK.md`** — how arXiv endorsement works for a first `econ.TH` submission (code tied to title+abstract, per-person-per-category, citation is not a conflict of interest), a five-person shortlist ordered by strength of hook drawn only from the paper's own bibliography (Pitz, Ferraz, Jones, Milgrom, Kremer), a ready-to-send email, and an explicit list of what could not be verified offline (who currently holds `econ.TH` endorsement rights; addresses for Jones/Milgrom; whether `4EWXUO` is still live after the title/abstract edits).

Not advanced: MOIRÉ (not in this repo; blocked on David's review), HIRM (prior-art deep-read landed 2026-12-06, `research/HIRM_PRIOR_ART_DEEP_READ.md`), and the Paper 1 source-verification item (needs the sources; no network).

## Evidence

Test suite (15 tests, all pass):

```
$ python3 -m unittest discover -s tools/arxiv_preflight -v
test_absolute_path_fails (test_preflight.TestPreflight.test_absolute_path_fails) ... ok
test_abstract_field_trims_on_sentence_boundary (test_preflight.TestPreflight.test_abstract_field_trims_on_sentence_boundary) ... ok
test_clean_source_is_ready (test_preflight.TestPreflight.test_clean_source_is_ready) ... ok
test_comments_do_not_count (test_preflight.TestPreflight.test_comments_do_not_count) ... ok
test_long_abstract_fails (test_preflight.TestPreflight.test_long_abstract_fails) ... ok
test_missing_abstract_fails (test_preflight.TestPreflight.test_missing_abstract_fails) ... ok
test_missing_bibitem_fails (test_preflight.TestPreflight.test_missing_bibitem_fails) ... ok
test_missing_graphic_fails_when_base_dir_given (test_preflight.TestPreflight.test_missing_graphic_fails_when_base_dir_given) ... ok
test_nonascii_is_a_warning_only (test_preflight.TestPreflight.test_nonascii_is_a_warning_only) ... ok
test_shell_escape_fails (test_preflight.TestPreflight.test_shell_escape_fails) ... ok
test_unbalanced_braces_fail (test_preflight.TestPreflight.test_unbalanced_braces_fail) ... ok
test_unbalanced_environment_fails (test_preflight.TestPreflight.test_unbalanced_environment_fails) ... ok
test_uncited_bibitem_is_a_warning (test_preflight.TestPreflight.test_uncited_bibitem_is_a_warning) ... ok
test_undefined_reference_fails (test_preflight.TestPreflight.test_undefined_reference_fails) ... ok
test_paper1_hard_checks (test_preflight.TestRealPaper.test_paper1_hard_checks) ... ok

----------------------------------------------------------------------
Ran 15 tests in 0.037s

OK
```

The one non-obvious test is `test_paper1_hard_checks`: it asserts that the *only* blocking failure on the real `papers/paper1/paper_v2.tex` is the abstract-length gap, and that the trimmed field fits. It fails if a new fault lands in the paper or if the gap is fixed without the test being updated.

Preflight on the real paper:

```
$ python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex
arXiv preflight: papers/paper1/paper_v2.tex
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

`--abstract-field` returns 1809 characters raw; with the display equation replaced by prose it is 1665 (below).

The manuscript itself was not edited. The LaTeX compile and the docx regeneration still cannot be tested here (`which pdflatex latexmk` empty, no pandoc), so `VERDICT` means "no mechanical upload fault other than the abstract length", not "compiles".

## Abstract field (candidate)

1665 characters, plain text, no LaTeX. The PDF keeps the full 3192-character abstract; this is only for arXiv's metadata form.

> When independent dimensions combine to produce an emergent property -- an output that requires all dimensions and tolerates the absence of none -- the composition function is not a matter of modeling preference. We prove that once the dimensions carry independent units it is uniquely determined. Three axioms -- per-dimension unit invariance, continuity and necessity -- admit exactly one composition function: the weighted product f(x) = k prod_i x_i^alpha_i with k > 0 and every alpha_i > 0. This is the power-law (Cobb-Douglas) form; the product form, separability and zero-collapse are derived, not assumed. The proof applies Aczel's theory of functional equations (1966) to the problem of emergence. The unit-invariance axiom separates this result from the wider family of zero-collapsing compositions: the harmonic mean, every CES function with rho < 0, and the minimum also collapse to zero, but all require a common unit, and only the power law does not. We validate the result empirically on thirteen real-world datasets from materials science to macroeconomics, over 127,000 observations. The multiplicative model is more predictive than the additive alternative in seven of eight primary tests, with the eighth a statistical tie; three supplementary tests mark the boundary -- two additive wins traced to a ceiling effect and misspecified dimensions, and a tie in a domain whose dimensions are substitutable, exactly where the theory predicts the multiplicative advantage should vanish. Direct estimates of the CES elasticity place one measured dataset on the zero-collapse side of the multiplicative point, one at it, and two on the substitutable side.

Dropped relative to the paper abstract: the "nine independent derivations ... it is a law that has been repeatedly discovered" paragraph, and the marginal-ratio/O-Ring policy paragraph. Both are the paper's strongest rhetoric and weakest fit for a 1920-character field.

## Next step after this one

1. David answers the two questions above; paste (1) into `research/ARXIV_ENDORSEMENT_ASK.md` and send the email. On endorsement, upload `paper_v2.tex` as primary `econ.TH`, cross-list `econ.GN` if desired.
2. `python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex` should then read `VERDICT: READY`; wire it into CI (`.github/workflows/`) so a later paper edit cannot silently break the upload.
3. Close the remaining Paper 1 items on a machine with TeX: `pdflatex` twice, check the 5 tables render, regenerate `paper1_v2.docx` with pandoc, then the same preflight on the compiled PDF's source tree.
4. MOIRÉ next only after David reviews it — the draft is not in this repo (unchanged conclusion of 2026-11-29 and 2026-12-06).
