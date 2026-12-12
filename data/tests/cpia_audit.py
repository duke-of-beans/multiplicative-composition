"""
cpia_audit.py -- additive audit of the World Bank CPIA / IDA Resource Allocation Index.

The CPIA rates IDA-eligible countries on 16 criteria (1 = low to 6 = high), averaged
within four clusters, and the clusters are averaged into the IDA Resource Allocation
Index (IRAI). The rating feeds the formula that allocates IDA grants and credits.
An average lets strength on some criteria hide a near-failure on another.

Part 1  Hidden-zero audit: country-years whose average looks adequate while at least
        one criterion is at the bottom of the scale.
Part 2  Forward validation: holding the average fixed, does the weakest criterion
        (or the gap between the average and the geometric mean) predict what happens
        next? Outcomes from outside the CPIA: GDP per person growth and under-5
        mortality change over the next 5 years, and any battle deaths in the next 5.

Data: World Bank API (source 31 CPIA; WDI for outcomes). Cached to <cache_dir>.
Usage: python -I cpia_audit.py <cache_dir> <out.json>
"""
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

CRIT = {"BREG": "business regulation", "DEBT": "debt policy", "ENVR": "environmental sustainability",
        "FINQ": "budget and financial management", "FINS": "financial sector", "FISP": "fiscal policy",
        "GNDR": "gender equality", "HRES": "building human resources", "MACR": "macroeconomic management",
        "PADM": "public administration", "PRES": "equity of public resource use",
        "PROP": "property rights and rule-based governance", "PROT": "social protection",
        "REVN": "revenue mobilization", "TRAD": "trade", "TRAN": "transparency, accountability, corruption"}
OUTCOMES = {"gdppc": "NY.GDP.PCAP.KD", "u5mr": "SH.DYN.MORT", "battle": "VC.BTL.DETH", "pop": "SP.POP.TOTL"}


def fetch(code, cache):
    path = os.path.join(cache, code + ".json")
    if not os.path.exists(path):
        url = f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&date=1995:2024&per_page=20000"
        for i in range(4):
            try:
                with urllib.request.urlopen(url, timeout=90) as r:
                    data = r.read()
                break
            except Exception:
                time.sleep(5 * (i + 1))
        with open(path, "wb") as f:
            f.write(data)
    rows = json.load(open(path))[1] or []
    return pd.DataFrame([(x["countryiso3code"], x["country"]["value"], int(x["date"]), x["value"])
                         for x in rows if x["value"] is not None and x["countryiso3code"]],
                        columns=["iso", "country", "year", code])


