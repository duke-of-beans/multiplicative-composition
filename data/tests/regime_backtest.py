"""
regime_backtest.py -- did history reward fixing the weakest link?

Data: V-Dem country-year dataset (vdemdata R package, data/vdem.RData;
https://github.com/vdeminstitute/vdemdata). Not committed here (34 MB).

THE QUESTION
A country improves its democracy components over five years. Holding the total
amount of improvement fixed, does it matter WHERE the improvement went?

  Additive composition says no: only the total matters.
  Multiplicative composition (MC) says yes: improvement in the weakest component
  is worth the most, because the change in the multiplicative score weights each
  component's gain by 1 / its starting level.

The five components are V-Dem's electoral democracy (polyarchy) components:
freedom of expression, freedom of association, suffrage, clean elections,
elected officials. Outcomes come from outside V-Dem's expert coding:
GDP per capita (Fariss et al. / Maddison) and life expectancy (Gapminder / UN).

DESIGN (no overlap between the improvement window and the outcome window)
  t      start level of each component
  t..t+5 improvement window: change in each component
  t+5..t+15 outcome window: log GDP per capita growth, life-expectancy change

Part 1, horse race. Regress the later outcome on BOTH the change in the additive
score (mean of components) and the change in the multiplicative score (mean of
log components), with controls. If MC is right, the multiplicative change carries
information the additive change does not.

Part 2, plain comparison. Among windows with a real improvement, compare windows
where most of the gain went to the weakest component with windows where most went
to the strongest.

Part 3, simulator learned from history. A gradient-boosted model is trained to
predict later growth from the component levels. It is not told to add or multiply.
Then every country is given the same improvement budget, allocated three ways
(even, strongest-first, weakest-first), and the learned model predicts the outcome.
This is predictive, not causal.

Usage: python -I regime_backtest.py <vdem.RData> <out.json>
"""
import json
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
COMP = ["v2x_freexp_altinf", "v2x_frassoc_thick", "v2x_suffr", "v2xel_frefair", "v2x_elecoff"]
LABEL = {"v2x_freexp_altinf": "expression", "v2x_frassoc_thick": "association",
         "v2x_suffr": "suffrage", "v2xel_frefair": "clean elections", "v2x_elecoff": "elected officials"}
RNG = np.random.default_rng(20261210)


def load(path):
    import pyreadr
    d = list(pyreadr.read_r(path).values())[0]
    d = d[["country_name", "country_text_id", "year", *COMP, "e_gdppc", "e_pelifeex", "e_civil_war"]].copy()
    d["year"] = d["year"].astype(int)
    return d


def build_windows(d, floor):
    """One row per (country, start year t), t on a 5-year grid."""
    d = d.set_index(["country_text_id", "year"])
    rows = []
    for (cid, t) in d.index:
        if t % 5:
            continue
        try:
            a, b, c = d.loc[(cid, t)], d.loc[(cid, t + 5)], d.loc[(cid, t + 15)]
        except KeyError:
            continue
        x0, x1 = a[COMP].astype(float), b[COMP].astype(float)
        if x0.isna().any() or x1.isna().any():
            continue
        r = dict(country=a["country_name"], cid=cid, t=t, decade=(t // 10) * 10)
        lx0, lx1 = np.log(np.maximum(x0, floor)), np.log(np.maximum(x1, floor))
        r["A0"], r["A1"] = x0.mean(), x1.mean()
        r["M0"], r["M1"] = lx0.mean(), lx1.mean()
        r["dA"], r["dM"] = r["A1"] - r["A0"], r["M1"] - r["M0"]
        gain = np.maximum(x1.values - x0.values, 0)
        r["gain_total"] = gain.sum()
        weak, strong = int(np.argmin(x0.values)), int(np.argmax(x0.values))
        r["weak"], r["strong"] = COMP[weak], COMP[strong]
        r["share_weak"] = gain[weak] / gain.sum() if gain.sum() > 0 else np.nan
        r["share_strong"] = gain[strong] / gain.sum() if gain.sum() > 0 else np.nan
        for k, v in zip(COMP, x0.values):
            r["x0_" + k] = v
        for k, v in zip(COMP, x1.values):
            r["x1_" + k] = v
        g5, g15 = b["e_gdppc"], c["e_gdppc"]
        r["lgdp5"] = np.log(g5) if pd.notna(g5) and g5 > 0 else np.nan
        r["growth"] = (np.log(g15) - np.log(g5)) if pd.notna(g5) and pd.notna(g15) and g5 > 0 and g15 > 0 else np.nan
        l5, l15 = b["e_pelifeex"], c["e_pelifeex"]
        r["life5"] = l5
        r["dlife"] = l15 - l5 if pd.notna(l5) and pd.notna(l15) else np.nan
        cw = [d.loc[(cid, yy), "e_civil_war"] if (cid, yy) in d.index else np.nan for yy in range(t + 5, t + 16)]
        r["war_onset"] = (float(np.nanmax(cw[1:]) > 0) if cw[0] == 0 and not np.all(np.isnan(cw[1:])) else np.nan)
        rows.append(r)
    w = pd.DataFrame(rows)
    # z-score the two changes so their coefficients are comparable (effect of a 1-SD change)
    for k in ["dA", "dM"]:
        w[k + "_z"] = (w[k] - w[k].mean()) / w[k].std()
    return w


def horse_race(w, y, ctrl, fe):
    sub = w.dropna(subset=[y, "lgdp5", "life5"])
    f = f"{y} ~ dA_z + dM_z + {ctrl}" + (" + C(cid)" if fe else "") + " + C(decade)"
    m = smf.ols(f, data=sub).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(sub["cid"])[0]})
    fa = smf.ols(f.replace("dM_z + ", ""), data=sub).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(sub["cid"])[0]})
    fm = smf.ols(f.replace("dA_z + ", ""), data=sub).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(sub["cid"])[0]})
    out = dict(outcome=y, country_fixed_effects=fe, n=int(m.nobs), countries=int(sub["cid"].nunique()))
    for k in ["dA_z", "dM_z"]:
        out[k] = dict(coef=round(float(m.params[k]), 4), se=round(float(m.bse[k]), 4), p=float(m.pvalues[k]))
    out["r2_additive_only"] = round(float(fa.rsquared), 4)
    out["r2_multiplicative_only"] = round(float(fm.rsquared), 4)
    out["r2_both"] = round(float(m.rsquared), 4)
    return out


