"""
nursing_home_audit.py -- runs the rule in research/NURSING_HOME_AUDIT_PREREG.md
(committed 2026-12-10 19:01 PT, before this script looked at outcomes or ownership).

Usage: python -I nursing_home_audit.py <dir with 4pq5-n9py.csv, g6vv-u9sr.csv> <out.json>
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/data/", 1)[0] + "/tools/additive_audit")
from additive_audit import audit  # noqa: E402


def main(d, out):
    p = pd.read_csv(f"{d}/4pq5-n9py.csv", dtype={"CMS Certification Number (CCN)": str}, low_memory=False)
    p = p.rename(columns={"CMS Certification Number (CCN)": "ccn", "Overall Rating": "overall",
                          "Health Inspection Rating": "inspection", "Staffing Rating": "staffing", "QM Rating": "qm"})
    for c in ["overall", "inspection", "staffing", "qm", "Number of Facilities in Chain"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    r = p.dropna(subset=["overall", "inspection", "staffing", "qm"]).copy()
    res = dict(source="CMS Nursing Homes Provider Information, release 2026-11-01 (4pq5-n9py)",
               prereg="research/NURSING_HOME_AUDIT_PREREG.md (commit e8ed4d6)", generated="2026-12-10",
               homes_rated_all_four=int(len(r)), homes_total=int(len(p)))

    # tool question 1-3 on the three parts (1 star = zero threshold)
    rep, _ = audit(r, ["inspection", "staffing", "qm"], id_col="Provider Name", zero=1, top=0.5)
    res["tool"] = {k: rep[k] for k in ["can_hide_zeros", "movers"]}
    res["tool"]["hidden_zeros_top_half_by_average"] = {k: rep["hidden_zeros"][k] for k in ["rule", "rows_in_top", "with_hidden_zero", "share", "by_part"]}

    # pre-registered rule
    r["hz4"] = (r.overall >= 4) & (r.inspection == 1)
    r["hz3"] = (r.overall >= 3) & (r.inspection == 1)
    res["prereg_primary"] = dict(rule="overall >= 4 and inspection = 1",
                                 homes=int(r.hz4.sum()), share_of_4_5_star_homes=round(float(r.hz4.sum() / (r.overall >= 4).sum()), 4),
                                 homes_with_4_5_stars=int((r.overall >= 4).sum()))
    res["prereg_secondary"] = dict(rule="overall >= 3 and inspection = 1",
                                   homes=int(r.hz3.sum()), share_of_3_5_star_homes=round(float(r.hz3.sum() / (r.overall >= 3).sum()), 4))
    res["inspection_1_star_homes"] = int((r.inspection == 1).sum())
    res["inspection_1_star_shown_as_3plus_overall_share"] = round(float(r.hz3.sum() / (r.inspection == 1).sum()), 4)
    res["what_lifted_them"] = dict(
        primary_mean_staffing=round(float(r.loc[r.hz4, "staffing"].mean()), 2),
        primary_mean_qm=round(float(r.loc[r.hz4, "qm"].mean()), 2),
        primary_qm_5_star_share=round(float((r.loc[r.hz4, "qm"] == 5).mean()), 4),
        primary_staffing_4_5_share=round(float((r.loc[r.hz4, "staffing"] >= 4).mean()), 4))

    # exposure check at the same overall star
    pen = pd.read_csv(f"{d}/g6vv-u9sr.csv", dtype={"CMS Certification Number (CCN)": str}, low_memory=False)
    pen = pen.rename(columns={"CMS Certification Number (CCN)": "ccn"})
    pen["fine"] = pd.to_numeric(pen["Fine Amount"].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")
    agg = pen.groupby("ccn").agg(fines_n=("fine", lambda s: int(s.notna().sum())), fines_usd=("fine", "sum")).reset_index()
    r = r.merge(agg, on="ccn", how="left").fillna({"fines_n": 0, "fines_usd": 0})
    r["abuse"] = r["Abuse Icon"].astype(str).str.upper().str.startswith("Y")
    r["sff"] = r["Special Focus Status"].notna() & (r["Special Focus Status"].astype(str).str.strip() != "")
    exp = []
    for star in [3, 4, 5]:
        g = r[r.overall == star]
        a, b = g[g.inspection == 1], g[g.inspection >= 3]
        if len(a) >= 5:
            exp.append(dict(overall_star=star, inspection_1=dict(n=int(len(a)), mean_fines_usd=round(float(a.fines_usd.mean())),
                                                                   any_fine=round(float((a.fines_n > 0).mean()), 3),
                                                                   abuse_icon=round(float(a.abuse.mean()), 3)),
                            inspection_3plus=dict(n=int(len(b)), mean_fines_usd=round(float(b.fines_usd.mean())),
                                                  any_fine=round(float((b.fines_n > 0).mean()), 3),
                                                  abuse_icon=round(float(b.abuse.mean()), 3))))
    res["exposure_same_overall_star"] = exp
    res["exposure_note"] = ("Descriptive only: inspections feed both the inspection rating and fines/abuse citations, so this "
                            "shows what the overall star hides from a family, not an independent validation.")

    # ownership pattern (describes where, not why)
    res["by_ownership_type"] = (r.groupby("Ownership Type").agg(homes_4_5_star=("overall", lambda s: int((s >= 4).sum())),
                                                                 hidden_zero=("hz4", "sum"))
                                .assign(share=lambda x: (x.hidden_zero / x.homes_4_5_star).round(4))
                                .sort_values("share", ascending=False).reset_index().to_dict("records"))
    ch = r[r["Chain Name"].notna()]
    big = ch.groupby("Chain Name").filter(lambda g: len(g) >= 20)
    cs = (big.groupby("Chain Name").agg(rated=("overall", "size"), homes_4_5_star=("overall", lambda s: int((s >= 4).sum())),
                                        hidden_zero=("hz4", "sum"))
          .query("homes_4_5_star >= 10")
          .assign(share=lambda x: (x.hidden_zero / x.homes_4_5_star).round(4)))
    res["chains_ge_20_rated_with_ge_10_four_five_star"] = int(len(cs))
    res["overall_rate_among_these_chains"] = round(float(cs.hidden_zero.sum() / cs.homes_4_5_star.sum()), 4)
    res["chains_top_shares"] = cs.sort_values(["share", "homes_4_5_star"], ascending=False).head(15).reset_index().to_dict("records")
    res["independent_vs_chain"] = dict(
        chain=round(float(r.loc[r["Chain Name"].notna() & (r.overall >= 4), "hz4"].mean()), 4),
        independent=round(float(r.loc[r["Chain Name"].isna() & (r.overall >= 4), "hz4"].mean()), 4))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=lambda o: int(o) if isinstance(o, (np.integer, np.bool_)) else str(o))
    print(json.dumps(res, indent=1, default=lambda o: int(o) if isinstance(o, (np.integer, np.bool_)) else str(o)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
