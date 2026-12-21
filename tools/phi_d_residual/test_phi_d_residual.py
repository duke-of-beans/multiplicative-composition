import csv
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

import phi_d_residual as pdr

ROOT = Path(__file__).resolve().parents[2]


def synth_stages(n_per_stage=4000, within_rho=0.65, seed=7):
    rng = np.random.default_rng(seed)
    stage_means = {
        "W": (21.0, 0.634), "R": (15.8, 0.619), "1": (18.0, 0.646),
        "2": (14.4, 0.619), "3": (9.2, 0.505), "4": (7.6, 0.460),
    }
    counts = {s: n_per_stage for s in stage_means}
    phi, d, level = [], [], []
    for s, (m_phi, m_d) in stage_means.items():
        z1 = rng.standard_normal(n_per_stage)
        z2 = within_rho * z1 + math.sqrt(1 - within_rho ** 2) * rng.standard_normal(n_per_stage)
        phi.append(m_phi + 4.2 * z1)
        d.append(m_d + 0.049 * z2)
        level.append(np.full(n_per_stage, pdr.LEVEL[s]))
    return np.concatenate(phi), np.concatenate(d), np.concatenate(level), counts


def cohen(a, b):
    sp = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return (a.mean() - b.mean()) / sp


class TestResidual(unittest.TestCase):
    def test_residual_is_orthogonal(self):
        rng = np.random.default_rng(1)
        x = rng.standard_normal(500)
        y = 3 * x + rng.standard_normal(500)
        resid, coef = pdr.ols_residual(y, x)
        self.assertAlmostEqual(float(np.corrcoef(x, resid)[0, 1]), 0.0, places=10)
        self.assertAlmostEqual(float(coef[1]), 3.0, delta=0.3)

    def test_decompose_recovers_within_rho(self):
        phi, d, level, counts = synth_stages(within_rho=0.65)
        means_phi = {s: float(phi[level == pdr.LEVEL[s]].mean()) for s in counts}
        means_d = {s: float(d[level == pdr.LEVEL[s]].mean()) for s in counts}
        con = np.isin(level, [5, 4])
        unc = np.isin(level, [2, 1, 0])
        d_phi = cohen(phi[con], phi[unc])
        d_d = cohen(d[con], d[unc])
        r = float(np.corrcoef(phi, d)[0, 1])
        out = pdr.decompose(means_phi, means_d, counts, d_phi, d_d, r)
        self.assertAlmostEqual(out["implied_within_stage_phi_d_pearson"], 0.65, delta=0.04)
        self.assertGreater(out["d_independent_share_of_variance"], 0.4)

    def test_exponent_fit_recovers_signal(self):
        rng = np.random.default_rng(3)
        level = rng.integers(0, 6, 5000)
        phi = np.exp(0.9 * level + 0.6 * rng.standard_normal(5000)) + 0.1
        d = np.exp(0.4 * level + 0.5 * rng.standard_normal(5000)) + 0.01
        fit = pdr.exponent_fit(phi, d, level)
        self.assertGreater(fit["phi_exponent"], fit["d_exponent"])
        self.assertGreater(fit["spearman_vs_stage"], 0.4)

    def test_cv_accuracy_separates_signal(self):
        rng = np.random.default_rng(5)
        y = rng.integers(0, 2, 800)
        X = np.column_stack([y + 0.5 * rng.standard_normal(800),
                             y + 0.5 * rng.standard_normal(800)])
        self.assertGreater(pdr.cv_accuracy(X, y, k=5), 0.75)