def main(cache, out):
    os.makedirs(cache, exist_ok=True)
    df = None
    for k in list(CRIT) + ["IRAI"]:
        x = fetch(f"IQ.CPA.{k}.XQ", cache).rename(columns={f"IQ.CPA.{k}.XQ": k})
        df = x if df is None else df.merge(x[["iso", "year", k]], on=["iso", "year"], how="outer")
    crit = list(CRIT)
    df = df.dropna(subset=crit).copy()
    df["mean16"] = df[crit].mean(axis=1)
    df["geo16"] = np.exp(np.log(df[crit]).mean(axis=1))
    df["min16"] = df[crit].min(axis=1)
    df["weakest"] = df[crit].idxmin(axis=1).map(CRIT)
    df["gap"] = df["mean16"] - df["geo16"]
    res = dict(source="World Bank CPIA (API source 31), 16 criteria, 1-6 scale", generated="2026-12-10",
               country_years=int(len(df)), countries=int(df.iso.nunique()),
               years=[int(df.year.min()), int(df.year.max())],
               irai_vs_mean16_corr=round(float(df[["IRAI", "mean16"]].dropna().corr().iloc[0, 1]), 4))

    # ---------- Part 1: hidden zeros
    hz = df[(df.mean16 >= 3.5) & (df.min16 <= 2.0)]
    res["hidden_zero_rule"] = "average of 16 criteria >= 3.5 (the upper half of IDA countries) while at least one criterion <= 2.0"
    res["mean16_ge_3_5"] = int((df.mean16 >= 3.5).sum())
    res["hidden_zero_country_years"] = int(len(hz))
    res["hidden_zero_examples"] = hz.sort_values("min16")[["country", "year", "mean16", "min16", "weakest"]] \
        .head(15).round(2).to_dict("records")
    res["weakest_criterion_counts_in_hidden_zeros"] = hz.weakest.value_counts().to_dict()
    res["rank_reversals"] = dict(
        note="pairs of countries in the same year where the average ranks A above B but the geometric mean ranks B above A",
        share_of_pairs=None)
    pairs = tot = 0
    for _, g in df.groupby("year"):
        m, gm = g.mean16.to_numpy(), g.geo16.to_numpy()
        dm = np.sign(m[:, None] - m[None, :])
        dg = np.sign(gm[:, None] - gm[None, :])
        iu = np.triu_indices(len(g), 1)
        tot += len(iu[0])
        pairs += int(((dm[iu] * dg[iu]) < 0).sum())
    res["rank_reversals"]["share_of_pairs"] = round(pairs / tot, 4)
    res["rank_reversals"]["pairs"] = pairs

    # ---------- Part 2: forward validation
    out_df = None
    for k, code in OUTCOMES.items():
        x = fetch(code, cache).rename(columns={code: k})[["iso", "year", k]]
        out_df = x if out_df is None else out_df.merge(x, on=["iso", "year"], how="outer")
    o = out_df.set_index(["iso", "year"])

    def fwd(iso, y, k, h):
        try:
            return o.loc[(iso, y + h), k]
        except KeyError:
            return np.nan
    rows = []
    for r in df.itertuples():
        g0, g5 = fwd(r.iso, r.year, "gdppc", 0), fwd(r.iso, r.year, "gdppc", 5)
        u0, u5 = fwd(r.iso, r.year, "u5mr", 0), fwd(r.iso, r.year, "u5mr", 5)
        bd = [fwd(r.iso, r.year, "battle", h) for h in range(1, 6)]
        rows.append(dict(iso=r.iso, year=r.year,
                         growth5=np.log(g5 / g0) if g0 and g5 and g0 > 0 and g5 > 0 else np.nan,
                         u5_change5=np.log(u5 / u0) if u0 and u5 and u0 > 0 and u5 > 0 else np.nan,
                         battle5=float(np.nansum(bd) > 0) if not np.all(np.isnan(bd)) else 0.0,
                         lgdp0=np.log(g0) if g0 and g0 > 0 else np.nan,
                         lu50=np.log(u0) if u0 and u0 > 0 else np.nan))
    f = df.merge(pd.DataFrame(rows), on=["iso", "year"])
    for c in ["mean16", "geo16", "min16", "gap"]:
        f[c + "_z"] = (f[c] - f[c].mean()) / f[c].std()
    res["corr_mean_geo"] = round(float(f[["mean16", "geo16"]].corr().iloc[0, 1]), 4)
    res["corr_mean_min"] = round(float(f[["mean16", "min16"]].corr().iloc[0, 1]), 4)
    tests = []
    for y, ctrl in [("growth5", "lgdp0"), ("u5_change5", "lu50 + lgdp0"), ("battle5", "lgdp0")]:
        for extra in ["min16_z", "gap_z"]:
            sub = f.dropna(subset=[y, "lgdp0"] + (["lu50"] if "lu50" in ctrl else []))
            form = f"{y} ~ mean16_z + {extra} + {ctrl} + C(year)"
            m = smf.ols(form, data=sub).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(sub.iso)[0]})
            m0 = smf.ols(f"{y} ~ mean16_z + {ctrl} + C(year)", data=sub).fit()
            tests.append(dict(outcome=y, added=extra, n=int(m.nobs), countries=int(sub.iso.nunique()),
                              mean16=dict(coef=round(float(m.params["mean16_z"]), 4), p=float(m.pvalues["mean16_z"])),
                              added_term=dict(coef=round(float(m.params[extra]), 4), se=round(float(m.bse[extra]), 4),
                                              p=float(m.pvalues[extra])),
                              r2_average_only=round(float(m0.rsquared), 4), r2_with_added=round(float(m.rsquared), 4)))
    res["forward_validation"] = tests
    res["forward_note"] = ("Coefficients per standard deviation. growth5 = 5-year log GDP per person growth "
                           "(higher better); u5_change5 = 5-year log change in under-5 mortality (lower better); "
                           "battle5 = any battle deaths in the next 5 years (lower better). MC predicts: holding the "
                           "average fixed, a higher minimum helps (growth up, mortality and conflict down), and a larger "
                           "gap hurts. Year fixed effects; standard errors clustered by country.")
    # plain comparison: hidden-zero vs same-average peers
    f["band"] = pd.cut(f.mean16, [3.5, 3.75, 4.0, 4.5])
    hzf = f[(f.mean16 >= 3.5) & (f.min16 <= 2.0)]
    peers = f[(f.mean16 >= 3.5) & (f.min16 >= 3.0)]
    res["plain_comparison"] = dict(
        hidden_zero=dict(n=int(len(hzf)), growth5=round(float(hzf.growth5.mean()), 4),
                         u5_change5=round(float(hzf.u5_change5.mean()), 4), battle5=round(float(hzf.battle5.mean()), 4),
                         mean16=round(float(hzf.mean16.mean()), 3)),
        no_weak_criterion=dict(n=int(len(peers)), growth5=round(float(peers.growth5.mean()), 4),
                               u5_change5=round(float(peers.u5_change5.mean()), 4), battle5=round(float(peers.battle5.mean()), 4),
                               mean16=round(float(peers.mean16.mean()), 3)))
    with open(out, "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
