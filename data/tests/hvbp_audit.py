"""
hvbp_audit.py -- additive audit of Medicare's Hospital Value-Based Purchasing (HVBP).

Medicare withholds 2% of base operating payments from participating hospitals and pays
it back according to a Total Performance Score (TPS): 25% each of four domain scores,
each 0-100 (Clinical Outcomes, Person and Community Engagement, Safety, Efficiency and
Cost Reduction). The adjustment is a linear function of TPS, so a hospital's money
moves with the AVERAGE of its domains. A hospital can score 0 in a domain and still
earn a high TPS.

Part 1  Hidden zeros: hospitals in the top half of TPS (so on the earning side of the
        program) with a domain score of 0.
Part 2  Rank reversals between the weighted sum (TPS) and the weighted geometric mean.
Part 3  Independent check: Medicare's Hospital Readmissions Reduction Program (HRRP)
        excess readmission ratios (readmissions are not part of any HVBP domain).
        Holding TPS fixed, does the weakest domain predict readmissions?
        Cross-sectional (same release), not a forward test.

Data: CMS Provider Data Catalog, datasets ypbt-wvdk (HVBP TPS, FY2026) and
9n3s-kdb3 (HRRP). Usage: python -I hvbp_audit.py <dir with ypbt-wvdk.csv, 9n3s-kdb3.csv> <out.json>
"""
import json
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

DOM = {"Unweighted Normalized Clinical Outcomes Domain Score": "clinical outcomes",
       "Unweighted Person And Community Engagement Domain Score": "patient experience",
       "Unweighted Normalized Safety Domain Score": "safety",
       "Unweighted Normalized Efficiency And Cost Reduction Domain Score": "efficiency and cost"}


def main(d, out):
    t = pd.read_csv(f"{d}/ypbt-wvdk.csv", dtype={"Facility ID": str})
    t = t.rename(columns=DOM)
    doms = list(DOM.values())
    for c in doms + ["Total Performance Score"]:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t = t.dropna(subset=doms + ["Total Performance Score"]).copy()
    t["TPS"] = t["Total Performance Score"]
    t["mean4"] = t[doms].mean(axis=1)
    floor = 1.0     # one point on a 0-100 scale, so a zero domain stays visible on a log scale
    t["geo4"] = np.exp(np.log(t[doms].clip(lower=floor)).mean(axis=1))
    t["min4"] = t[doms].min(axis=1)
    t["weakest"] = t[doms].idxmin(axis=1)
    med = t["TPS"].median()
    res = dict(source="CMS HVBP Total Performance Score, FY2026 (dataset ypbt-wvdk)", generated="2026-12-10",
               hospitals=int(len(t)), tps_median=round(float(med), 2),
               tps_equals_mean_of_domains_check=round(float((t.TPS - t.mean4).abs().max()), 4))
    top = t[t.TPS >= med]
    hz = top[top.min4 <= 0.0]
    res["top_half_hospitals"] = int(len(top))
    res["top_half_with_a_zero_domain"] = int(len(hz))
    res["top_half_with_a_zero_domain_share"] = round(len(hz) / len(top), 4)
    res["zero_domain_counts_top_half"] = hz.weakest.value_counts().to_dict()
    res["all_hospitals_with_a_zero_domain"] = int((t.min4 <= 0).sum())
    res["top_quartile_with_a_zero_domain"] = int(((t.TPS >= t.TPS.quantile(0.75)) & (t.min4 <= 0)).sum())
    res["examples_highest_tps_with_zero_domain"] = hz.sort_values("TPS", ascending=False)[
        ["Facility Name", "State", "TPS"] + doms].head(10).round(1).to_dict("records")

    # rank reversals
    a, g = t.TPS.to_numpy(), t.geo4.to_numpy()
    da, dg = np.sign(a[:, None] - a[None, :]), np.sign(g[:, None] - g[None, :])
    iu = np.triu_indices(len(t), 1)
    res["rank_reversal_share"] = round(float(((da[iu] * dg[iu]) < 0).mean()), 4)
    res["corr_tps_geo"] = round(float(np.corrcoef(a, g)[0, 1]), 4)
    res["top_half_by_tps_not_top_half_by_geo"] = int(((t.TPS >= med) & (t.geo4 < t.geo4.median())).sum())

    # independent check: readmissions
    h = pd.read_csv(f"{d}/9n3s-kdb3.csv", dtype={"Facility ID": str})
    h["err"] = pd.to_numeric(h["Excess Readmission Ratio"], errors="coerce")
    hr = h.dropna(subset=["err"]).groupby("Facility ID").agg(err=("err", "mean"), n_measures=("err", "size")).reset_index()
    m = t.merge(hr, on="Facility ID")
    for c in ["TPS", "geo4", "min4"]:
        m[c + "_z"] = (m[c] - m[c].mean()) / m[c].std()
    m["log_err"] = np.log(m.err)
    tests = []
    for extra in ["min4_z", "geo4_z"]:
        f = smf.ols(f"log_err ~ TPS_z + {extra} + C(State)", data=m).fit(
            cov_type="cluster", cov_kwds={"groups": pd.factorize(m.State)[0]})
        f0 = smf.ols("log_err ~ TPS_z + C(State)", data=m).fit()
        tests.append(dict(added=extra, n=int(f.nobs),
                          TPS=dict(coef=round(float(f.params["TPS_z"]), 4), p=float(f.pvalues["TPS_z"])),
                          added_term=dict(coef=round(float(f.params[extra]), 4), se=round(float(f.bse[extra]), 4),
                                          p=float(f.pvalues[extra])),
                          r2_tps_only=round(float(f0.rsquared), 4), r2_with_added=round(float(f.rsquared), 4)))
    res["readmission_check"] = tests
    res["readmission_note"] = ("Outcome: log of mean excess readmission ratio across HRRP conditions (lower is better). "
                               "Per-SD coefficients; state fixed effects; clustered by state. MC predicts that, at the "
                               "same TPS, a higher weakest domain means fewer excess readmissions (negative coefficient).")
    mt = m[m.TPS >= med]
    res["readmission_plain"] = dict(
        top_half_zero_domain=dict(n=int((mt.min4 <= 0).sum()), mean_err=round(float(mt[mt.min4 <= 0].err.mean()), 4),
                                  mean_tps=round(float(mt[mt.min4 <= 0].TPS.mean()), 2)),
        top_half_no_domain_below_10=dict(n=int((mt.min4 >= 10).sum()), mean_err=round(float(mt[mt.min4 >= 10].err.mean()), 4),
                                         mean_tps=round(float(mt[mt.min4 >= 10].TPS.mean()), 2)))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