class TestGroupedFolds(unittest.TestCase):
    def test_groups_never_straddle_train_and_test(self):
        rng = np.random.default_rng(2)
        groups = np.repeat(np.arange(20), 40)
        y = rng.integers(0, 2, 800)
        X = np.column_stack([y + 0.5 * rng.standard_normal(800), rng.standard_normal(800)])
        self.assertGreater(pdr.cv_accuracy(X, y, k=5, groups=groups), 0.75)
        # every epoch is scored exactly once, so accuracy is a multiple of 1/n
        acc = pdr.cv_accuracy(X, y, k=5, groups=groups)
        self.assertAlmostEqual(acc * 800, round(acc * 800))

    def test_analyse_epochs_reports_by_recording(self):
        rng = np.random.default_rng(4)
        level = np.tile([5, 4, 2, 1, 0], 400)
        groups = np.repeat(np.arange(20), 100)
        phi = 6.0 + 3.0 * level + rng.standard_normal(2000)
        d = 0.45 + 0.035 * level + 0.01 * rng.standard_normal(2000)
        out = pdr.analyse_epochs(phi, d, level, groups=groups)
        self.assertEqual(out["n_groups"], 20)
        self.assertEqual(set(out["cv10_accuracy_pct_by_recording"]), set(out["cv10_accuracy_pct"]))
        self.assertIn("multiplicative_phi_resid_on_D", out["cv10_accuracy_pct_by_recording"])
        self.assertIn("additive_phi_resid_on_D", out["cv10_accuracy_pct_by_recording"])

    def test_too_few_groups_raises(self):
        with self.assertRaises(ValueError):
            pdr.cv_accuracy(np.zeros((20, 1)), np.zeros(20, int), k=10, groups=np.repeat(np.arange(4), 5))


class TestCsvMode(unittest.TestCase):
    def _write_batch(self, root):
        rng = np.random.default_rng(11)
        stages = ["Sleep stage W", "Sleep stage R", "Sleep stage 1",
                  "Sleep stage 2", "Sleep stage 3", "Sleep stage 4"]
        levels = [5, 4, 3, 2, 1, 0]
        with open(Path(root) / "S000_R1.csv", "w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["time", "C", "Phi", "R_obs", "R_theory", "D_eff",
                             "sigma", "stage", "subject", "recording"])
            for stage, level in zip(stages, levels):
                phi = 6.0 + 3.0 * level + rng.standard_normal(150)
                d = 0.45 + 0.035 * level + 0.01 * rng.standard_normal(150)
                for i in range(150):
                    writer.writerow([i, 1.0, phi[i], 1.0, 3.0, d[i], 0.5,
                                     stage, 0, 1])
            writer.writerow([0, 1.0, 1.0, 1.0, 3.0, 0.5, 0.5,
                             "Movement time", 0, 1])
            writer.writerow([0, 1.0, 1.0, 1.0, 3.0, 0.5, 0.5,
                             "Sleep stage ?", 0, 1])

    def test_load_epochs_skips_unlabelled_rows(self):
        with tempfile.TemporaryDirectory() as root:
            self._write_batch(root)
            phi, d, level = pdr.load_epochs(root)
        self.assertEqual(len(phi), 900)
        self.assertEqual(len(level), 900)
        self.assertEqual(sorted(set(level.tolist())), [0, 1, 2, 3, 4, 5])

    def test_analyse_epochs_uses_excluded_stage_one(self):
        with tempfile.TemporaryDirectory() as root:
            self._write_batch(root)
            phi, d, level = pdr.load_epochs(root)
            out = pdr.analyse_epochs(phi, d, level)
        self.assertEqual(out["n_epochs"], 900)
        self.assertEqual(out["n_classified"], 750)
        self.assertAlmostEqual(out["phi_d_pearson_residual_linear"], 0.0, places=10)
        self.assertIn("base_Phi_D", out["exponent_fit"])
        self.assertEqual(set(out["cv10_accuracy_pct"]),
                         {"multiplicative_base", "multiplicative_residual_log",
                          "additive_base", "additive_residual_linear", "phi_only",
                      "additive_phi_resid_on_D", "multiplicative_phi_resid_on_D", "d_only"})
        for acc in out["cv10_accuracy_pct"].values():
            self.assertGreaterEqual(acc, 0.0)
            self.assertLessEqual(acc, 100.0)


class TestFromAudit(unittest.TestCase):
    def test_runs_on_repo_outputs(self):
        out = pdr.from_audit(
            str(ROOT / "data/prototypes/results/sleep_edf_audit_faithful_recompute.json"),
            str(ROOT / "data/results/hirm_r_refit_results.json"),
        )
        self.assertEqual(out["n"], 94182)
        self.assertAlmostEqual(out["overall_phi_d_pearson"], 0.822, places=3)
        self.assertTrue(-1 < out["implied_within_stage_phi_d_pearson"] < 1)


if __name__ == "__main__":
    unittest.main()
