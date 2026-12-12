"""
additive_audit -- check whether a composite score hides failures.

Many scores (ratings, rankings, indices, rubrics) add or average their parts. When the
parts are different things that cannot stand in for each other, an average lets a
strong part hide a failing one. The only way to combine such parts that does not
depend on the units they are measured in is the weighted geometric mean (proven in
Lean 4: duke-of-beans/multiplicative-composition, lean/MC/Basic.lean).

This tool answers four questions about any table of scores:

  1. CAN this index hide a zero?   How far the average and the geometric mean
                                   disagree (correlation, share of pairs whose order
                                   flips). If they barely disagree, the choice does
                                   not matter for this index and the audit stops.
  2. WHERE is it hiding zeros?     Rows that score well on the average while one part
                                   is at or near the bottom.
  3. WHO moves?                    Rows that change half (or quartile) when scored
                                   multiplicatively.
  4. DOES it matter?  (optional)   Given an outcome column measured independently,
                                   does the weakest part predict the outcome once the
                                   average is known?

Usage:
  python additive_audit.py data.csv --parts a b c [--weights 1 1 2] [--id name]
         [--score existing_score] [--zero 0] [--floor 1] [--outcome y --lower-is-better]
         [--out report]          writes report.json and report.md

Only numpy and pandas are required (statsmodels optional, for question 4).
"""
import argparse
import json

import numpy as np
import pandas as pd


def pair_flip_share(a, g, exact_up_to=2500, sample=2_000_000, seed=0):
    """Share of pairs whose order differs between two scorings. Exact for small tables;
    for large tables a fixed-seed random sample of pairs (memory stays small)."""
    n = len(a)
    if n < 2:
        return 0.0
    if n <= exact_up_to:
        iu = np.triu_indices(n, 1)
        da = np.sign(a[iu[0]] - a[iu[1]])
        dg = np.sign(g[iu[0]] - g[iu[1]])
        return float(((da * dg) < 0).mean())
    rng = np.random.default_rng(seed)
    i, j = rng.integers(0, n, sample), rng.integers(0, n, sample)
    keep = i != j
    i, j = i[keep], j[keep]
    return float(((np.sign(a[i] - a[j]) * np.sign(g[i] - g[j])) < 0).mean())


def audit(df, parts, weights=None, id_col=None, score=None, zero=0.0, floor=None,
          outcome=None, lower_is_better=False, top=0.5):
    d = df.copy()
    for p in parts + ([score] if score else []) + ([outcome] if outcome else []):
        d[p] = pd.to_numeric(d[p], errors="coerce")
    d = d.dropna(subset=parts).reset_index(drop=True)
    w = np.array(weights if weights else [1.0] * len(parts), float)
    w = w / w.sum()
    X = d[parts].to_numpy(float)
    lo = X.min()
    if floor is None:     # 1% of the observed range, so zeros stay visible on a log scale
        floor = max((X.max() - lo) * 0.01, 1e-9)
    shift = -lo + floor if lo <= 0 else 0.0
    d["additive"] = X @ w
    d["multiplicative"] = np.exp(np.log(np.maximum(X + shift, floor)) @ w) - shift
    d["weakest_part"] = [parts[i] for i in X.argmin(axis=1)]
    d["weakest_value"] = X.min(axis=1)
    rep = dict(rows=int(len(d)), parts=parts, weights=w.round(4).tolist(), zero_threshold=zero)
    if score:
        rep["existing_score_vs_weighted_average_max_abs_diff"] = round(float((d[score] - d.additive).abs().max()), 6)

    # 1. can it hide zeros?
    a, g = d.additive.to_numpy(), d.multiplicative.to_numpy()
    flips = pair_flip_share(a, g)
    rep["can_hide_zeros"] = dict(
        correlation_average_vs_geometric=round(float(np.corrcoef(a, g)[0, 1]), 4),
        share_of_pairs_whose_order_flips=round(flips, 4),
        verdict=("little room: the two scorings almost always agree" if flips < 0.02 else
                 "real room: the scoring choice changes the order for many pairs"))

    # 2. hidden zeros
    cut = d.additive.quantile(1 - top)
    hz = d[(d.additive >= cut) & (d.weakest_value <= zero)]
    upper = d[d.additive >= cut]
    rep["hidden_zeros"] = dict(rule=f"top {int(top * 100)}% by average, with a part <= {zero}",
                               rows_in_top=int(len(upper)), with_hidden_zero=int(len(hz)),
                               share=round(len(hz) / max(len(upper), 1), 4),
                               by_part=hz.weakest_part.value_counts().to_dict(),
                               examples=hz.sort_values("additive", ascending=False)
                               [([id_col] if id_col else []) + parts + ["additive", "multiplicative"]]
                               .head(15).round(3).to_dict("records"))

    # 3. who moves
    ra, rg = d.additive.rank(pct=True), d.multiplicative.rank(pct=True)
    rep["movers"] = dict(top_half_by_average_but_bottom_half_by_geometric=int(((ra >= 0.5) & (rg < 0.5)).sum()),
                         top_quartile_by_average_but_not_by_geometric=int(((ra >= 0.75) & (rg < 0.75)).sum()))

    # 4. does it matter?
    if outcome:
        try:
            import statsmodels.formula.api as smf
            m = d.dropna(subset=[outcome]).copy()
            sign = -1.0 if lower_is_better else 1.0
            m["y"] = sign * (m[outcome] - m[outcome].mean()) / m[outcome].std()
            m["avg_z"] = (m.additive - m.additive.mean()) / m.additive.std()
            m["weak_z"] = (m.weakest_value - m.weakest_value.mean()) / m.weakest_value.std()
            f = smf.ols("y ~ avg_z + weak_z", data=m).fit(cov_type="HC1")
            rep["does_it_matter"] = dict(
                outcome=outcome, n=int(f.nobs), oriented="higher is better" if not lower_is_better else "flipped so higher is better",
                average=dict(coef=round(float(f.params.avg_z), 4), p=float(f.pvalues.avg_z)),
                weakest_part_given_average=dict(coef=round(float(f.params.weak_z), 4), p=float(f.pvalues.weak_z)),
                reading=("weakest part adds information beyond the average" if f.pvalues.weak_z < 0.05 and f.params.weak_z > 0
                         else "no evidence here that the weakest part matters beyond the average"))
        except ImportError:
            rep["does_it_matter"] = "statsmodels not installed"
    return rep, d