def level_race(w, y, fe=True):
    """The shadow-gap test. Holding the additive LEVEL fixed, does the multiplicative level
    (i.e. a smaller hidden-zero gap) predict the later outcome? Uses the start-of-outcome levels."""
    sub = w.dropna(subset=[y, "lgdp5", "life5"]).copy()
    sub["A_z"] = (sub["A1"] - sub["A1"].mean()) / sub["A1"].std()
    sub["M_z"] = (sub["M1"] - sub["M1"].mean()) / sub["M1"].std()
    sub["gap"] = sub["A1"] - np.exp(sub["M1"])          # additive minus geometric mean
    g = pd.factorize(sub["cid"])[0]
    f = f"{y} ~ A_z + M_z + lgdp5 + life5" + (" + C(cid)" if fe else "") + " + C(decade)"
    m = smf.ols(f, data=sub).fit(cov_type="cluster", cov_kwds={"groups": g})
    out = dict(outcome=y, country_fixed_effects=fe, n=int(m.nobs),
               corr_A_M=round(float(sub[["A1", "M1"]].corr().iloc[0, 1]), 3),
               mean_gap=round(float(sub["gap"].mean()), 3))
    for k in ["A_z", "M_z"]:
        out[k] = dict(coef=round(float(m.params[k]), 4), se=round(float(m.bse[k]), 4), p=float(m.pvalues[k]))
    return out


def power_check(w, y, ctrl):
    """Can the outcome tell the two scores apart at all? Each score alone, and their correlation."""
    sub = w.dropna(subset=[y, "lgdp5", "life5"])
    g = pd.factorize(sub["cid"])[0]
    out = dict(outcome=y, corr_dA_dM=round(float(sub[["dA", "dM"]].corr().iloc[0, 1]), 3))
    for k in ["dA_z", "dM_z"]:
        m = smf.ols(f"{y} ~ {k} + {ctrl} + C(cid) + C(decade)", data=sub).fit(cov_type="cluster", cov_kwds={"groups": g})
        out[k + "_alone"] = dict(coef=round(float(m.params[k]), 4), se=round(float(m.bse[k]), 4), p=float(m.pvalues[k]))
    return out


def plain_comparison(w, y):
    sub = w.dropna(subset=[y]).query("gain_total >= 0.10")
    weak = sub[sub["share_weak"] >= 0.5]
    strong = sub[(sub["share_strong"] >= 0.5) & (sub["weak"] != sub["strong"])]
    # match on total gain and starting additive level by quintile cells
    sub = sub.assign(gq=pd.qcut(sub["gain_total"], 5, labels=False, duplicates="drop"),
                     aq=pd.qcut(sub["A0"], 5, labels=False, duplicates="drop"))
    diffs, wts = [], []
    for _, cell in sub.groupby(["gq", "aq"]):
        cw = cell[cell["share_weak"] >= 0.5][y]
        cs = cell[(cell["share_strong"] >= 0.5) & (cell["weak"] != cell["strong"])][y]
        if len(cw) >= 3 and len(cs) >= 3:
            diffs.append(cw.mean() - cs.mean())
            wts.append(min(len(cw), len(cs)))
    matched = float(np.average(diffs, weights=wts)) if diffs else float("nan")
    # bootstrap the matched difference by country
    ids = sub["cid"].unique()
    boots = []
    for _ in range(500):
        pick = RNG.choice(ids, len(ids))
        bs = pd.concat([sub[sub["cid"] == i] for i in pick])
        dd, ww = [], []
        for _, cell in bs.groupby(["gq", "aq"]):
            cw = cell[cell["share_weak"] >= 0.5][y]
            cs = cell[(cell["share_strong"] >= 0.5) & (cell["weak"] != cell["strong"])][y]
            if len(cw) >= 3 and len(cs) >= 3:
                dd.append(cw.mean() - cs.mean()); ww.append(min(len(cw), len(cs)))
        if dd:
            boots.append(np.average(dd, weights=ww))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(outcome=y, windows_with_gain_ge_0_10=int(len(sub)),
                weakest_first_windows=int(len(weak)), strongest_first_windows=int(len(strong)),
                mean_weakest_first=round(float(weak[y].mean()), 4),
                mean_strongest_first=round(float(strong[y].mean()), 4),
                matched_difference=round(matched, 4), matched_ci95=[round(float(lo), 4), round(float(hi), 4)],
                matched_cells=len(diffs))


