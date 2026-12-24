import numpy as np
from cross_epoch_coupling_r import lagged_mi, fit


def test_mi_high_for_smooth_low_for_noise():
    rng = np.random.default_rng(0)
    smooth = np.cumsum(rng.normal(size=300)); noise = rng.normal(size=300)
    assert lagged_mi(smooth, 15).mean() > 3 * lagged_mi(noise, 15).mean()


def test_fit_runs_and_reports_keys():
    rng = np.random.default_rng(1)
    lv = rng.choice([5, 4, 2, 1, 0], 400); phi = lv + rng.normal(size=400)
    out = fit(phi, rng.random(400), rng.random(400), lv)
    assert out['multiplicative_best_acc_pct'] > 50 and len(out['optimal_exponents_phi_r_d']) == 3
