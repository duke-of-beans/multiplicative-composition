"""Subject-level bootstrap of the best exponent on R in C = Phi * R^b * D^c.

Phi's exponent is fixed at 1 (a monotone power of C leaves the best-threshold
accuracy unchanged, so only b, c are identifiable). Each draw resamples whole
subjects (S000..S008, files S###_R*.csv) with replacement, grid-searches
(b, c), and records b. Reports the percentile 95% CI and whether 0 is inside.
numpy only.
"""
import argparse, csv, json
from pathlib import Path
import numpy as np
from faithful_recompute_sleep_edf_audit import LEVEL, best_threshold

GRID = np.round(np.arange(0, 2.01, 0.25), 2)
EPS = 1e-3  # keeps log() finite after min-max


def load_by_subject(d):
    subs = {}
    for f in sorted(Path(d).glob('S[0-9]*_R*.csv')):
        rows = [r for r in csv.DictReader(open(f, newline='')) if r['stage'] in LEVEL]
        s = subs.setdefault(f.name.split('_')[0], [])
        s += [(float(r['Phi']), float(r['R_theory']), float(r['D_eff']), LEVEL[r['stage']]) for r in rows]
    return {k: np.array(v, float) for k, v in subs.items()}


def logs(a):
    """Min-max (over this sample) then log of the three components."""
    mm = lambda x: np.log((x - x.min()) / (x.max() - x.min()) + EPS)
    return mm(a[:, 0]), mm(a[:, 1]), mm(a[:, 2])


def fit_b(a):
    """Best (b, c) on the grid by threshold accuracy; ties go to the smaller b."""
    lp, lr, ld = logs(a)
    y = np.isin(a[:, 3], [4, 5]).astype(int)
    lab = np.isin(a[:, 3], [0, 1, 2, 4, 5])  # N1 excluded
    best = (-1, None, None)
    for b in GRID:
        for c in GRID:
            acc = best_threshold((lp + b * lr + c * ld)[lab], y[lab])['accuracy_pct']
            if acc > best[0] + 1e-12:
                best = (acc, float(b), float(c))
    return best


def bootstrap(subs, n_boot, seed=0):
    keys = sorted(subs)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        pick = rng.choice(len(keys), len(keys))
        a = np.concatenate([subs[keys[i]] for i in pick])
        if not np.isin(a[:, 3], [4, 5]).any() or not np.isin(a[:, 3], [0, 1, 2]).any():
            continue
        bs.append(fit_b(a)[1])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {'n_boot_used': len(bs), 'ci95': [float(lo), float(hi)], 'zero_in_ci': bool(lo <= 0 <= hi),
            'boot_mean_b': float(np.mean(bs)), 'share_b_eq_0': float(np.mean(np.array(bs) == 0))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--n-boot', type=int, default=200)
    ap.add_argument('--json-out')
    a = ap.parse_args()
    subs = load_by_subject(a.input)
    acc, b, c = fit_b(np.concatenate(list(subs.values())))
    out = {'n_subjects': len(subs), 'n_epochs': int(sum(len(v) for v in subs.values())),
           'point_fit': {'b': b, 'c': c, 'accuracy_pct': acc}, **bootstrap(subs, a.n_boot)}
    print(json.dumps(out, indent=2))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(out, indent=2) + '\n')


if __name__ == '__main__':
    main()