def to_markdown(rep):
    c, h, m = rep["can_hide_zeros"], rep["hidden_zeros"], rep["movers"]
    lines = ["# Additive audit", "",
             f"Rows: {rep['rows']}. Parts: {', '.join(rep['parts'])}.", "",
             "## 1. Can this score hide a zero?",
             f"Order flips between averaging and multiplying for {c['share_of_pairs_whose_order_flips']:.1%} of pairs "
             f"(correlation {c['correlation_average_vs_geometric']}). Verdict: {c['verdict']}.", "",
             "## 2. Hidden zeros",
             f"{h['with_hidden_zero']} of {h['rows_in_top']} rows in the top group ({h['share']:.1%}) have a part at or below "
             f"the zero threshold. By part: {h['by_part']}.", "",
             "## 3. Who moves",
             f"{m['top_half_by_average_but_bottom_half_by_geometric']} rows are in the top half by average but the bottom half "
             f"when multiplied.", ""]
    if isinstance(rep.get("does_it_matter"), dict):
        x = rep["does_it_matter"]
        lines += ["## 4. Does it matter?",
                  f"Outcome {x['outcome']} (n={x['n']}): weakest part given the average, coefficient "
                  f"{x['weakest_part_given_average']['coef']} (p={x['weakest_part_given_average']['p']:.3g}). {x['reading']}.", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Check whether a composite score hides failures.")
    ap.add_argument("csv")
    ap.add_argument("--parts", nargs="+", required=True)
    ap.add_argument("--weights", nargs="+", type=float)
    ap.add_argument("--id")
    ap.add_argument("--score")
    ap.add_argument("--zero", type=float, default=0.0)
    ap.add_argument("--floor", type=float)
    ap.add_argument("--top", type=float, default=0.5)
    ap.add_argument("--outcome")
    ap.add_argument("--lower-is-better", action="store_true")
    ap.add_argument("--out", default="audit_report")
    a = ap.parse_args()
    rep, _ = audit(pd.read_csv(a.csv), a.parts, a.weights, a.id, a.score, a.zero, a.floor,
                   a.outcome, a.lower_is_better, a.top)
    with open(a.out + ".json", "w") as f:
        json.dump(rep, f, indent=1, default=str)
    with open(a.out + ".md", "w") as f:
        f.write(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
