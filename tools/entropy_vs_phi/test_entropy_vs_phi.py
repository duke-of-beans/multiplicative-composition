import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import entropy_vs_phi as evp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def make_edf(signal, samples_per_record, fs=1):
    """Build a one-channel EDF byte string the reader can parse."""
    signal = np.asarray(signal, dtype=np.int16)
    nrec = int(math.ceil(len(signal) / samples_per_record))
    pad = nrec * samples_per_record - len(signal)
    signal = np.concatenate([signal, np.zeros(pad, dtype=np.int16)])
    records = signal.reshape(nrec, samples_per_record)

    def fld(text, width):
        return str(text).encode("ascii")[:width].ljust(width, b" ")

    def multi(values, width):
        return b"".join(fld(v, width) for v in values)

    dmin = int(signal.min())
    dmax = int(signal.max())
    if dmax == dmin:
        dmax = dmin + 1
    pmin, pmax = float(dmin), float(dmax)
    h = bytearray()
    h += fld("0", 8) + fld("X", 80) + fld("X", 80)
    h += fld("01.01.26", 8) + fld("00.00.00", 8)
    h += fld(256 * 2, 8) + fld("", 44)
    h += fld(nrec, 8) + fld(1, 8) + fld(1, 4)
    assert len(h) == 256
    h += multi(["EEG Fpz-Cz"], 16)
    h += multi([""], 80)
    h += multi([""], 8)
    h += multi([pmin], 8)
    h += multi([pmax], 8)
    h += multi([dmin], 8)
    h += multi([dmax], 8)
    h += multi([""], 80)
    h += multi([samples_per_record], 8)
    h += multi([""], 32)
    return bytes(h) + records.astype("<i2").tobytes()


class TestPermutationEntropy(unittest.TestCase):
    def test_monotone_signal_has_one_pattern(self):
        x = np.arange(500, dtype=float)
        for order in (3, 4, 5, 6):
            self.assertLess(evp.permutation_entropy(x, order=order), 1e-9)

    def test_white_noise_is_near_maximal(self):
        rng = np.random.default_rng(0)
        x = rng.standard_normal(20000)
        for order in (3, 4, 5, 6):
            h = evp.permutation_entropy(x, order=order)
            self.assertGreater(h, 0.93)
            self.assertLessEqual(h, 1.0)

    def test_delay_changes_patterns(self):
        rng = np.random.default_rng(1)
        x = rng.standard_normal(2000)
        a = evp.ordinal_patterns(x, order=4, tau=1)
        b = evp.ordinal_patterns(x, order=4, tau=2)
        n = min(len(a), len(b))
        self.assertFalse(np.array_equal(a[:n], b[:n]))

    def test_short_signal_is_nan(self):
        self.assertTrue(math.isnan(evp.permutation_entropy([1.0, 2.0], order=4)))


class TestRecurrenceDeterminism(unittest.TestCase):
    def test_periodic_signal_is_deterministic(self):
        t = np.linspace(0, 40 * np.pi, 600)
        det = evp.recurrence_determinism(np.sin(t))
        self.assertGreater(det, 0.8)

    def test_periodic_beats_noise(self):
        rng = np.random.default_rng(2)
        t = np.linspace(0, 40 * np.pi, 600)
        periodic = evp.recurrence_determinism(np.sin(t))
        noise = evp.recurrence_determinism(rng.standard_normal(600))
        self.assertGreater(periodic, noise)

    def test_constant_signal_is_one(self):
        self.assertGreater(evp.recurrence_determinism(np.ones(100)), 0.999)

    def test_short_signal_is_nan(self):
        self.assertTrue(math.isnan(evp.recurrence_determinism([1.0, 2.0])))


class TestStatistics(unittest.TestCase):
    def test_pearson_and_spearman(self):
        x = np.arange(100, dtype=float)
        y = 2 * x + 1
        self.assertAlmostEqual(evp.pearson(x, y), 1.0)
        self.assertAlmostEqual(evp.spearman(x, y), 1.0)
        self.assertAlmostEqual(evp.spearman(x, -y), -1.0)

    def test_cohens_d(self):
        a = np.array([2.0, 3.0, 4.0, 5.0])
        b = np.array([0.0, 1.0, 2.0, 3.0])
        self.assertGreater(evp.cohens_d(a, b), 0.0)
        self.assertLess(evp.cohens_d(b, a), 0.0)

    def test_auc(self):
        scores = np.array([0.1, 0.2, 0.8, 0.9])
        labels = np.array([False, False, True, True])
        self.assertAlmostEqual(evp.auc_score(scores, labels), 1.0)
        self.assertAlmostEqual(evp.auc_score(scores, ~labels), 0.0)

    def test_best_threshold_known_split(self):
        values = np.array([1.0, 2.0, 3.0, 4.0])
        labels = np.array([False, False, True, True])
        out = evp.best_threshold(values, labels)
        self.assertAlmostEqual(out["accuracy_pct"], 100.0)
        self.assertAlmostEqual(out["balanced_accuracy_pct"], 100.0)


