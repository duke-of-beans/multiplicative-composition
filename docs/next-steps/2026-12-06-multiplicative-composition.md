# Multiplicative-Composition — next step, 2026-12-06

Order: wo-20261204-b3921318. Intention 31: submit MC Paper 1 to arXiv econ.TH (endorsement code 4EWXUO), MOIRÉ to cs.CR after David review, HIRM next (prior-art deep-read).

## What was done

MC Paper 1 submission is still blocked on the endorsement code (external email send — out of scope: "never send messages"). MOIRÉ isn't in this repo and needs David's review first. The open `NEEDS DAVID` question from `docs/next-steps/2026-11-29-multiplicative-composition.md` (keep both Table 1 + Table 2 in Paper 1, or replace Table 1's Δ-column with Table 2's ρ̂ intervals) is still unanswered — no commits since 2026-11-29 touch `papers/paper1/paper_v2.tex`. So the one concrete, finishable-in-this-run step toward the intention was the HIRM item explicitly named next: "prior art deep-read."

Did the deep-read (network was available this session, unlike the 2026-11-29 run which noted "no network"):
- Read Tononi IIT (2004/2008/3.0) via Cerullo 2015 critique (PMC4574706, full text), IEP entry, and abstracts: Φ is a scalar from a minimum-information-partition calculation, not a product of independent sub-measures. No multiplicative precursor to HIRM's C = Φ×R×D found. Flagged a real risk: HIRM's Φ and IIT's Φ are the same symbol for different objects — needs explicit disambiguation in HIRM's notation.
- Read Dehaene & Changeux GNW (2011) via secondary sources (Wikipedia, review summaries): ignition is a nonlinear threshold/bifurcation, qualitatively AND-like but never formalized as multiplicative. Primary PDF (open-access, unicog.org) was fetched but came back as an unreadable binary stream — this sandbox has no `pdftoppm`, so `Read` can't render it and `WebFetch` can't extract text from it.
- Read Friston's free-energy principle (2010) via Wikipedia's derivation of the formal equation: F = complexity (KL divergence) − accuracy (expected log-likelihood) — explicitly additive/subtractive, no zero-collapse structure. Good adversarial *support* citation for HIRM (a leading unified brain theory uses additive composition, not multiplicative). Primary PDF (UCL author repo) fetched but same unreadable-binary problem as GNW.
- Wrote `research/HIRM_PRIOR_ART_DEEP_READ.md` with the full findings, per-source gaps, and a one-paragraph MC-connection synthesis for the HIRM paper's related-work section.
- Updated `BACKLOG.md` P2 "HIRM Paper" section to mark both items partial with dated annotations pointing at the new research note, matching the repo's existing annotation style.
- Confirmed (again) the HIRM paper itself is not in this repo — same finding as the 2026-11-29 note for MOIRÉ. This note lives here because the BACKLOG item requesting the deep-read is in this repo's BACKLOG.md.

## Evidence

- `research/HIRM_PRIOR_ART_DEEP_READ.md` — full citations, per-source findings, and the synthesis paragraph.
- `BACKLOG.md` P2 "HIRM Paper" section — two items annotated 2026-12-06 with pointers to the note.
- WebFetch of `https://en.wikipedia.org/wiki/Free_energy_principle` returned the explicit equation `F(s,mu) = D_KL[q_mu(psi)||p(psi|m)] - E_q[log p(s|psi,m)]` (complexity − accuracy): additive, confirmed not multiplicative, no zero-collapse term.
- WebFetch of `https://pmc.ncbi.nlm.nih.gov/articles/PMC4574706/` (Cerullo 2015) confirmed Φ is computed via a minimum-information-partition search, not a product of sub-measures.
- WebFetch of both `http://www.unicog.org/publications/DehaeneChangeux_ReviewConsciousness_Neuron2011.pdf` and `https://www.fil.ion.ucl.ac.uk/~karl/The%20free-energy%20principle%20A%20unified%20brain%20theory.pdf` succeeded in reaching the files (692.6KB and 3.1MB PDFs saved locally under `.claude/projects/.../tool-results/`) but both came back as undecoded binary PDF streams; `Read` on those paths failed with `pdftoppm is not installed`.
- `git log --oneline -10` in the cloned worktree confirmed no commits since `ddb834b` (2026-11-29, "paper: revise Paper 1 v2 to the unit-invariance axiom") have touched `papers/paper1/paper_v2.tex`, so the 2026-11-29 NEEDS DAVID question is still open.

## Next step after this one

1. Read Balduzzi & Tononi 2008 ("Integrated Information in Discrete Dynamical Systems") in full — the actual closest mathematical precursor to HIRM/MC's geometric claims, flagged twice already in `research/WHETSTONE_ADVERSARIAL.md` (lines 86, 191, 198) and now a third time here. This is the real P0, not the three headline theories.
2. Get a working PDF-text path (install `poppler-utils` so `pdftoppm` exists, or fetch HTML/plain-text mirrors) and do primary reads of Dehaene & Changeux 2011 and Friston 2010 to confirm this note's secondary-source characterizations before citing either directly in a HIRM paper draft.
3. Draft the HIRM paper's related-work section using the synthesis in `research/HIRM_PRIOR_ART_DEEP_READ.md` — but that paper lives in a separate project/repo, not this one.
4. Paper 1 (MC) stays on hold pending David's answer to the 2026-11-29 NEEDS DAVID table-format question, and submission stays blocked on the arXiv endorsement email (not attempted here; it is an external message send). MOIRÉ stays blocked on David's review and isn't in this repo.
