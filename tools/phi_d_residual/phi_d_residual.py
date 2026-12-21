"""Does D_eff add anything once Phi is partialled out?

Two modes:

  --csv-dir DIR   Full per-epoch analysis on Sleep-EDF batch CSVs
                  (columns: stage, Phi, D_eff). Residualises D on Phi,
                  refits the multiplicative exponent grid and compares
                  10-fold logistic accuracy for base / residual / Phi-only.

  --from-audit    Moment decomposition using only the audit's published
                  summary numbers (stage means, counts, Cohen's d, Pearson r).
                  It estimates the within-stage Phi-D correlation that the
                  aggregate r implies, then the residual effect of D.

numpy only. No pandas/scipy/sklearn.
"""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

STAGES = ["W", "R", "1", "2", "3", "4"]
LEVEL = {
    "Sleep stage W": 5, "W": 5,
    "Sleep stage R": 4, "R": 4,
    "Sleep stage 1": 3, "1": 3,
    "Sleep stage 2": 2, "2": 2,
    "Sleep stage 3": 1, "3": 1,
    "Sleep stage 4": 0, "4": 0,
}


def ranks(x):
    x = np.asarray(x, float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    xs = x[order]
    i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[order[i:j]] = 0.5 * (i + j - 1) + 1
        i = j
    return r


def spearman(x, y):
    return float(np.corrcoef(ranks(x), ranks(y))[0, 1])


def ols_residual(y, x):
    X = np.column_stack([np.ones(len(x)), np.asarray(x, float)])
    coef, *_ = np.linalg.lstsq(X, np.asarray(y, float), rcond=None)
    resid = np.asarray(y, float) - X @ coef
    return resid, coef


def load_epochs(csv_dir, return_groups=False):
    """return_groups adds a 4th array: the source file (recording) of each epoch."""
    phi, d, stage, grp = [], [], [], []
    files = sorted(Path(csv_dir).glob("S[0-9]*_R*.csv"))
    if not files:
        raise SystemExit("no S[0-9]*_R*.csv under %s" % csv_dir)
    for f in files:
        with open(f, newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("stage") not in LEVEL:
                    continue
                phi.append(float(row["Phi"]))
                d.append(float(row["D_eff"]))
                stage.append(LEVEL[row["stage"]])
                grp.append(f.name)
    out = np.asarray(phi, float), np.asarray(d, float), np.asarray(stage, int)
    return out + (np.asarray(grp),) if return_groups else out


def _standardise(X):
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    return (X - mu) / sd


def _logistic(X, y, l2=1.0, iters=40):
    """Ridge logistic regression by Newton steps. X has no intercept column."""
    n, p = X.shape
    Z = np.column_stack([np.ones(n), X])
    w = np.zeros(p + 1)
    reg = np.eye(p + 1) * l2
    reg[0, 0] = 0.0
    for _ in range(iters):
        eta = Z @ w
        pr = 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))
        g = Z.T @ (pr - y) + reg @ w
        h = (Z * (pr * (1 - pr))[:, None]).T @ Z + reg
        step = np.linalg.solve(h, g)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def cv_accuracy(X, y, k=10, seed=0, groups=None):
    """k-fold accuracy. With groups, whole groups (recordings) share a fold."""
    n = len(y)
    rng = np.random.default_rng(seed)
    if groups is None:
        folds = np.array_split(rng.permutation(n), k)
    else:
        ids = rng.permutation(np.unique(groups))
        if len(ids) < k:
            raise ValueError("need at least k=%d groups, got %d" % (k, len(ids)))
        folds = [np.flatnonzero(np.isin(groups, g)) for g in np.array_split(ids, k)]
    correct = 0
    for i in range(k):
        test = folds[i]
        train = np.concatenate([folds[j] for j in range(k) if j != i])
        if len(np.unique(y[train])) < 2:
            continue
        mu, sd = X[train].mean(0), X[train].std(0)
        sd[sd == 0] = 1.0
        Ztr = (X[train] - mu) / sd
        Zte = (X[test] - mu) / sd
        w = _logistic(Ztr, y[train])
        pred = (np.column_stack([np.ones(len(test)), Zte]) @ w) > 0
        correct += int((pred == y[test]).sum())
    return correct / n


