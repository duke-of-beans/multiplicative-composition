import importlib.util
from pathlib import Path

import numpy as np

MODULE_PATH = Path(__file__).resolve().parents[1] / "mc_property_tests.py"
SPEC = importlib.util.spec_from_file_location("mc_property_tests", MODULE_PATH)
mc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mc)

# Statements the paper makes that the harness is expected to find false as written.
KNOWN_FAILS = {"O3", "O6", "O8"}


def results(trials=300):
    return {r["id"]: r for r in mc.run_all(trials=trials, seed=1)}


def test_expected_pass_fail_split():
    res = results()
    assert {k for k, r in res.items() if r["status"] == "FAIL"} == KNOWN_FAILS
    assert len(res) == len(mc.PROPS) == 35


def test_paper2_paper3_properties():
    res = results(100)
    for pid in ("V1", "F1", "AR1", "AR3", "AR4", "AR5", "P3Z", "P3O"):
        assert res[pid]["status"] == "PASS", res[pid]
    for pid in ("AR2", "P3Z2"):
        assert res[pid]["kind"] == "refutation" and res[pid]["violations"] > 0


def test_failures_carry_counterexamples():
    res = results()
    for pid in KNOWN_FAILS:
        assert res[pid]["counterexample"] is not None
    # O3: counterexample must have alpha >= 1 (the claim only holds for alpha < 1)
    assert res["O3"]["counterexample"]["case"]["a"][0] >= 1.0


def test_refutations_find_witnesses():
    res = results()
    for pid in ("R1", "R2", "R3"):
        assert res[pid]["kind"] == "refutation" and res[pid]["violations"] > 0


def test_harness_detects_a_broken_property():
    # a power law with an exponent perturbation must violate the Cauchy equation
    p = dict(id="X", ref="", statement="", kind="universal",
             gen=lambda r: dict(x=r.uniform(0.5, 2, 2), lam=r.uniform(0.5, 2, 2)),
             check=lambda c: (np.isclose(
                 (lambda z: np.prod(z) * (1 + 0.1 * np.sin(z[0])))(c["x"] * c["lam"]),
                 (lambda z: np.prod(z) * (1 + 0.1 * np.sin(z[0])))(c["x"]) *
                 (lambda z: np.prod(z) * (1 + 0.1 * np.sin(z[0])))(c["lam"])), ""))
    assert mc.run_property(p, 100, 0)["status"] == "FAIL"


def test_illustration_numbers():
    f = mc.power_law([8, 7, 9, 2, 6], [0.2] * 5)
    assert abs(f - 5.7059) < 1e-3  # paper says 5.53
    assert abs(0.2 * f / 2 / (0.2 * f / 9) - 4.5) < 1e-9


def test_deterministic():
    a = [r["violations"] for r in mc.run_all(trials=100, seed=5)]
    b = [r["violations"] for r in mc.run_all(trials=100, seed=5)]
    assert a == b
