import importlib.util
from pathlib import Path

import numpy as np
import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "recompute_sleep_edf_audit.py"
SPEC = importlib.util.spec_from_file_location("recompute_sleep_edf_audit", MODULE_PATH)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def test_parse_stage_aliases():
    assert audit.parse_stage("Sleep stage W") == 5
    assert audit.parse_stage("Sleep stage R") == 4
    assert audit.parse_stage("N3") == 1
    assert audit.parse_stage("4") == 0
    assert audit.parse_stage("junk") is None


def test_rankdata_averages_ties():
    ranks = audit.rankdata(np.array([10.0, 20.0, 20.0, 40.0]))
    assert np.allclose(ranks, [1.0, 2.5, 2.5, 4.0])


def test_pearson_and_cohens_d():
    x = np.arange(10, dtype=float)
    assert audit.pearson(x, 2 * x + 1) == pytest.approx(1.0)
    assert audit.cohens_d(np.array([2.0, 3.0, 4.0]), np.array([0.0, 1.0, 2.0])) > 0


def test_transition_targets_stop_at_recording_boundaries():
    arrays = {
        "stage_level": np.array([5, 5, 2, 2, 1, 1, 1]),
        "group": np.array(["a", "a", "a", "a", "b", "b", "b"], dtype=object),
    }
    indices, target = audit.transition_targets(arrays)
    assert indices.tolist() == [0, 1, 2, 4, 5]
    assert target[indices].tolist() == [0, 1, 0, 0, 0]


def test_exponents_recover_zero_r_weight():
    records = audit.synthetic_epochs(n_per_recording=160, recordings=4, seed=3)
    arrays = audit.records_to_arrays(records, "R_theory")
    exponents = audit.fit_multiplicative_exponents(
        arrays["phi"], arrays["r"], arrays["d"], arrays["stage_level"]
    )
    normalized = audit.normalize_exponents(exponents)
    assert abs(normalized[1]) < 0.2
    assert abs(normalized[0] - 1.0) < 1e-12


def test_compute_metrics_returns_all_headline_fields():
    records = audit.synthetic_epochs(n_per_recording=180, recordings=5, seed=11)
    computed = audit.compute_metrics(records, "R_theory", folds=3, seed=5)
    for key in (
        "n_epochs",
        "multiplicative_accuracy_pct",
        "additive_accuracy_pct",
        "cohens_d_r_wake_vs_n4",
        "optimal_exponents",
        "phi_d_pearson_r",
    ):
        assert key in computed
    assert 0 <= computed["multiplicative_accuracy_pct"] <= 100
    assert 0 <= computed["additive_accuracy_pct"] <= 100
    assert np.isfinite(computed["phi_d_pearson_r"])


def test_diff_rows_marks_match_and_drift():
    baseline = {
        "n_epochs": 10,
        "multiplicative_accuracy_pct": 82.9,
        "additive_accuracy_pct": 80.1,
        "cohens_d_r": -0.020,
        "optimal_exponents": {"phi": 2.0, "r": 0.0, "d": 0.2},
        "phi_d_pearson_r": 0.822,
        "tolerances": {
            "n_epochs": 0,
            "multiplicative_accuracy_pct": 1.0,
            "additive_accuracy_pct": 1.0,
            "cohens_d_r": 0.05,
            "exponent_r_normalized": 0.15,
            "exponent_d_over_phi": 0.15,
            "phi_d_pearson_r": 0.02,
        },
    }
    computed = {
        "n_epochs": 10,
        "multiplicative_accuracy_pct": 83.2,
        "additive_accuracy_pct": 80.0,
        "cohens_d_r_wake_vs_n4": -0.010,
        "normalized_exponents": {"phi": 1.0, "r": 0.02, "d": 0.1},
        "phi_d_pearson_r": 0.80,
    }
    rows = {row["metric"]: row for row in audit.diff_rows(baseline, computed)}
    assert rows["n_epochs"]["status"] == "MATCH"
    assert rows["multiplicative_accuracy_pct"]["status"] == "MATCH"
    assert rows["phi_d_pearson_r"]["status"] == "DRIFT"


def test_load_records_and_choose_r_column(tmp_path):
    csv_path = tmp_path / "epochs.csv"
    csv_path.write_text(
        "stage,Phi,R_obs,D_eff\n"
        "Sleep stage W,4.0,1.0,3.0\n"
        "Sleep stage 2,2.0,1.0,1.5\n"
        "Sleep stage 4,0.5,0.9,0.3\n",
        encoding="utf-8",
    )
    records, paths = audit.load_records(csv_path)
    assert len(paths) == 1
    assert len(records) == 3
    assert audit.choose_r_column(records, "auto") == "R_obs"


def test_cli_demo_smoke(capsys):
    assert audit.main(["--demo", "--folds", "3"]) == 0
    output = capsys.readouterr().out
    assert "diff against audit report" in output
    assert "SYNTHETIC DEMO" in output


def test_cli_reads_raw_csv(tmp_path, capsys):
    csv_path = tmp_path / "S1_R1.csv"
    rows = ["stage,Phi,R_theory,D_eff"]
    stages = ["Sleep stage W", "Sleep stage 2", "Sleep stage 4", "Sleep stage 2"]
    for run in range(8):
        stage = stages[run % len(stages)]
        phi = 5.0 - run * 0.4
        for offset in range(5):
            rows.append(f"{stage},{phi},{1.0 + 0.01 * offset},{phi ** 0.9:.6f}")
    csv_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert audit.main(["--input", str(csv_path), "--folds", "2"]) == 0
    output = capsys.readouterr().out
    assert f"input: {csv_path}" in output
    assert "verdict:" in output
