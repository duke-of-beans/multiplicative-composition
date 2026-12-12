"""
ma_stars_audit.py -- runs the rule in research/MA_STARS_AUDIT_PREREG.md
(committed 2026-12-10 19:07 PT, commit 7ffd691, before any values were examined).

Measures are matched by NAME across years, because CMS renumbers measure codes
between star years (C25 in 2025 may carry another number in 2024 or 2027).

Usage: python -I ma_stars_audit.py <dir containing the unzipped star-year folders> <out.json>
"""
import csv
import glob
import json
import re
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

sys.path.insert(0, __file__.rsplit("/data/", 1)[0] + "/tools/additive_audit")
from additive_audit import audit  # noqa: E402

PROTECT = ["Complaints about the Health Plan", "Plan Makes Timely Decisions about Appeals", "Reviewing Appeals Decisions"]
LEAVE = "Members Choosing to Leave the Plan"


def find(root, year, kind):
    hits = [f for f in glob.glob(f"{root}/**/*{year}*{kind}*.csv", recursive=True)]
    if not hits:
        raise FileNotFoundError(f"{year} {kind}")
    return hits[0]


def read_measure_table(path):
    rows = list(csv.reader(open(path, encoding="latin-1")))
    names = rows[2]
    out = {}
    for r in rows[4:]:
        if not r or not r[0].strip():
            continue
        cid = r[0].strip()
        out[cid] = {}
        for j, nm in enumerate(names):
            if j < 5 or not nm or j >= len(r):
                continue
            m = re.match(r"\s*([CD])\d+:\s*(.*)$", nm)
            if not m:
                continue
            key = m.group(1) + ":" + re.sub(r"\s+", " ", m.group(2)).strip()
            out[cid][key] = r[j].strip()
    return out


def read_summary(path, year):
    rows = list(csv.reader(open(path, encoding="latin-1")))
    hdr = [h.strip() for h in rows[1]]
    ic, io, ip, it = hdr.index("Contract Number"), hdr.index(f"{year} Overall"), hdr.index("Parent Organization"), hdr.index("Organization Type")
    rec = []
    for r in rows[2:]:
        if len(r) > io and r[ic].strip():
            try:
                ov = float(r[io].strip())
            except ValueError:
                ov = np.nan
            rec.append(dict(cid=r[ic].strip(), overall=ov, parent=r[ip].strip(), org_type=r[it].strip()))
    return pd.DataFrame(rec)


def num(v):
    try:
        return float(str(v).replace("%", "").strip())
    except ValueError:
        return np.nan


