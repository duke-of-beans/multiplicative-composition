"""Independent recomputation of the Sleep-EDF additive audit, using the
definitions stated in HIRM/Empirical/Results/MC_Additive_Audit/ADDITIVE_AUDIT_REPORT.md.

Written from the report's stated method (min-max normalised components,
C_add = mean, C_mult = product, conscious = {W, REM} vs unconscious = {N2, N3, N4},
N1 excluded, best single threshold, pooled-SD Cohen's d, Pearson r, Spearman rho
against stage level W5 R4 N1 3 N2 2 N3 1 N4 0). Does not import or execute the
audit's own JS. numpy only.
"""
import argparse, csv, json
from pathlib import Path
import numpy as np

LEVEL = {'Sleep stage W': 5, 'Sleep stage R': 4, 'Sleep stage 1': 3,
         'Sleep stage 2': 2, 'Sleep stage 3': 1, 'Sleep stage 4': 0}


def load(d):
    phi, r_obs, r_th, dd, lv = [], [], [], [], []
    files = sorted(Path(d).glob('S[0-9]*_R*.csv'))
    for f in files:
        for row in csv.DictReader(open(f, newline='')):
            if row['stage'] not in LEVEL:
                continue
            phi.append(float(row['Phi'])); r_obs.append(float(row['R_obs']))
            r_th.append(float(row['R_theory'])); dd.append(float(row['D_eff']))
            lv.append(LEVEL[row['stage']])
    a = lambda x: np.asarray(x, float)
    return len(files), a(phi), a(r_obs), a(r_th), a(dd), np.asarray(lv, int)


def ranks(x):
    x = np.asarray(x, float)
    o = np.argsort(x, kind='mergesort'); r = np.empty(len(x)); xs = x[o]
    i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[o[i:j]] = 0.5 * (i + j - 1) + 1; i = j
    return r


def spearman(x, y):
    return float(np.corrcoef(ranks(x), ranks(y))[0, 1])


def cohen(a, b):
    p = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / p)


def best_threshold(v, y):
    """Exact best accuracy over every threshold 'predict conscious if v >= t'."""
    o = np.argsort(v, kind='mergesort'); vs, ys = v[o], y[o]
    n, P = len(y), int(y.sum()); N = n - P
    # predicting conscious for indices >= k: TP = P - (#pos below k), TN = #neg below k
    pos_below = np.concatenate([[0], np.cumsum(ys)]); neg_below = np.arange(n + 1) - pos_below
    valid = np.concatenate([[True], vs[1:] != vs[:-1], [True]])  # cut only between distinct values
    acc = np.where(valid, (P - pos_below + neg_below) / n, -1)
    k = int(np.argmax(acc)); tp = P - pos_below[k]; tn = neg_below[k]
    return {'accuracy_pct': 100 * float(acc[k]), 'sensitivity_pct': 100 * tp / P,
            'specificity_pct': 100 * tn / N, 'balanced_accuracy_pct': 50 * (tp / P + tn / N)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--json-out')
    a = ap.parse_args()
    nfiles, phi, r_obs, r_th, d, lv = load(a.input)
    mm = lambda x: (x - x.min()) / (x.max() - x.min())
    rk = lambda x: ranks(x) / len(x)
    pn, rn, dn = mm(phi), mm(r_th), mm(d)
    c_add, c_mult, c_raw = (pn + rn + dn) / 3, pn * rn * dn, phi * r_th * d
    lab = np.isin(lv, [5, 4]) | np.isin(lv, [2, 1, 0])
    y = np.isin(lv[lab], [5, 4]).astype(int)
    con, unc = np.isin(lv, [5, 4]), np.isin(lv, [2, 1, 0])
    out = {
        'n_files': nfiles, 'n_epochs': int(len(lv)),
        'stage_counts': {k: int((lv == v).sum()) for k, v in LEVEL.items()},
        'n_conscious': int(y.sum()), 'n_unconscious': int(len(y) - y.sum()),
        'majority_baseline_pct': 100 * float(max(y.mean(), 1 - y.mean())),
        'raw_C': best_threshold(c_raw[lab], y),
        'multiplicative_norm': best_threshold(c_mult[lab], y),
        'additive_norm': best_threshold(c_add[lab], y),
        'phi_alone': best_threshold(phi[lab], y),
        # Robustness: same comparison with rank (percentile) scaling instead of min-max.
        'multiplicative_rank_norm': best_threshold((rk(phi) * rk(r_th) * rk(d))[lab], y),
        'additive_rank_norm': best_threshold(((rk(phi) + rk(r_th) + rk(d)) / 3)[lab], y),
        'multiplicative_rank_norm_phi_d': best_threshold((rk(phi) * rk(d))[lab], y),
        'additive_rank_norm_phi_d': best_threshold(((rk(phi) + rk(d)) / 2)[lab], y),
        'multiplicative_norm_phi_d': best_threshold((pn * dn)[lab], y),
        'additive_norm_phi_d': best_threshold(((pn + dn) / 2)[lab], y),
        'cohens_d_conscious_vs_unconscious': {'Phi': cohen(phi[con], phi[unc]), 'D_eff': cohen(d[con], d[unc]), 'R_obs': cohen(r_obs[con], r_obs[unc])},
        'R_obs': {'mean_conscious': float(r_obs[con].mean()), 'mean_unconscious': float(r_obs[unc].mean()),
                  'min': float(r_obs.min()), 'max': float(r_obs.max()),
                  'cv_pct': 100 * float(r_obs.std() / r_obs.mean()),
                  'share_at_clip_1.0_pct': 100 * float((r_obs >= 1.0).mean())},
        'pearson': {'Phi_D': float(np.corrcoef(phi, d)[0, 1]), 'R_Phi': float(np.corrcoef(r_obs, phi)[0, 1]), 'R_D': float(np.corrcoef(r_obs, d)[0, 1])},
        'spearman_vs_stage_level_full_data': {'Phi': spearman(phi, lv), 'D_eff': spearman(d, lv), 'R_theory': spearman(r_th, lv),
                                              'Phi_R_D_unit': spearman(c_raw, lv), 'Phi2_D0.2': spearman(phi ** 2 * d ** 0.2, lv)},
    }
    rng = np.random.default_rng(0)
    subs = []
    for s in range(20):
        idx = np.concatenate([rng.permutation(np.flatnonzero(lv == v))[:500] for v in range(6)])
        subs.append([spearman(phi[idx], lv[idx]), spearman(c_raw[idx], lv[idx]), spearman((phi ** 2 * d ** 0.2)[idx], lv[idx])])
    subs = np.array(subs)
    out['spearman_500_per_stage_20_draws'] = {'Phi_mean': float(subs[:, 0].mean()), 'Phi_sd': float(subs[:, 0].std()),
                                              'unit_mean': float(subs[:, 1].mean()), 'Phi2_D0.2_mean': float(subs[:, 2].mean())}
    print(json.dumps(out, indent=2))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(out, indent=2) + '\n')


if __name__ == '__main__':
    main()
