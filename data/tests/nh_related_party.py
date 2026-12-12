"""
nh_related_party.py -- runs the related-party addendum of research/NH_MONEY_PREREG.md (commit d4bc14b).

Worksheet A-8-1 Part A (HCRIS code A810001), FY2023 raw cost reports:
  column 5 = amount the home booked as cost from organizations related to its owners
  column 4 = the related organization's allowable (actual) cost
  markup   = column 5 - column 4 where positive (booked above the related party's own cost)

Usage: python -I nh_related_party.py <frame.csv from nh_money_audit.py> <SNF10_2023_nmrc.csv> <out.json>
"""
import json
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

RNG = np.random.default_rng(20261210)


def boot_diff(a, b, n=2000):
    a, b = np.asarray(a.dropna()), np.asarray(b.dropna())
    d = [RNG.choice(a, len(a)).mean() - RNG.choice(b, len(b)).mean() for _ in range(n)]
    return round(float(a.mean() - b.mean()), 5), [round(float(x), 5) for x in np.percentile(d, [2.5, 97.5])]


def main(frame, nmrc, out):
    d = pd.read_csv(frame, dtype={"ccn": str})
    n = pd.read_csv(nmrc, header=None, names=["rpt", "wksht", "line", "col", "val"],
                    dtype={"wksht": str, "line": str, "col": str})
    a = n[(n.wksht == "A810001") & (n.col.isin(["00400", "00500"]))]
    w = a.pivot_table(index=["rpt", "line"], columns="col", values="val", aggfunc="sum").fillna(0)
    w = w.rename(columns={"00400": "allowable", "00500": "booked"}).reset_index()
    w["markup"] = (w.booked - w.allowable).clip(lower=0)
    # sensitivity (added after the pre-registered run): lines with a blank related-party cost (col 4 = 0) count the
    # whole booked amount as markup; the conservative version ignores those lines.
    w["markup_conservative"] = np.where(w.allowable > 0, w.markup, 0.0)
    per = w.groupby("rpt").agg(rp_booked=("booked", "sum"), rp_allowable=("allowable", "sum"),
                               rp_markup=("markup", "sum"), rp_markup_cons=("markup_conservative", "sum")).reset_index()
    d = d.merge(per, left_on="rpt_rec_num", right_on="rpt", how="left")
    for c in ["rp_booked", "rp_allowable", "rp_markup", "rp_markup_cons"]:
        d[c] = d[c].fillna(0)
    d["rp_share_opex"] = d.rp_booked / d["Less Total Operating Expense"]
    d["rp_markup_per_day"] = d.rp_markup / d["Total Days Total"]
    d["rp_markup_cons_per_day"] = d.rp_markup_cons / d["Total Days Total"]
    d["rp_any"] = (d.rp_booked > 0).astype(float)
    top = d[d.rev_q == 3]
    fl, comp = top[top.flag == 1], top[top.flag == 0]
    res = dict(prereg="research/NH_MONEY_PREREG.md related-party addendum (commit d4bc14b)", generated="2026-12-10",
               homes=int(len(d)), homes_reporting_related_party_cost=int((d.rp_booked > 0).sum()),
               flagged=int(len(fl)), comparison=int(len(comp)), tests={})
    for k, col in [("a_related_party_share_of_operating_expense", "rp_share_opex"),
                   ("b_related_party_markup_per_resident_day_usd", "rp_markup_per_day"),
                   ("c_any_related_party_cost", "rp_any")]:
        diff, ci = boot_diff(fl[col], comp[col])
        m = smf.ols(f"{col} ~ flag + medicare_share + C(state)", data=top.dropna(subset=[col, "medicare_share"])).fit(cov_type="HC1")
        res["tests"][k] = dict(flagged_mean=round(float(fl[col].mean()), 5), comparison_mean=round(float(comp[col].mean()), 5),
                               flagged_median=round(float(fl[col].median()), 5), comparison_median=round(float(comp[col].median()), 5),
                               difference=diff, ci95=ci, regression_flag_coef=round(float(m.params["flag"]), 5),
                               regression_p=float(m.pvalues["flag"]))
    diff, ci = boot_diff(fl.rp_markup_cons_per_day, comp.rp_markup_cons_per_day)
    res["sensitivity_markup_excluding_blank_related_cost_lines"] = dict(
        flagged_mean=round(float(fl.rp_markup_cons_per_day.mean()), 5), comparison_mean=round(float(comp.rp_markup_cons_per_day.mean()), 5),
        flagged_median=round(float(fl.rp_markup_cons_per_day.median()), 5), comparison_median=round(float(comp.rp_markup_cons_per_day.median()), 5),
        difference=diff, ci95=ci, flagged_total_usd=round(float(fl.rp_markup_cons.sum())))
    res["totals_usd"] = dict(flagged_booked=round(float(fl.rp_booked.sum())), flagged_markup=round(float(fl.rp_markup.sum())),
                             comparison_booked=round(float(comp.rp_booked.sum())), comparison_markup=round(float(comp.rp_markup.sum())))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