class TestAnalyse(unittest.TestCase):
    def test_reports_correlations_and_effect(self):
        rng = np.random.default_rng(3)
        n = 600
        level = np.repeat([5, 4, 3, 2, 1, 0], n // 6)
        phi = 10 + level * 2.0 + 0.5 * rng.standard_normal(n)
        d = 0.4 + 0.03 * level + 0.01 * rng.standard_normal(n)
        value = 0.5 + 0.05 * level + 0.02 * rng.standard_normal(n)
        out = evp.analyse_metric(value, phi, d, level, "x")
        self.assertGreater(out["spearman_with_phi"], 0.7)
        self.assertGreater(out["auc_aware_vs_nonaware"], 0.5)
        self.assertGreater(out["cohens_d_aware_vs_nonaware"], 0.0)
        self.assertIn("W", out["mean_by_stage"])


class TestReportSummarise(unittest.TestCase):
    def test_threshold_flag(self):
        rng = np.random.default_rng(4)
        n = 402
        level = np.tile([5, 4, 3, 2, 1, 0], n // 6 + 1)[:n]
        phi = level + 0.1 * rng.standard_normal(n)
        d = level + 0.1 * rng.standard_normal(n)
        per_order = {
            3: phi * 1.0 + 0.01 * rng.standard_normal(n),
            4: 0.01 * rng.standard_normal(n),
        }
        rd = 0.5 * np.ones(n) + 0.01 * rng.standard_normal(n)
        out = evp.summarise(per_order, rd, phi, d, level, fail_threshold=0.8)
        names = [m["name"] for m in out["metrics"]]
        self.assertIn("permutation_entropy_order_3", names)
        self.assertIn("recurrence_determinism", names)
        self.assertIn("permutation_entropy_order_3",
                      out["metrics_tripping_threshold"])


class TestEdfReader(unittest.TestCase):
    def test_roundtrip(self):
        rng = np.random.default_rng(5)
        sig = rng.integers(-100, 100, 120)
        blob = make_edf(sig, samples_per_record=40)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "SC4001E0-PSG.edf"
            path.write_bytes(blob)
            out = evp.read_edf(path, {"EEG Fpz-Cz"})
        self.assertIn("EEG Fpz-Cz", out)
        self.assertEqual(len(out["EEG Fpz-Cz"]), 120)
        self.assertLess(np.max(np.abs(out["EEG Fpz-Cz"] - sig)), 1e-6)

    def test_process_recording_end_to_end(self):
        rng = np.random.default_rng(6)
        sig = np.round(100 * np.sin(np.linspace(0, 20 * np.pi, 90)) +
                       rng.standard_normal(90)).astype(np.int16)
        blob = make_edf(sig, samples_per_record=30)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            edf = td / "SC4001E0-PSG.edf"
            edf.write_bytes(blob)
            csv_path = td / "S000_R1.csv"
            with open(csv_path, "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["time", "stage", "Phi", "D_eff"])
                for k, stage in enumerate(["Sleep stage W", "Sleep stage 2",
                                           "Sleep stage 4"]):
                    w.writerow([k * 30, stage, 20.0 - k, 0.6 - 0.05 * k])
            job = (str(edf), str(csv_path), ("EEG Fpz-Cz",), [3, 4, 5, 6],
                   1.0, dict(dim=3, tau=1, eps_quantile=10.0, l_min=2,
                             theiler=1, max_samples=30), True, 0)
            out = evp._process_recording(job)
        self.assertIsNotNone(out)
        self.assertEqual(out["n_epochs"], 3)
        for order in (3, 4, 5, 6):
            self.assertEqual(len(out["per_order"][order]), 3)
        self.assertEqual(len(out["rd"]), 3)


class TestFromRepo(unittest.TestCase):
    def test_reports_order_four_on_real_audit(self):
        args = type("A", (), {
            "r_refit_json": "data/results/hirm_r_refit_results.json",
            "dimensions_json": "data/results/hirm_dimensions_full_summary.json",
            "fail_threshold": 0.8,
        })()
        out = evp.run_from_repo(args, repo_root=ROOT)
        self.assertEqual(out["mode"], "from_repo")
        s = out["sleep_edf_9_subject"]
        self.assertEqual(s["n_subjects"], 9)
        self.assertAlmostEqual(s["r_pe_spearman_with_phi"], 0.787, places=3)
        self.assertAlmostEqual(s["r_pe_spearman_with_d_eff"], 0.481, places=3)
        self.assertEqual(out["pe_orders_available"], [4])

    def test_demo_runs(self):
        args = type("A", (), {
            "orders": "3,4,5,6", "seed": 11, "demo_epochs": 5, "fs": 1.0,
            "rd_dim": 3, "rd_tau": 1, "rd_eps_quantile": 10.0, "rd_lmin": 2,
            "rd_theiler": 1, "rd_max_samples": 250, "fail_threshold": 0.8,
        })()
        out = evp.run_demo(args)
        self.assertEqual(out["mode"], "demo")
        self.assertEqual(len(out["result"]["metrics"]), 5)


if __name__ == "__main__":
    unittest.main()
