"""
nh_money_audit.py -- runs research/NH_MONEY_PREREG.md (commit 55cf488, 2026-12-10 19:51 PT).

Usage: python -I nh_money_audit.py <snf dir> <cms dir> <out.json> [frame.csv]
  Other years: set NH_COST_REPORT, NH_STAFF_ZIP, NH_STAFF_FILE (and NH_OWNERS, NH_ENROLL for files elsewhere).
  snf dir: cr23.csv (SNF cost report FY2023), nh_2024-07-31.zip, owners.csv, enroll.csv
  cms dir: 4pq5-n9py.csv (Provider Information 2026-11), g6vv-u9sr.csv (Penalties 2026-11)
"""
import io
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

RNG = np.random.default_rng(20261210)


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")


def boot_diff(a, b, n=2000):
    a, b = np.asarray(a.dropna()), np.asarray(b.dropna())
    d = [RNG.choice(a, len(a)).mean() - RNG.choice(b, len(b)).mean() for _ in range(n)]
    return round(float(a.mean() - b.mean()), 4), [round(float(x), 4) for x in np.percentile(d, [2.5, 97.5])]


def main(snf, cms, out):
    cr = pd.read_csv(f"{snf}/" + os.environ.get("NH_COST_REPORT", "cr23.csv"), dtype={"Provider CCN": str}, low_memory=False)
    cr["ccn"] = cr["Provider CCN"].str.zfill(6)
    for c in ["Net Patient Revenue", "Total Days Total", "Total Days Title XVIII", "Net Income from service to patients",
              "Total Costs", "Less Total Operating Expense", "Total Salaries (adjusted)", "Contract Labor",
              "Total Salaries From Worksheet A"]:
        cr[c] = num(cr[c])
    cr = cr.sort_values("Total Days Total", ascending=False).drop_duplicates("ccn")   # one report per home
    cr = cr[(cr["Total Days Total"] > 1000) & (cr["Net Patient Revenue"] > 0) & (cr["Less Total Operating Expense"] > 0)].copy()
    cr["revenue_per_day"] = cr["Net Patient Revenue"] / cr["Total Days Total"]
    cr["margin"] = cr["Net Income from service to patients"] / cr["Net Patient Revenue"]
    sal = cr["Total Salaries (adjusted)"].fillna(cr["Total Salaries From Worksheet A"])
    # DEVIATION FROM PRE-REGISTRATION (field mapping, recorded in research/NH_MONEY_AUDIT.md): the column named
    # "Total Costs" in this public file is about 10% of operating expense, so it is not total costs. Total spending
    # is "Less Total Operating Expense" (verified: Net Patient Revenue - it = Net Income from service to patients).
    cr["labor_share"] = (sal.fillna(0) + cr["Contract Labor"].fillna(0)) / cr["Less Total Operating Expense"]
    cr["medicare_share"] = cr["Total Days Title XVIII"] / cr["Total Days Total"]

    z = zipfile.ZipFile(f"{snf}/" + os.environ.get("NH_STAFF_ZIP", "nh_2024-07-31.zip"))
    pi = pd.read_csv(io.TextIOWrapper(z.open(os.environ.get("NH_STAFF_FILE", "NH_ProviderInfo_Jul2024.csv")), encoding="latin-1"),
                     dtype={"CMS Certification Number (CCN)": str}, low_memory=False)
    pi = pi.rename(columns={"CMS Certification Number (CCN)": "ccn"})
    pi["staff_adj"] = num(pi["Adjusted Total Nurse Staffing Hours per Resident per Day"])
    pi["staff_rep"] = num(pi["Reported Total Nurse Staffing Hours per Resident per Day"])
    pi["state"] = pi["State"]
    d = cr.merge(pi[["ccn", "state", "staff_adj", "staff_rep", "Ownership Type", "Provider Name"]], on="ccn")
    d = d.dropna(subset=["revenue_per_day", "staff_adj", "margin", "labor_share"])
    d = d[d.groupby("state")["ccn"].transform("size") >= 20]          # quartiles need enough homes per state
    d["rev_q"] = d.groupby("state")["revenue_per_day"].transform(lambda s: pd.qcut(s.rank(method="first"), 4, labels=False))
    d["stf_q"] = d.groupby("state")["staff_adj"].transform(lambda s: pd.qcut(s.rank(method="first"), 4, labels=False))
    d["stf_q_rep"] = d.groupby("state")["staff_rep"].transform(lambda s: pd.qcut(s.rank(method="first"), 4, labels=False))
    d["flag"] = ((d.rev_q == 3) & (d.stf_q == 0)).astype(int)
    comp = d[(d.rev_q == 3) & (d.stf_q > 0)]
    fl = d[d.flag == 1]

    # later outcomes
    p26 = pd.read_csv(f"{cms}/4pq5-n9py.csv", dtype={"CMS Certification Number (CCN)": str}, low_memory=False) \
        .rename(columns={"CMS Certification Number (CCN)": "ccn"})
    p26["insp26"] = num(p26["Health Inspection Rating"])
    pen = pd.read_csv(f"{cms}/g6vv-u9sr.csv", dtype={"CMS Certification Number (CCN)": str}, low_memory=False) \
        .rename(columns={"CMS Certification Number (CCN)": "ccn"})
    pen["fine"] = num(pen["Fine Amount"])
    fines = pen.groupby("ccn")["fine"].sum().rename("fines26").reset_index()
    d = d.merge(p26[["ccn", "insp26"]], on="ccn", how="left").merge(fines, on="ccn", how="left")
    d["fines26"] = d["fines26"].fillna(0)
    d["log_fines26"] = np.log1p(d["fines26"])
    comp = d[(d.rev_q == 3) & (d.stf_q > 0)]
    fl = d[d.flag == 1]

    # owners
    en = pd.read_csv(os.environ.get("NH_ENROLL", f"{snf}/enroll.csv"), dtype=str, encoding="latin-1", low_memory=False)
    en["ccn"] = en["CCN"].str.zfill(6)
    ow = pd.read_csv(os.environ.get("NH_OWNERS", f"{snf}/owners.csv"), dtype=str, encoding="latin-1", low_memory=False)
    flags = ["PRIVATE EQUITY COMPANY - OWNER", "REIT - OWNER", "HOLDING COMPANY - OWNER",
             "MANAGEMENT SERVICES COMPANY - OWNER", "CREATED FOR ACQUISITION - OWNER"]
    for f in flags:
        ow[f] = ow[f].astype(str).str.upper().eq("Y")
    oc = ow.merge(en[["ENROLLMENT ID", "ccn"]].drop_duplicates(), on="ENROLLMENT ID").groupby("ccn")[flags].any().reset_index()
    d = d.merge(oc, on="ccn", how="left")
    for f in flags:
        d[f] = d[f].fillna(False).astype(bool)
    comp = d[(d.rev_q == 3) & (d.stf_q > 0)]
    fl = d[d.flag == 1]
    if len(sys.argv) > 4:   # optional: save the analysis frame (used by nh_related_party.py)
        d[["ccn", "rpt_rec_num", "state", "flag", "rev_q", "stf_q", "medicare_share", "Total Days Total",
           "Less Total Operating Expense"]].to_csv(sys.argv[4], index=False)

    res = dict(prereg="research/NH_MONEY_PREREG.md (commit 55cf488)", generated="2026-12-10",
               homes_analysed=int(len(d)), states=int(d.state.nunique()),
               flagged_money_without_care=int(len(fl)), comparison_top_revenue_not_bottom_staffing=int(len(comp)),
               flagged_with_reported_staffing_rule=int(((d.rev_q == 3) & (d.stf_q_rep == 0)).sum()),
               flagged_profile=dict(revenue_per_day=round(float(fl.revenue_per_day.median()), 1),
                                    staffing_hours=round(float(fl.staff_adj.median()), 2)),
               comparison_profile=dict(revenue_per_day=round(float(comp.revenue_per_day.median()), 1),
                                       staffing_hours=round(float(comp.staff_adj.median()), 2)))
    tests = {}
    for k, col in [("1_operating_margin", "margin"), ("2_labor_share_of_costs", "labor_share"),
                   ("3a_inspection_rating_2026", "insp26"), ("3b_log_fines_2026", "log_fines26")]:
        diff, ci = boot_diff(fl[col], comp[col])
        sub = d[d.rev_q == 3].dropna(subset=[col, "medicare_share"])
        m = smf.ols(f"{col} ~ flag + medicare_share + C(state)", data=sub).fit(cov_type="HC1")
        tests[k] = dict(flagged_mean=round(float(fl[col].mean()), 4), comparison_mean=round(float(comp[col].mean()), 4),
                        flagged_median=round(float(fl[col].median()), 4), comparison_median=round(float(comp[col].median()), 4),
                        difference=diff, ci95=ci,
                        regression_flag_coef=round(float(m.params["flag"]), 4), regression_p=float(m.pvalues["flag"]))
    tests["3b_fines_dollars_mean"] = dict(flagged=round(float(fl.fines26.mean())), comparison=round(float(comp.fines26.mean())))
    res["tests"] = tests
    res["owners_descriptive"] = {f.replace(" - OWNER", "").lower(): dict(flagged=round(float(fl[f].mean()), 4),
                                                                        comparison=round(float(comp[f].mean()), 4))
                                 for f in flags}
    res["ownership_type_flagged"] = fl["Ownership Type"].value_counts(normalize=True).round(3).head(6).to_dict()
    res["ownership_type_comparison"] = comp["Ownership Type"].value_counts(normalize=True).round(3).head(6).to_dict()
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main(*sys.argv[1:4])   # optional 4th argument: path to save the analysis frame