def exponent_fit(phi, d, level):
    """Grid as in the audit: each exponent in [0.2, 2.0] step 0.1.
    Returns the (a, b) that maximises Spearman rho against stage level."""
    lp, ld = np.log(np.maximum(phi, 1e-12)), np.log(np.maximum(d, 1e-12))
    grid = np.round(np.arange(0.2, 2.0001, 0.1), 1)
    best = None
    for a in grid:
        for b in grid:
            rho = spearman(a * lp + b * ld, level)
            if best is None or rho > best["spearman_vs_stage"]:
                best = {"phi_exponent": float(a), "d_exponent": float(b),
                        "spearman_vs_stage": float(rho)}
    return best


def analyse_epochs(phi, d, level, groups=None):
    con = np.isin(level, [5, 4])
    unc = np.isin(level, [2, 1, 0])
    keep = con | unc
    y = con[keep].astype(int)
    p, dk, lk = phi[keep], d[keep], level[keep]
    g = None if groups is None else np.asarray(groups)[keep]

    d_lin, coef_lin = ols_residual(dk, p)
    logd, _ = ols_residual(np.log(np.maximum(dk, 1e-12)), np.log(np.maximum(p, 1e-12)))
    d_log = np.exp(logd)

    base = np.column_stack([p, dk])
    resid_lin = np.column_stack([p, d_lin])
    resid_log = np.column_stack([p, d_log])
    phi_only = p[:, None]

    out = {
        "n_epochs": int(len(level)),
        "n_classified": int(keep.sum()),
        "n_conscious": int(y.sum()),
        "n_unconscious": int(len(y) - y.sum()),
        "phi_d_pearson_all": float(np.corrcoef(phi, d)[0, 1]),
        "phi_d_pearson_labelled": float(np.corrcoef(p, dk)[0, 1]),
        "d_on_phi_linear_slope": float(coef_lin[1]),
        "phi_d_pearson_residual_linear": float(np.corrcoef(p, d_lin)[0, 1]),
        "phi_logd_pearson_residual_log": float(np.corrcoef(np.log(np.maximum(p, 1e-12)), logd)[0, 1]),
        "cohens_d": {
            "Phi": float((p[y == 1].mean() - p[y == 0].mean()) /
                         math.sqrt(((y.sum() - 1) * p[y == 1].var(ddof=1) +
                                    (len(y) - y.sum() - 1) * p[y == 0].var(ddof=1)) /
                                   (len(y) - 2))),
            "D_eff": float((dk[y == 1].mean() - dk[y == 0].mean()) /
                           math.sqrt(((y.sum() - 1) * dk[y == 1].var(ddof=1) +
                                      (len(y) - y.sum() - 1) * dk[y == 0].var(ddof=1)) /
                                     (len(y) - 2))),
            "D_eff_residual_linear": float((d_lin[y == 1].mean() - d_lin[y == 0].mean()) /
                                           math.sqrt(((y.sum() - 1) * d_lin[y == 1].var(ddof=1) +
                                                      (len(y) - y.sum() - 1) * d_lin[y == 0].var(ddof=1)) /
                                                     (len(y) - 2))),
        },
        "exponent_fit": {
            "base_Phi_D": exponent_fit(p, dk, lk),
            "residual_Phi_D": exponent_fit(p, np.maximum(d_log, 1e-12), lk),
        },
    }
    designs = {
        "multiplicative_base": np.log(np.maximum(base, 1e-12)),
        "multiplicative_residual_log": np.log(np.maximum(resid_log, 1e-12)),
        "additive_base": base,
        "additive_residual_linear": resid_lin,
        "phi_only": phi_only,
    }
    # Reverse direction: Phi residualised on D, D kept raw (does Phi survive?).
    p_lin, _ = ols_residual(p, dk)
    p_logr, _ = ols_residual(np.log(np.maximum(p, 1e-12)), np.log(np.maximum(dk, 1e-12)))
    designs["additive_phi_resid_on_D"] = np.column_stack([p_lin, dk])
    designs["multiplicative_phi_resid_on_D"] = np.column_stack([p_logr, np.log(np.maximum(dk, 1e-12))])
    designs["d_only"] = dk[:, None]
    out["cv10_accuracy_pct"] = {k: 100 * cv_accuracy(X, y) for k, X in designs.items()}
    if g is not None:
        out["n_groups"] = int(len(np.unique(g)))
        out["cv10_accuracy_pct_by_recording"] = {
            k: 100 * cv_accuracy(X, y, groups=g) for k, X in designs.items()}
    return out


