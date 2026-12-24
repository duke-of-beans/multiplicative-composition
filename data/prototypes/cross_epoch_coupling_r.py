"""Cross-epoch coupling candidate for R (prototype, wo-20261224-25553963).

R_cc[t] = Gaussian MI of (Phi[k], Phi[k+1]) over a centred window of adjacent
epochs within one recording: -0.5*ln(1-rho^2). Relational (epoch vs next epoch),
not a within-epoch entropy proxy. Then refits multiplicative Phi^a R^b D^c vs
additive using the faithful recompute's loader and threshold scorer.
Usage: python cross_epoch_coupling_r.py --input DIR [--json-out F]
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
from faithful_recompute_sleep_edf_audit import LEVEL, best_threshold, ranks


def lagged_mi(x, w=7):
    """Windowed lag-1 Gaussian MI of series x; shortcut: linear coupling only, use kNN MI to upgrade."""
    x = np.asarray(x, float); n = len(x); out = np.zeros(n)
    for t in range(n):
        s = x[max(0, t - w): t + w + 1]
        if len(s) < 4 or s[:-1].std() == 0 or s[1:].std() == 0:
            continue
        rho = np.corrcoef(s[:-1], s[1:])[0, 1]
        out[t] = -0.5 * np.log(max(1 - rho ** 2, 1e-9))
    return out


def load(d):
    phi, dd, rcc, lv = [], [], [], []
    for f in sorted(Path(d).glob('S[0-9]*_R*.csv')):
        rows = [r for r in csv.DictReader(open(f, newline=''))]  # keep order: adjacency matters
        p = np.array([float(r['Phi']) for r in rows])
        m = lagged_mi(p)
        for r, mi in zip(rows, m):
            if r['stage'] in LEVEL:  # filter after MI so neighbours stay adjacent
                phi.append(float(r['Phi'])); dd.append(float(r['D_eff'])); rcc.append(mi); lv.append(LEVEL[r['stage']])
    return [np.asarray(v, float) for v in (phi, dd, rcc)] + [np.asarray(lv, int)]


def fit(phi, r, d, lv, grid=(0, 0.5, 1, 2, 3)):
    mm = lambda x: (x - x.min()) / (x.max() - x.min() + 1e-12)
    lab = np.isin(lv, [5, 4, 2, 1, 0]); y = np.isin(lv[lab], [5, 4]).astype(int)
    p, q, e = mm(phi)[lab], mm(r)[lab], mm(d)[lab]
    best = max(((best_threshold(p ** a * q ** b * e ** c, y)['accuracy_pct'], (a, b, c))
                for a in grid[1:] for b in grid for c in grid))
    return {'multiplicative_best_acc_pct': best[0], 'optimal_exponents_phi_r_d': best[1],
            'additive_acc_pct': best_threshold((p + q + e) / 3, y)['accuracy_pct'],
            'pearson_R_Phi': float(np.corrcoef(r, phi)[0, 1]),
            'spearman_R_Phi': float(np.corrcoef(ranks(r), ranks(phi))[0, 1])}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--input', required=True); ap.add_argument('--json-out')
    a = ap.parse_args(); out = fit(*load(a.input)); print(json.dumps(out, indent=2))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(out, indent=2) + '\n')
