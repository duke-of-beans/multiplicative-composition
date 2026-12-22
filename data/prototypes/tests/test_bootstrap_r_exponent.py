import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap_r_exponent as m  # noqa: E402


def synth(informative_r, seed=0, n_subj=6, n=400):
    rng = np.random.default_rng(seed)
    subs = {}
    for s in range(n_subj):
        lv = rng.choice([5, 4, 2, 1, 0], n)
        con = np.isin(lv, [4, 5])
        phi = rng.normal(con * 2.0, 1.0, n)
        d = rng.normal(0, 1, n)
        r = rng.normal(con * 2.0, 0.5, n) if informative_r else rng.normal(0, 1, n)
        subs[f"S{s:03d}"] = np.column_stack([phi, r, d, lv])
    return subs


def test_inert_r_includes_zero():
    out = m.bootstrap(synth(False), 20)
    assert out['zero_in_ci'] and out['ci95'][0] == 0


def test_informative_r_excludes_zero():
    out = m.bootstrap(synth(True), 20)
    assert not out['zero_in_ci'] and out['ci95'][0] > 0