def simulator(w, budget=0.15):
    sub = w.dropna(subset=["growth", "lgdp5"]).reset_index(drop=True)
    feats = ["x1_" + c for c in COMP] + ["lgdp5", "t"]
    X, y, g = sub[feats].to_numpy(float), sub["growth"].to_numpy(float), sub["cid"].to_numpy()
    # out-of-sample skill, holding out whole countries
    pred = np.zeros_like(y)
    for tr, te in GroupKFold(5).split(X, y, g):
        mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                            min_samples_leaf=40, random_state=0).fit(X[tr], y[tr])
        pred[te] = mdl.predict(X[te])
    oos_r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                        min_samples_leaf=40, random_state=0).fit(X, y)
    x0 = sub[["x0_" + c for c in COMP]].to_numpy(float)

    def allocate(rule):
        x = x0.copy()
        for r in range(len(x)):
            left = budget
            if rule == "even":
                room = 1 - x[r]
                add = np.minimum(room, budget / len(COMP))
                x[r] += add
                continue
            order = np.argsort(x[r]) if rule == "weakest" else np.argsort(-x[r])
            for i in order:
                put = min(left, 1 - x[r, i])
                x[r, i] += put
                left -= put
                if left <= 1e-12:
                    break
        return x

    res = {}
    for rule in ["even", "strongest", "weakest"]:
        xn = allocate(rule)
        Xc = np.column_stack([xn, sub["lgdp5"], sub["t"]])
        res[rule] = float(mdl.predict(Xc).mean())
    # a model that cannot see interactions (additive in the components) for contrast
    from sklearn.linear_model import LinearRegression
    lin = LinearRegression().fit(X, y)
    lin_res = {}
    for rule in ["even", "strongest", "weakest"]:
        xn = allocate(rule)
        lin_res[rule] = float(lin.predict(np.column_stack([xn, sub["lgdp5"], sub["t"]])).mean())
    return dict(n=int(len(sub)), countries=int(sub["cid"].nunique()), budget_total_component_points=budget,
                learned_model_out_of_sample_r2=round(float(oos_r2), 4),
                learned_model_mean_10yr_log_growth=
                    {k: round(v, 5) for k, v in res.items()},
                learned_weakest_minus_strongest=round(res["weakest"] - res["strongest"], 5),
                learned_weakest_minus_even=round(res["weakest"] - res["even"], 5),
                additive_linear_model_mean_10yr_log_growth={k: round(v, 5) for k, v in lin_res.items()},
                note="10-year log growth; 0.01 = about 1 percent more GDP per person after 10 years. "
                     "Predictive model, not causal.")


def main(path, out):
    d = load(path)
    results = dict(generated="2026-12-10", source="V-Dem country-year (vdemdata, data/vdem.RData)",
                   components={c: LABEL[c] for c in COMP})
    for floor in [0.05, 0.01, 0.10]:
        w = build_windows(d, floor)
        key = f"floor_{floor}"
        ctrl = "A0 + M0 + lgdp5 + life5"
        results[key] = dict(
            windows=int(len(w)), countries=int(w["cid"].nunique()), years=[int(w.t.min()), int(w.t.max())],
            horse_race=[horse_race(w, y, ctrl, fe) for y in ["growth", "dlife"] for fe in (False, True)],
            post_1945=[horse_race(w[w.t >= 1945], y, ctrl, True) for y in ["growth", "dlife"]],
        )
        if floor == 0.05:
            results["level_race"] = [level_race(w, y, fe) for y in ["growth", "dlife", "war_onset"] for fe in (False, True)]
            results["power_check"] = [power_check(w, y, ctrl) for y in ["growth", "dlife", "war_onset"]]
            results["civil_war_onset_horse_race"] = horse_race(w, "war_onset", ctrl, False)
            results["plain_comparison"] = [plain_comparison(w, y) for y in ["growth", "dlife"]]
            results["simulator"] = simulator(w)
            results["most_common_weakest_component"] = w["weak"].map(LABEL).value_counts().to_dict()
    with open(out, "w") as f:
        json.dump(results, f, indent=1)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