def _weighted_mean(means, counts, stages):
    n = sum(counts[s] for s in stages)
    return sum(counts[s] * means[s] for s in stages) / n


def _within_class_var(means, counts, stages_con, stages_unc, s_class):
    """Remove the between-stage part from a class-pooled SD.

    Cohen's d denominator pools every conscious epoch (W and R) and every
    unconscious epoch (N2, N3, N4), so it includes the W-vs-R and N2-vs-N3-vs-N4
    mean gaps.  Subtract those to isolate within-stage variance.
    """
    nc = sum(counts[s] for s in stages_con)
    nu = sum(counts[s] for s in stages_unc)
    mc = _weighted_mean(means, counts, stages_con)
    mu = _weighted_mean(means, counts, stages_unc)
    vbc = sum(counts[s] / nc * (means[s] - mc) ** 2 for s in stages_con)
    vbu = sum(counts[s] / nu * (means[s] - mu) ** 2 for s in stages_unc)
    var_between_within_class = (nc * vbc + nu * vbu) / (nc + nu)
    return s_class ** 2 - var_between_within_class


def decompose(means_phi, means_d, counts, d_phi, d_d, r,
              stages_con=("W", "R"), stages_unc=("2", "3", "4")):
    """Recover the within-stage Phi-D correlation implied by aggregate numbers.

    Assumes a common within-stage covariance (homoscedastic).  Between-stage
    covariance is computed from the stage means; what is left of the total
    covariance is within-stage.
    """
    n = float(sum(counts.values()))
    p = {s: counts[s] / n for s in counts}
    mu_phi = sum(p[s] * means_phi[s] for s in counts)
    mu_d = sum(p[s] * means_d[s] for s in counts)
    var_b_phi = sum(p[s] * (means_phi[s] - mu_phi) ** 2 for s in counts)
    var_b_d = sum(p[s] * (means_d[s] - mu_d) ** 2 for s in counts)
    cov_b = sum(p[s] * (means_phi[s] - mu_phi) * (means_d[s] - mu_d) for s in counts)

    delta_phi = _weighted_mean(means_phi, counts, stages_con) - \
        _weighted_mean(means_phi, counts, stages_unc)
    delta_d = _weighted_mean(means_d, counts, stages_con) - \
        _weighted_mean(means_d, counts, stages_unc)
    s_class_phi = delta_phi / d_phi
    s_class_d = delta_d / d_d

    var_w_phi = _within_class_var(means_phi, counts, stages_con, stages_unc, s_class_phi)
    var_w_d = _within_class_var(means_d, counts, stages_con, stages_unc, s_class_d)
    if var_w_phi <= 0 or var_w_d <= 0:
        raise ValueError("implied within-stage variance is non-positive; "
                         "summary moments are inconsistent with the model")
    sd_phi = math.sqrt(var_w_phi)
    sd_d = math.sqrt(var_w_d)

    total_sd_phi = math.sqrt(sd_phi ** 2 + var_b_phi)
    total_sd_d = math.sqrt(sd_d ** 2 + var_b_d)
    cov_total = r * total_sd_phi * total_sd_d
    cov_within = cov_total - cov_b
    rho_within = cov_within / (sd_phi * sd_d)

    resid_d = d_d - rho_within * d_phi
    resid_d_std = resid_d / math.sqrt(max(1 - rho_within ** 2, 1e-12))
    return {
        "n": int(n),
        "overall_phi_d_pearson": float(r),
        "implied_within_stage_phi_d_pearson": float(rho_within),
        "phi_shared_share_of_d_variance": float(rho_within ** 2),
        "d_independent_share_of_variance": float(1 - rho_within ** 2),
        "vif_phi_d_within_stage": float(1 / max(1 - rho_within ** 2, 1e-12)),
        "cohens_d_D_original": float(d_d),
        "cohens_d_D_after_partialling_phi": float(resid_d),
        "cohens_d_D_after_partialling_phi_standardised": float(resid_d_std),
        "cohens_d_Phi": float(d_phi),
        "within_sd_phi": float(sd_phi),
        "within_sd_d": float(sd_d),
        "between_stage_var_phi": float(var_b_phi),
        "between_stage_var_d": float(var_b_d),
        "between_stage_cov": float(cov_b),
        "note": "Assumes equal within-stage covariance. Between-stage part comes "
                "from the published stage means; the rest of the reported "
                "correlation is within stage.",
    }


