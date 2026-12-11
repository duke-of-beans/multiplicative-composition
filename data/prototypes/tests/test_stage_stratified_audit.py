import importlib.util
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "stage_stratified_audit.py"
S = importlib.util.spec_from_file_location("stage_stratified_audit", P)
m = importlib.util.module_from_spec(S)
S.loader.exec_module(m)


def test_demo_stage_confound():
    # synthetic: D tracks Phi only through stage-level means + noise
    res = m.run(m.base.synthetic_epochs(), "R_theory")
    assert set(res["stages"]) >= {"W", "N2"}
    assert res["pooled"]["phi_d_pearson"] > 0.5
    assert abs(res["within_stage_pooled"]["phi_r_pearson"]) < 0.2


def test_bad_rows_skipped():
    recs = [{"stage": "Sleep stage W", "Phi": "x", "R_obs": "1", "D_eff": "1"}] * 20
    try:
        m.run(recs)
        assert False
    except ValueError:
        pass
