"""
hvbp_forward.py -- runs research/HVBP_FORWARD_PREREG.md (commit 477a54b, 2026-12-10 19:44 PT).

Usage: python -I hvbp_forward.py <hospitals_2024-01-31.zip> <current ynj2-r877.csv> <out.json>
"""
import io
import json
import sys
import zipfile

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

MORT = ["MORT_30_AMI", "MORT_30_CABG", "MORT_30_COPD", "MORT_30_HF", "MORT_30_PN", "MORT_30_STK"]


def mortality_z(df):
    d = df[df["Measure ID"].isin(MORT)].copy()
    d["rate"] = pd.to_numeric(d["Score"], errors="coerce")
    d = d.dropna(subset=["rate"])
    d["z"] = d.groupby("Measure ID")["rate"].transform(lambda s: (s - s.mean()) / s.std())
    out = d.groupby("Facility ID").agg(mort_z=("z", "mean"), mort_n=("z", "size")).reset_index()
    windows = sorted({(m, s, e) for m, s, e in zip(d["Measure ID"], d["Start Date"], d["End Date"])})
    return out, windows


def main(zpath, cur, out):
    z = zipfile.ZipFile(zpath)
    t = pd.read_csv(io.TextIOWrapper(z.open("hvbp_tps.csv"), encoding="latin-1"), dtype={"Facility ID": str})
    ren = {"Unweighted Normalized Clinical Outcomes Domain Score": "clin",
           "Unweighted Person And Community Engagement Domain Score": "pce",
           "Unweighted Normalized Safety Domain Score": "safety",
           "Unweighted Normalized Efficiency And Cost Reduction Domain Score": "eff",
           "Total Performance Score": "TPS"}
    low = {k.lower(): v for k, v in ren.items()}       # CMS changed capitalisation between years
    t = t.rename(columns={c: low[c.lower()] for c in t.columns if c.lower() in low})
    for c in ren.values():
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t = t.dropna(subset=list(ren.values())).copy()
    med = t.TPS.median()
    t["flag"] = ((t.TPS >= med) & (t.clin == 0)).astype(int)
    t["flag_eff"] = ((t.TPS >= med) & (t.eff == 0)).astype(int)
    t["TPS_z"] = (t.TPS - t.TPS.mean()) / t.TPS.std()

    base, base_w = mortality_z(pd.read_csv(io.TextIOWrapper(z.open("Complications_and_Deaths-Hospital.csv"), encoding="latin-1"),
                                           dtype={"Facility ID": str}))
    later, later_w = mortality_z(pd.read_csv(cur, dtype={"Facility ID": str}, encoding="latin-1", low_memory=False))
    m = t.merge(later.rename(columns={"mort_z": "y", "mort_n": "y_n"}), on="Facility ID") \
         .merge(base.rename(columns={"mort_z": "base_mort_z", "mort_n": "base_n"}), on="Facility ID", how="left")
    fy = int(pd.to_numeric(t["Fiscal Year"], errors="coerce").dropna().iloc[0])
    res = dict(prereg="research/HVBP_FORWARD_PREREG.md (commit 477a54b; replication addendum 103a431)", generated="2026-12-10",
               rule_year=f"FY{fy} HVBP ({zpath.rsplit('/', 1)[-1]})", tps_median=round(float(med), 3),
               hospitals_rule_year=int(len(t)), flagged_rule_year=int(t.flag.sum()),
               flagged_share_of_top_half=round(float(t.flag.sum() / (t.TPS >= med).sum()), 4),
               outcome_windows=[list(w) for w in later_w], baseline_windows=[list(w) for w in base_w],
               matched_hospitals=int(len(m)), matched_flagged=int(m.flag.sum()))
    g = pd.factorize(m.State)[0]
    p = smf.ols("y ~ flag + TPS_z + C(State)", data=m).fit(cov_type="cluster", cov_kwds={"groups": g})
    res["primary"] = dict(n=int(p.nobs), coef_sd=round(float(p.params["flag"]), 4), se=round(float(p.bse["flag"]), 4),
                          p=float(p.pvalues["flag"]),
                          ci95=[round(float(x), 4) for x in p.conf_int().loc["flag"]],
                          reading="positive = flagged hospitals had higher later death rates than same-TPS peers (in SD units)")
    mb = m.dropna(subset=["base_mort_z"])
    gb = pd.factorize(mb.State)[0]
    a = smf.ols("y ~ flag + TPS_z + base_mort_z + C(State)", data=mb).fit(cov_type="cluster", cov_kwds={"groups": gb})
    res["secondary_a_with_own_earlier_mortality"] = dict(n=int(a.nobs), coef_sd=round(float(a.params["flag"]), 4),
                                                        se=round(float(a.bse["flag"]), 4), p=float(a.pvalues["flag"]),
                                                        base_mort_coef=round(float(a.params["base_mort_z"]), 4))
    b = smf.ols("y ~ flag_eff + TPS_z + C(State)", data=m).fit(cov_type="cluster", cov_kwds={"groups": g})
    res["secondary_b_efficiency_zero"] = dict(n=int(b.nobs), flagged=int(m.flag_eff.sum()),
                                             coef_sd=round(float(b.params["flag_eff"]), 4), se=round(float(b.bse["flag_eff"]), 4),
                                             p=float(b.pvalues["flag_eff"]))
    # plain numbers: average excess deaths in SD units and the raw rate for heart failure as an example
    top = m[m.TPS >= med]
    res["plain"] = dict(top_half_flagged_mean_z=round(float(top[top.flag == 1].y.mean()), 3),
                        top_half_unflagged_mean_z=round(float(top[top.flag == 0].y.mean()), 3),
                        flagged_mean_tps=round(float(top[top.flag == 1].TPS.mean()), 2),
                        unflagged_mean_tps=round(float(top[top.flag == 0].TPS.mean()), 2))
    cur_df = pd.read_csv(cur, dtype={"Facility ID": str}, encoding="latin-1", low_memory=False)
    hf = cur_df[cur_df["Measure ID"] == "MORT_30_HF"].copy()
    hf["rate"] = pd.to_numeric(hf["Score"], errors="coerce")
    hf = hf.dropna(subset=["rate"]).merge(t[["Facility ID", "flag", "TPS"]], on="Facility ID")
    ht = hf[hf.TPS >= med]
    res["example_heart_failure_30day_death_rate_pct"] = dict(
        top_half_flagged=round(float(ht[ht.flag == 1].rate.mean()), 2), n_flagged=int((ht.flag == 1).sum()),
        top_half_unflagged=round(float(ht[ht.flag == 0].rate.mean()), 2), n_unflagged=int((ht.flag == 0).sum()))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
