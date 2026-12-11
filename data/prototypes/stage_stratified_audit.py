"""Within-sleep-stage re-run of the Sleep-EDF Phi/D/R audit (wo-20261211-45c1c011).

Hypothesis: Phi-D r=0.822 and R's inertness are driven by sleep stage. Stage is
held fixed here: correlations per stage (W, N1, N2, N3 incl. N4, REM), R
variability per stage, a stage-demeaned (pooled within-stage) correlation, and
the exponent fit on pooled data for reference.
Input: directory/CSV of HIRM Sleep_EDF_Batch epochs (cols stage, Phi, D_eff, R_obs).
Usage: python stage_stratified_audit.py --input DIR [--json-out F] | --demo
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

_p = Path(__file__).with_name("recompute_sleep_edf_audit.py")
_s = importlib.util.spec_from_file_location("recompute_sleep_edf_audit", _p)
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)

# level -> group; N4 merged into N3 (as slow-wave sleep)
GROUP = {5: "W", 4: "REM", 3: "N1", 2: "N2", 1: "N3", 0: "N3"}


def stratify(records, r_column="R_obs"):
    # R_obs can legitimately be 0; the shared loader needs >0, so load directly.
    cols = {"phi": [], "r": [], "d": [], "g": [], "lv": []}
    for rec in records:
        lv = base.parse_stage(rec.get("stage", ""))
        try:
            phi, r, d = float(rec["Phi"]), float(rec[r_column]), float(rec["D_eff"])
        except (KeyError, TypeError, ValueError):
            continue
        if lv is None or not all(np.isfinite([phi, r, d])):
            continue
        for k, v in zip(cols, (phi, r, d, GROUP[lv], lv)):
            cols[k].append(v)
    return {k: np.asarray(v) for k, v in cols.items()}


def stage_stats(a, mask):
    phi, r, d = a["phi"][mask], a["r"][mask], a["d"][mask]
    out = {"n": int(mask.sum())}
    for name, x, y in (("phi_d", phi, d), ("phi_r", phi, r), ("r_d", r, d)):
        out[name + "_pearson"] = base.pearson(x, y)
        out[name + "_spearman"] = base.spearman(x, y) if len(x) > 1 else float("nan")
    out["r_std"] = float(np.std(r)) if len(r) else float("nan")
    out["r_frac_at_max"] = float(np.mean(r >= a["r"].max())) if len(r) else float("nan")
    return out


def run(records, r_column="R_obs"):
    a = stratify(records, r_column)
    if len(a["g"]) < 10:
        raise ValueError("fewer than 10 valid epochs")
    res = {"n_epochs": int(len(a["g"])), "r_column": r_column,
           "pooled": stage_stats(a, np.ones(len(a["g"]), bool)), "stages": {}}
    # stage-demeaned: remove each stage's mean, then correlate (pooled within-stage r)
    dm = {}
    for k in ("phi", "r", "d"):
        x = a[k].astype(float).copy()
        for g in np.unique(a["g"]):
            m = a["g"] == g
            x[m] -= x[m].mean()
        dm[k] = x
    res["within_stage_pooled"] = {
        "phi_d_pearson": base.pearson(dm["phi"], dm["d"]),
        "phi_r_pearson": base.pearson(dm["phi"], dm["r"]),
        "r_d_pearson": base.pearson(dm["r"], dm["d"]),
    }
    for g in ("W", "N1", "N2", "N3", "REM"):
        m = a["g"] == g
        if m.sum() >= 3:
            res["stages"][g] = stage_stats(a, m)
    # pooled exponent fit (needs stage variation, so cannot be done within one stage)
    pos = (a["phi"] > 0) & (a["r"] > 0) & (a["d"] > 0)
    if pos.sum() > 10:
        e = base.fit_multiplicative_exponents(a["phi"][pos], a["r"][pos], a["d"][pos], a["lv"][pos])
        res["pooled_exponents_phi_r_d"] = [float(x) for x in e]
    res["r_inert_within_stage"] = bool(res["stages"]) and all(
        abs(s["r_d_pearson"]) < 0.1 and abs(s["phi_r_pearson"]) < 0.1 or s["r_std"] < 1e-3
        for s in res["stages"].values() if s["n"] >= 30)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--r-column", default="R_obs")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)
    if args.demo == (args.input is not None):
        ap.error("choose exactly one of --input or --demo")
    if args.demo:
        recs = base.synthetic_epochs()
        col = "R_theory"
    else:
        recs, _ = base.load_records(args.input)
        col = args.r_column
    res = run(recs, col)
    print(json.dumps(res, indent=2))
    if args.json_out:
        args.json_out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