def main(root, out):
    years = [2024, 2025, 2026, 2027]
    summ, stars, data = {}, {}, {}
    for y in years:
        summ[y] = read_summary(find(root, y, "Summary Rating"), y)
        stars[y] = read_measure_table(find(root, y, "Measure Stars"))
        data[y] = read_measure_table(find(root, y, "Measure Data"))
    res = dict(prereg="research/MA_STARS_AUDIT_PREREG.md (commit 7ffd691)", generated="2026-12-10", years={})
    pooled = []
    for y in [2024, 2025]:
        s = summ[y].dropna(subset=["overall"]).copy()
        pk = [f"C:{p}" for p in PROTECT]
        lk = f"C:{LEAVE}"
        for k in pk:
            s[k] = [num(stars[y].get(c, {}).get(k)) for c in s.cid]
        s["protect_min"] = s[pk].min(axis=1)
        s["hz1"] = (s.overall >= 4) & (s.protect_min == 1)
        s["hz2"] = (s.overall >= 4) & (s.protect_min <= 2)
        s["leave_now"] = [num(data[y].get(c, {}).get(lk)) for c in s.cid]
        s["leave_later"] = [num(data[y + 2].get(c, {}).get(lk)) for c in s.cid]
        s2 = summ[y + 2].set_index("cid")["overall"]
        s["overall_later"] = s.cid.map(s2)
        bonus = s[s.overall >= 4]
        yr = dict(contracts_rated=int(len(s)), bonus_contracts_4plus=int(len(bonus)),
                  bonus_with_protection_data=int(bonus.protect_min.notna().sum()),
                  hidden_zero_primary=int(s.hz1.sum()), hidden_zero_secondary=int(s.hz2.sum()),
                  primary_share_of_bonus_with_data=round(float(s.hz1.sum() / max(bonus.protect_min.notna().sum(), 1)), 4),
                  primary_by_measure={p: int(((s.overall >= 4) & (s[f"C:{p}"] == 1)).sum()) for p in PROTECT},
                  primary_parent_orgs=s[s.hz1].parent.value_counts().head(12).to_dict(),
                  examples=s[s.hz1].sort_values("overall", ascending=False)[["cid", "parent", "overall"] + pk].head(10).to_dict("records"))
        # audit tool on all Part C + D measure stars
        allk = sorted({k for c in s.cid for k in stars[y].get(c, {})})
        M = pd.DataFrame([{k: num(stars[y].get(c, {}).get(k)) for k in allk} for c in s.cid])
        M["cid"] = s.cid.values
        keep = [k for k in allk if M[k].notna().mean() >= 0.6]
        Mf = M.dropna(subset=keep)
        rep, _ = audit(Mf, keep, id_col="cid", zero=1, top=0.5)
        yr["tool"] = dict(measures_used=len(keep), contracts=int(len(Mf)), can_hide_zeros=rep["can_hide_zeros"],
                          hidden_zeros=dict((k, rep["hidden_zeros"][k]) for k in ["rows_in_top", "with_hidden_zero", "share", "by_part"]),
                          movers=rep["movers"])
        # forward test
        f = s.dropna(subset=["leave_now", "leave_later", "protect_min"]).copy()
        f["hz"] = f.hz1.astype(int)
        m = smf.ols("leave_later ~ hz + overall + leave_now", data=f).fit(cov_type="HC1")
        g = s.dropna(subset=["overall_later", "protect_min"]).copy()
        g["hz"] = g.hz1.astype(int)
        g["d_overall"] = g.overall_later - g.overall
        m2 = smf.ols("d_overall ~ hz + overall", data=g).fit(cov_type="HC1")
        yr["forward"] = dict(
            leave_two_years_later=dict(n=int(m.nobs), hidden_zero_n=int(f.hz.sum()),
                                       coef_pct_points=round(float(m.params["hz"]), 3), se=round(float(m.bse["hz"]), 3),
                                       p=float(m.pvalues["hz"])),
            overall_change_two_years=dict(n=int(m2.nobs), coef_stars=round(float(m2.params["hz"]), 3),
                                          se=round(float(m2.bse["hz"]), 3), p=float(m2.pvalues["hz"])))
        f["hz_s"] = f.hz2.astype(int)
        ms = smf.ols("leave_later ~ hz_s + overall + leave_now", data=f).fit(cov_type="HC1")
        yr["forward_secondary_exploratory"] = dict(
            note="secondary rule (<= 2 stars on a protection measure); exploratory, the pre-registered test is the primary flag",
            n=int(ms.nobs), flagged_n=int(f.hz_s.sum()), coef_pct_points=round(float(ms.params["hz_s"]), 3),
            se=round(float(ms.bse["hz_s"]), 3), p=float(ms.pvalues["hz_s"]))
        yr["forward_validity"] = ("primary test NOT interpretable: only %d flagged contract(s) with outcome data; "
                                  "a coefficient from one or two units is not evidence" % int(f.hz.sum()))
        f["year"] = y
        pooled.append(f[["cid", "year", "hz", "hz_s", "overall", "leave_now", "leave_later"]])
        res["years"][y] = yr
    P = pd.concat(pooled)
    res["pooled_validity"] = "primary pooled test NOT interpretable: %d flagged contract-years" % int(P.hz.sum())
    mp = smf.ols("leave_later ~ hz + overall + leave_now + C(year)", data=P).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(P.cid)[0]})
    res["pooled_forward_leave"] = dict(n=int(mp.nobs), hidden_zero_n=int(P.hz.sum()),
                                       coef_pct_points=round(float(mp.params["hz"]), 3), se=round(float(mp.bse["hz"]), 3),
                                       p=float(mp.pvalues["hz"]),
                                       mean_leave_later_all=round(float(P.leave_later.mean()), 2))
    ms = smf.ols("leave_later ~ hz_s + overall + leave_now + C(year)", data=P).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(P.cid)[0]})
    res["pooled_secondary_exploratory"] = dict(n=int(ms.nobs), flagged_n=int(P.hz_s.sum()),
                                               coef_pct_points=round(float(ms.params["hz_s"]), 3),
                                               se=round(float(ms.bse["hz_s"]), 3), p=float(ms.pvalues["hz_s"]))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=lambda o: int(o) if isinstance(o, (np.integer, np.bool_)) else str(o))
    print(json.dumps(res, indent=1, default=lambda o: int(o) if isinstance(o, (np.integer, np.bool_)) else str(o)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
