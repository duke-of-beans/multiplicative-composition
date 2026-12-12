"""Hospital money-in / care-out audit (rule: research/HOSPITAL_MONEY_PREREG.md).

Usage: python hospital_money_audit.py COST_REPORT.csv HOSPITAL_GENERAL_INFO.csv
                                      COMPLICATIONS_AND_DEATHS.csv OUT.json
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf

MORT = ["MORT_30_AMI", "MORT_30_HF", "MORT_30_PN", "MORT_30_COPD",
        "MORT_30_CABG", "MORT_30_STK"]
NONPROFIT = {1, 2}
PROPRIETARY = {3, 4, 5, 6}


def ccn(s):
    return s.astype(str).str.strip().str.zfill(6)


def load_cost(path):
    d = pd.read_csv(path, low_memory=False)
    d = d[d["CCN Facility Type"] == "STH"].copy()
    d["ccn"] = ccn(d["Provider CCN"])
    b = pd.to_datetime(d["Fiscal Year Begin Date"], errors="coerce")
    e = pd.to_datetime(d["Fiscal Year End Date"], errors="coerce")
    d["period_days"] = (e - b).dt.days + 1
    d = d[d["period_days"].between(300, 400)]
    d = d.sort_values("period_days").drop_duplicates("ccn", keep="last")
    num = ["Net Patient Revenue", "Total Days (V + XVIII + XIX + Unknown)",
           "Inpatient Total Charges", "Combined Outpatient + Inpatient Total Charges",
           "FTE - Employees on Payroll", "Net Income from Service to Patients",
           "Cost of Charity Care", "Total Costs", "Contract Labor: Direct Patient Care",
           "Total Salaries From Worksheet A", "Number of Beds", "Type of Control"]
    for c in num:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[(d["Net Patient Revenue"] > 0)
          & (d["Total Days (V + XVIII + XIX + Unknown)"] > 0)
          & (d["Inpatient Total Charges"] > 0)
          & (d["FTE - Employees on Payroll"] > 0)]
    adj_days = d["Total Days (V + XVIII + XIX + Unknown)"] * (
        d["Combined Outpatient + Inpatient Total Charges"] / d["Inpatient Total Charges"])
    d["money_in"] = d["Net Patient Revenue"] / adj_days
    d["care_out"] = d["FTE - Employees on Payroll"] / (adj_days / 365.0)
    d["margin"] = d["Net Income from Service to Patients"] / d["Net Patient Revenue"]
    d["charity_share"] = d["Cost of Charity Care"].fillna(0) / d["Total Costs"]
    d["contract_share"] = (d["Contract Labor: Direct Patient Care"].fillna(0)
                           / d["Total Salaries From Worksheet A"])
    d["state"] = d["State Code"].astype(str)
    d["log_beds"] = np.log(d["Number of Beds"].clip(lower=1))
    d["control"] = d["Type of Control"]
    return d.replace([np.inf, -np.inf], np.nan).dropna(subset=["money_in", "care_out"])


def quartile_flags(d):
    counts = d["state"].value_counts()
    small = counts[counts < 8].index
    grp = d["state"].where(~d["state"].isin(small), "POOLED")
    d = d.assign(qgroup=grp)
    d["top_money"] = d.groupby("qgroup")["money_in"].transform(lambda s: s >= s.quantile(0.75))
    d["low_care"] = d.groupby("qgroup")["care_out"].transform(lambda s: s <= s.quantile(0.25))
    d["flag"] = d["top_money"] & d["low_care"]
    return d


def outcomes(hgi_path, cd_path):
    h = pd.read_csv(hgi_path, dtype=str)
    h["ccn"] = ccn(h["Facility ID"])
    h["stars"] = pd.to_numeric(h["Hospital overall rating"], errors="coerce")
    c = pd.read_csv(cd_path, dtype=str)
    c = c[c["Measure ID"].isin(MORT)].copy()
    c["ccn"] = ccn(c["Facility ID"])
    c["score"] = pd.to_numeric(c["Score"], errors="coerce")
    c = c.dropna(subset=["score"])
    c["z"] = c.groupby("Measure ID")["score"].transform(lambda s: (s - s.mean()) / s.std())
    m = c.groupby("ccn")["z"].mean().rename("mort_z")
    return h[["ccn", "stars"]].merge(m, on="ccn", how="outer")


def compare(df, col):
    a = df.loc[df["flag"], col].dropna()
    b = df.loc[~df["flag"], col].dropna()
    if len(a) < 3 or len(b) < 3:
        return {"n_flag": int(len(a)), "n_comp": int(len(b))}
    t, p = stats.ttest_ind(a, b, equal_var=False)
    out = {"n_flag": int(len(a)), "n_comp": int(len(b)),
           "mean_flag": float(a.mean()), "mean_comp": float(b.mean()),
           "diff": float(a.mean() - b.mean()), "welch_p": float(p)}
    sub = df[[col, "flag", "state", "log_beds"]].dropna()
    try:
        r = smf.ols(f"{col} ~ flag + C(state) + log_beds", data=sub.assign(flag=sub["flag"].astype(int))).fit()
        out["fe_coef"] = float(r.params["flag"])
        out["fe_p"] = float(r.pvalues["flag"])
    except Exception as exc:  # noqa: BLE001 - report, do not hide
        out["fe_error"] = str(exc)
    return out


def main(cost, hgi, cd, out_path):
    d = quartile_flags(load_cost(cost))
    d = d.merge(outcomes(hgi, cd), on="ccn", how="left")
    top = d[d["top_money"]].copy()
    res = {
        "rule": "research/HOSPITAL_MONEY_PREREG.md",
        "cost_report": cost,
        "n_hospitals": int(len(d)),
        "n_top_money": int(len(top)),
        "n_flag": int(d["flag"].sum()),
        "care_out_median": {"flag": float(top.loc[top.flag, "care_out"].median()),
                            "comp": float(top.loc[~top.flag, "care_out"].median())},
        "money_in_median": {"flag": float(top.loc[top.flag, "money_in"].median()),
                            "comp": float(top.loc[~top.flag, "money_in"].median())},
        "primary": {k: compare(top, k) for k in ["stars", "mort_z", "margin"]},
        "secondary": {
            "charity_share_nonprofit": compare(top[top["control"].isin(NONPROFIT)], "charity_share"),
            "contract_share": compare(top, "contract_share"),
            "ownership": {
                g: {"nonprofit": float(x["control"].isin(NONPROFIT).mean()),
                    "proprietary": float(x["control"].isin(PROPRIETARY).mean()),
                    "government": float((x["control"] >= 7).mean())}
                for g, x in [("flag", top[top.flag]), ("comp", top[~top.flag])]},
        },
    }
    with open(out_path, "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:5])
