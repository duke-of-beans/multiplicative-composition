# arXiv endorsement ask — MC Paper 1 (econ.TH)

**Status:** DRAFT — nothing sent. Intention 31 is blocked on this one email; sending is David's action, not the agent's.
**Date:** 2026-12-15 · Order: wo-20261212-b6e2a0b4 (also served: wo-20261213-189a5bf0)

## What an endorsement actually requires

arXiv will not accept a first submission from an author with no prior submission history in a category until an established submitter in that category endorses them. The mechanics that matter for this paper:

1. David generates an **endorsement code** from the arXiv submission form after starting the upload of `papers/paper1/paper_v2.tex` with **primary category `econ.TH`**. The code (STATUS.md records `4EWXUO`) is tied to that paper's title + abstract, so it is regenerated if either changes.
2. David sends the code, the **title**, the **abstract** and the **category** to the endorser. The endorser enters the code at `arxiv.org/auth/endorse`; they do not need an arXiv account at David's institution, only a history of submissions in `econ.TH` (or a related category, at arXiv's discretion).
3. Endorsement is per-person-per-category, not per-paper: one endorsement covers future `econ.TH` submissions.
4. arXiv's own rule: an endorser should not endorse someone from their own institution or recent collaborator without disclosure. **Citation is not collaboration**, so citing the endorser's work is not disqualifying — it is the standard hook.

## Shortlist, drawn from this paper's own bibliography

Ordered by strength of the hook, not by likelihood (likelihood cannot be checked offline — see "Cannot verify" below).

| Rank | Person | Hook in the paper | Why plausible |
|---|---|---|---|
| 1 | **Thomas Pitz** (thomas.pitz@hochschule-rhein-waal.de) | Cited as the game-theoretic independent derivation: Pitz & Ferraz 2026, "cohesion-sensitive power indices" (`pitz2026`), and named in the abstract's list of nine independent derivations. The paper's axiom (necessity / zero-collapse) is exactly the coalition-feasibility structure of that work. | Already the intended endorser in STATUS.md and BACKLOG.md ("target Pitz & Ferraz", "either alone suffices"). He is a cooperative-game-theory specialist; his own preprint is on arXiv (`arXiv:2603.27220`), so he has submission history. |
| 2 | **Vinicius Ferraz** (vinicius@singularity.inc) | Co-author of `pitz2026`. | Same hook. Risk: a non-academic address; `econ.TH` endorsement needs a tracked submission history, which an industry author may not have. |
| 3 | **Charles I. Jones** (jones2011) | Cited for weak-link / intermediate-goods theory — the closest mainstream-economics relative of zero-collapse. | Writes on exactly the marginal-return structure the paper inverts. No contact address in the paper; would need a public faculty page lookup (network — not available in this run). |
| 4 | **Paul Milgrom** (milgrom1990) | Cited for complementarity in manufacturing ("the economics of modern manufacturing"). | Complementarity is the paper's subject. Very high profile; low response odds. |
| 5 | **Michael Kremer** (kremer1993) | The O-Ring paper the title inverts. | Strongest intellectual hook of all (the paper's headline is a reversal of his conclusion), weakest odds for the same reason — the ask is "endorse a paper that inverts your result". |

Luce (1959), Aczél (1966/1986), Ebert–Welsch (2004), Tsui–Weymark (1997) are dead or outside `econ.TH`; they are measurement-theory citations, not endorsers.

## The email (ready to send, one recipient at a time)

Subject: `arXiv econ.TH endorsement request — "Axiomatic Characterization of Multiplicative Aggregation"`

> Dear Professor Pitz,
>
> I am writing to ask whether you would be willing to endorse me for submission to arXiv's `econ.TH` category. I have a code from arXiv (4EWXUO) that you would enter at arxiv.org/auth/endorse; it takes about a minute.
>
> The paper is *Axiomatic Characterization of Multiplicative Aggregation: On Zero-Collapse and the O-Ring Inversion* (David E. Kirsch, independent researcher). Its claim is that once independent dimensions carry independent units, the composition function is uniquely the weighted power law: three axioms (per-dimension unit invariance, continuity, necessity) admit exactly one form, and zero-collapse follows as a corollary rather than an assumption. The paper connects directly to your work with Vinicius Ferraz on cohesion-sensitive power indices — coalition feasibility is a non-substitutable dimension in exactly this sense, and I cite that preprint as one of the independent derivations of the same functional form.
>
> Abstract: [paste the arXiv metadata abstract — see `docs/next-steps/2026-12-15-multiplicative-composition.md`, "Abstract field" section]
>
> Paper: attached as PDF (LaTeX source available on request).
>
> If `econ.TH` is not a category you endorse in, I would be grateful for a pointer to someone who is.
>
> Thank you for considering it.
>
> David E. Kirsch
> david@davidkirsch.me · https://davidkirsch.me

A second, shorter variant for Ferraz is the same text with "your work with Thomas Pitz" and the same code.

## Cannot verify offline

- Whether Pitz or Ferraz currently hold `econ.TH` endorsement privileges (arXiv shows this only to the endorser, at the endorse URL).
- Any current email address for Jones or Milgrom; the paper gives none.
- Whether `4EWXUO` is still live: codes expire, and `papers/paper1/paper_v2.tex` has changed since it was recorded (title and abstract paragraph on the nine derivations). Regenerate at upload time if arXiv rejects it.

## Why this is the right next step

Every other Paper 1 item is either done (revision, property tests 25/25, Lean Theorem 1) or blocked on a capability or a decision: source verification and a LaTeX compile need a tooled machine, the docx needs pandoc, MOIRÉ needs David's review and is not in this repo. The endorsement email is the only remaining step that needs nothing but David's hand and this text.
