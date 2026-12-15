# arxiv_preflight

Offline preflight for an arXiv LaTeX upload. No TeX engine, no network, standard library only.

It does not prove the paper compiles. It catches the mechanical faults that make an upload fail or waste an endorser's time: unresolved `\cite`, undefined `\ref`, unbalanced environments or braces, `\write18` shell escape, missing `\input`/`\includegraphics` files, absolute paths, a non-ASCII body, and an abstract longer than arXiv's 1920-character metadata field.

## Run it

```
python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex
python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex --json
python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex --abstract-field
```

Exit status 0 = ready (warnings allowed), 1 = blocking fault. `--abstract-field` prints the longest sentence-prefix of the paper's abstract that fits the 1920-character arXiv metadata limit, for pasting into the submission form.

## Tests

```
python3 -m unittest discover -s tools/arxiv_preflight -v
```

15 tests: one per check, plus a guard on the real `papers/paper1/paper_v2.tex` that fails if a new blocking fault appears or if the known abstract-length gap is closed without updating the test.

## Result on MC Paper 1 (2026-12-15)

13 of 14 checks pass; the one failure is real — the abstract is 3192 plain characters against arXiv's 1920-character metadata field. See `docs/next-steps/2026-12-15-multiplicative-composition.md`.
