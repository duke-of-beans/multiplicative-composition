"""
hvbp_forward_pooled.py -- pooled estimate pre-registered in research/HVBP_FORWARD_PREREG.md addendum 2 (f138d4b):
stack FY2019, FY2020, FY2021 (outcome 2019-22 mortality) and FY2024 (outcome 2022-25), same model with
program-year-by-state fixed effects, standard errors clustered by hospital.
Usage: python -I hvbp_forward_pooled.py <frame csv> ... <out.json>
"""
import json
import sys

import pandas as pd
import statsmodels.formula.api as smf


def main(frames, out):
    d = pd.concat([pd.read_csv(f, dtype={"Facility ID": str}) for f in frames], ignore_index=True)
    d["yr_state"] = d.program_year.astype(str) + "_" + d.State
    g = pd.factorize(d["Facility ID"])[0]
    p = smf.ols("y ~ flag + TPS_z + C(yr_state)", data=d).fit(cov_type="cluster", cov_kwds={"groups": g})
    b = d.dropna(subset=["base_mort_z"])
    gb = pd.factorize(b["Facility ID"])[0]
    a = smf.ols("y ~ flag + TPS_z + base_mort_z + C(yr_state)", data=b).fit(cov_type="cluster", cov_kwds={"groups": gb})
    res = dict(prereg="research/HVBP_FORWARD_PREREG.md addendum 2 (f138d4b)", generated="2026-12-10",
               rows=int(len(d)), hospitals=int(d["Facility ID"].nunique()),
               flagged_rows=int(d.flag.sum()), flagged_hospitals=int(d.loc[d.flag == 1, "Facility ID"].nunique()),
               flagged_by_year=d.groupby("program_year").flag.sum().astype(int).to_dict(),
               primary=dict(coef_sd=round(float(p.params["flag"]), 4), se=round(float(p.bse["flag"]), 4),
                            p=float(p.pvalues["flag"]), ci95=[round(float(x), 4) for x in p.conf_int().loc["flag"]]),
               with_own_earlier_mortality=dict(coef_sd=round(float(a.params["flag"]), 4), se=round(float(a.bse["flag"]), 4),
                                               p=float(a.pvalues["flag"])))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=int)
    print(json.dumps(res, indent=1, default=int))


if __name__ == "__main__":
    main(sys.argv[1:-1], sys.argv[-1])
