"""
hvbp_payments.py -- descriptive (not pre-registered): what Medicare's FY2024 HVBP payment adjustment factors
(Table 16B, FY2024 IPPS final rule) were for the 62 hospitals flagged in research/HVBP_FORWARD.md.
A factor above 1 means the hospital got back more than the 2% withheld (a net bonus); below 1, a net penalty.
Usage: python -I hvbp_payments.py <hospitals_2024-01-31.zip> <FY2024_Table16B.txt> <out.json>
"""
import io
import json
import sys
import zipfile

import numpy as np
import pandas as pd


def main(zpath, t16b, out):
    z = zipfile.ZipFile(zpath)
    t = pd.read_csv(io.TextIOWrapper(z.open("hvbp_tps.csv"), encoding="latin-1"), dtype={"Facility ID": str})
    # same population as hvbp_forward.py: all four domain scores and TPS present
    doms = ["Unweighted Normalized Clinical Outcomes Domain Score", "Unweighted Person And Community Engagement Domain Score",
            "Unweighted Normalized Safety Domain Score", "Unweighted Normalized Efficiency And Cost Reduction Domain Score"]
    for c in doms:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["clin"] = t[doms[0]]
    t["TPS"] = pd.to_numeric(t["Total Performance Score"], errors="coerce")
    t = t.dropna(subset=doms + ["TPS"])
    med = t.TPS.median()
    t["flag"] = (t.TPS >= med) & (t.clin == 0)
    f = pd.read_csv(t16b, sep="\t", skiprows=1, dtype=str, encoding="latin-1").iloc[:, :2]
    f.columns = ["Facility ID", "factor"]
    f["factor"] = pd.to_numeric(f["factor"], errors="coerce")
    m = t.merge(f.dropna(), on="Facility ID")
    top = m[m.TPS >= med]
    fl, ot = top[top.flag], top[~top.flag]
    all_low_clin_ok = m[(m.TPS < med)]
    res = dict(source="FY2024 IPPS Final Rule Table 16B (actual HVBP adjustment factors); FY2024 TPS archive 2024-01-31",
               generated="2026-12-10", hospitals_with_factor=int(len(m)),
               flagged=dict(n=int(len(fl)), share_net_bonus=round(float((fl.factor > 1).mean()), 4),
                            mean_factor=round(float(fl.factor.mean()), 6), min_factor=round(float(fl.factor.min()), 6),
                            max_factor=round(float(fl.factor.max()), 6)),
               other_top_half=dict(n=int(len(ot)), share_net_bonus=round(float((ot.factor > 1).mean()), 4),
                                   mean_factor=round(float(ot.factor.mean()), 6)),
               bottom_half=dict(n=int(len(all_low_clin_ok)), share_net_bonus=round(float((all_low_clin_ok.factor > 1).mean()), 4),
                                mean_factor=round(float(all_low_clin_ok.factor.mean()), 6)),
               reading=("factor multiplies the hospital's FY2024 base operating DRG payments; dollars need each hospital's "
                        "Medicare payments, not in these files"))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
