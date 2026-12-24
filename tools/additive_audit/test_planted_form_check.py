import numpy as np
import pytest

pytest.importorskip("pandas")
from planted_form_check import pick, planted, run  # noqa: E402


def test_noiseless_recovers_additive_and_multiplicative():
    rng = np.random.default_rng(1)
    assert pick(planted("additive", 500, 0.0, rng)) == "additive"
    assert pick(planted("multiplicative", 500, 0.0, rng)) == "multiplicative"


def test_run_shape():
    rows = run(sizes=(50,), noises=(0.5,), reps=3)
    assert len(rows) == 3 and all(0 <= r["share_picks_multiplicative"] <= 1 for r in rows)
