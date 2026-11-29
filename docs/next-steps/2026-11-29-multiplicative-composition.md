# Multiplicative-Composition — next step, 2026-11-29

Order: wo-20261128-98216eec. Intention 31: submit Paper 1 to arXiv econ.TH (endorsement code 4EWXUO), MOIRÉ to cs.CR after David review, HIRM next (prior-art deep-read).

## NEEDS DAVID

Paper 1 v2 now carries two empirical tables. Table 1 keeps the Spearman comparison ($\Delta\Spearman$, "multiplicative ahead in seven of eight primary tests"); Table 2 adds $\hat\rho$ with bootstrap intervals from `data/results/rho_profile_results.json`. The unit-invariance note (`research/UNIT_INVARIANCE_THEOREM.md` §5, finding 4) argues that the Spearman comparison mixes the composition question with the error structure, because California housing ($\hat\rho = +0.53$) and Penn World Table ($\hat\rho = +0.43$) are on the substitutable side even where $\Delta$ is positive. Exact question: **do we keep both tables (current state), or replace Table 1's $\Delta$ column with Table 2's $\hat\rho$ intervals and restate the abstract claim as "one dataset on the zero-collapse side, one at MC, two substitutable"?** Nothing else in this run depends on the answer.

## What was done

Paper 1 v2's axiomatic foundation was revised to the unit-invariance theorem in `research/UNIT_INVARIANCE_THEOREM.md`. Changes 1–7 of that note's §7 are now in `papers/paper1/paper_v2.tex`; only the external source verification and the `.docx` regeneration remain.

- Abstract and §1: "five axioms" replaced by three (per-dimension unit invariance, continuity, necessity); product form, separability and zero-collapse described as derived; "there is no third option" removed; marginal claim replaced by the ratio $(\alpha_i/x_i)/(\alpha_j/x_j)$; one sentence added reporting the measured $\rho$ positions.
- §2: old Axioms 1–5 replaced by Axiom U (`ax:unit`), Axiom C (`ax:cont`) and Axiom N (`ax:necessity`). Theorem `thm:main` is the note's Theorem 1 with the direct $N$-variable multiplicative-Cauchy proof. `cor:zero` is now a corollary, not an axiom. New table "What the theorem derives". New §2.6 states the CES family (`eq:ces`) and the $\rho$ line; §2.7 the ordinal form (Tsui–Weymark, Ebert–Welsch); §2.8 the bounded-index boundary (V-Dem, HDI).
- §3: measurement-theory subsection cites Luce 1959 and Aczél–Roberts–Rosenbaum 1986; zero-collapse reference moved to the corollary; Sprengel/Liebig reclassified as a discovery of zero-collapse ($\rho \to -\infty$), not of the product.
- §4.4: replaced the "unstable estimator" paragraph with the normalised-CES method and Table `tab:rho` (five dataset rows with $\hat\rho$ and 95\% intervals), disclosed the negative concrete exponents, the binder-pooled refit ($\Spearman = 0.907$), zero-valued ingredients handling, the datasets with no raw files, and the small pairwise-imbalance effect sizes.
- §6: "homogeneity axiom" replaced by "unit-invariance axiom" (with the bounded-index caveat); "separability axiom" replaced by "separability is derived"; circularity objection rewritten around the two checkable preconditions.
- §7: "three structural axioms"; binding-constraint paragraph restated with the marginal-ratio formula; convergence claim qualified as "only unit-free composition function".
- Bibliography: added `luce1959`, `aczel1986`, `hlp1934`, `ebert2004`, `tsui1997`.
- `BACKLOG.md`: P0 revision item annotated with what landed on 2026-11-29.

Not advanced here: MOIRÉ paper (not in this repo) and HIRM prior-art deep-read (sources not in this repo and no network).

## Evidence

Commands run in the worktree:

```
python3 -c "..."   # cite/bibitem, label/ref, environment and brace check on paper_v2.tex
git diff --stat
```

Result:

```
missing bibitems: []
uncited bibitems: []
undefined refs: []
env mismatch: {}
brace balance: 0
```

No stale references remain to the removed labels `ax:zero`, `ax:scale`, `ax:mono`, `ax:sep`, old proof equations `eq:factor`/`eq:ratio`/`eq:phi`/`eq:cauchy`, or the strings "five axioms", "five structural", "there is no third option". The strings "homogeneity" and "separability" appear only in the revised framing (derived, or explicitly labelled as the old formulation).

`python3 data/tests/unit_invariance_checks.py` could not run in this sandbox: `ModuleNotFoundError: No module named 'sympy'` (pandas is also absent). The recorded result on 2026-11-12 was 17/17 pass; the script is unchanged by this work. No LaTeX engine is installed here (`which pdflatex latexmk` returned nothing), so the paper was syntax-checked but not compiled.

## Next step after this one

1. Verify the exact theorem statements of Luce 1959, Aczél–Roberts–Rosenbaum 1986, Ebert–Welsch 2004, Tsui–Weymark 1997 and Bergson 1936 against the sources (P0 backlog item; impossible offline).
2. Compile with `pdflatex` on a machine that has it and regenerate `papers/paper1/paper1_v2.docx` via pandoc.
3. David review of the revised §2 before the arXiv upload.

Submission stays blocked on the arXiv endorsement code 4EWXUO (external message; not attempted here) and on David's review.