def from_audit(audit_json, refit_json, reported_json=None):
    a = json.loads(Path(audit_json).read_text())
    h = json.loads(Path(refit_json).read_text())
    reported = json.loads(Path(reported_json).read_text()) if reported_json else {}
    counts = {
        "W": a["stage_counts"]["Sleep stage W"],
        "R": a["stage_counts"]["Sleep stage R"],
        "1": a["stage_counts"]["Sleep stage 1"],
        "2": a["stage_counts"]["Sleep stage 2"],
        "3": a["stage_counts"]["Sleep stage 3"],
        "4": a["stage_counts"]["Sleep stage 4"],
    }
    out = decompose(
        h["mean_by_stage"]["Phi"],
        h["mean_by_stage"]["D_eff"],
        counts,
        a["cohens_d_conscious_vs_unconscious"]["Phi"],
        a["cohens_d_conscious_vs_unconscious"]["D_eff"],
        a["pearson"]["Phi_D"],
    )
    d_phi = a["cohens_d_conscious_vs_unconscious"]["Phi"]
    d_d = a["cohens_d_conscious_vs_unconscious"]["D_eff"]
    out["sensitivity_residual_d"] = {
        "note": "Cohen's d of D after partialling Phi, for candidate within-stage "
                "Phi-D correlations. The overall r is an upper bound on the "
                "within-stage r, so the +0.822 row is the most favourable case "
                "for D.",
        "rows": [{"within_rho": float(rho),
                  "residual_d": float(d_d - rho * d_phi),
                  "residual_d_standardised": float((d_d - rho * d_phi) /
                                                    math.sqrt(max(1 - rho ** 2, 1e-12)))}
                 for rho in (0.5, 0.65, 0.75, 0.822)],
    }
    out["audit_optimal_exponents"] = reported.get("optimal_exponents")
    out["reported_phi_d_pearson"] = a["pearson"]["Phi_D"]
    out["audit_exponent_note"] = (
        "The audit's grid is [0.2, 2.0] per exponent and its fit landed at "
        "Phi=2.0 (max) and D=0.2 (min). A positive-exponent refit of a D "
        "residual with a non-positive conditional effect cannot lift D above "
        "the 0.2 floor, so C collapses to Phi^2."
    )
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv-dir")
    ap.add_argument("--from-audit", action="store_true")
    ap.add_argument("--audit-json", default="data/prototypes/results/sleep_edf_audit_faithful_recompute.json")
    ap.add_argument("--refit-json", default="data/results/hirm_r_refit_results.json")
    ap.add_argument("--reported-json", default="data/prototypes/reported_sleep_edf_audit.json")
    ap.add_argument("--json-out")
    args = ap.parse_args()

    if args.from_audit:
        out = from_audit(args.audit_json, args.refit_json, args.reported_json)
    elif args.csv_dir:
        phi, d, level, grp = load_epochs(args.csv_dir, return_groups=True)
        out = analyse_epochs(phi, d, level, groups=grp)
    else:
        raise SystemExit("pass --csv-dir DIR or --from-audit")

    text = json.dumps(out, indent=2)
    print(text)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n")


if __name__ == "__main__":
    main()
