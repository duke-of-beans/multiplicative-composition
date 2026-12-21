import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lending_club_audit as lca  # noqa: E402


def row(**kw):
    base = {
        "id": "x",
        "loan_status": "Fully Paid",
        "fico_range_low": "700",
        "fico_range_high": "710",
        "annual_inc": "60000",
        "installment": "500",
        "delinq_2yrs": "0",
        "pub_rec": "0",
        "pub_rec_bankruptcies": "0",
        "tax_liens": "0",
    }
    base.update(kw)
    return base


class TestParsing(unittest.TestCase):
    def test_parse_number_handles_commas_percent_and_blanks(self):
        self.assertEqual(lca.parse_number("60,000"), 60000.0)
        self.assertEqual(lca.parse_number("13.5%"), 0.135)
        self.assertIsNone(lca.parse_number(""))
        self.assertIsNone(lca.parse_number("n/a"))
        self.assertIsNone(lca.parse_number(None))
        self.assertEqual(lca.parse_number(4), 4.0)

    def test_fico_score_bounds_and_midpoint(self):
        self.assertEqual(lca.fico_score(300, 300), 0.0)
        self.assertEqual(lca.fico_score(850, 850), 1.0)
        self.assertAlmostEqual(lca.fico_score(575, 575), 0.5)
        self.assertEqual(lca.fico_score(900, 900), 1.0)
        self.assertIsNone(lca.fico_score(None, None))
        self.assertAlmostEqual(lca.fico_score(600, None), (600 - 300) / 550)

    def test_capacity_is_zero_without_income(self):
        self.assertEqual(lca.capacity_score(0.0, 500), 0.0)
        self.assertEqual(lca.capacity_score(None, 500), None)

    def test_capacity_rises_with_coverage(self):
        weak = lca.capacity_score(12000, 500)
        strong = lca.capacity_score(120000, 500)
        self.assertEqual(weak, 0.0)
        self.assertEqual(strong, 1.0)
        self.assertGreater(strong, weak)

    def test_capacity_full_when_no_payment(self):
        self.assertEqual(lca.capacity_score(1000, 0), 1.0)

    def test_clean_score_decays_with_adverse_marks(self):
        self.assertEqual(lca.clean_score(0, 0, 0, 0), 1.0)
        self.assertEqual(lca.clean_score(1, 0, 0, 0), 0.5)
        self.assertLess(lca.clean_score(2, 1, 0, 0), lca.clean_score(1, 0, 0, 0))

    def test_classify_status(self):
        self.assertEqual(lca.classify_status("Fully Paid"), 0)
        self.assertEqual(lca.classify_status("Charged Off"), 1)
        self.assertEqual(lca.classify_status("Default"), 1)
        self.assertEqual(lca.classify_status("Does not meet the credit policy. Status:Charged Off"), 1)
        self.assertEqual(lca.classify_status("Current"), None)
        self.assertEqual(lca.classify_status("Late (31-120 days)"), None)
        self.assertEqual(lca.classify_status("Late (31-120 days)", include_late=True), 1)
        self.assertEqual(lca.classify_status(""), None)


class TestScoring(unittest.TestCase):
    def test_score_row_canonical_columns(self):
        rec = lca.score_row(row(), lca.DEFAULT_COLUMNS)
        self.assertIsNotNone(rec)
        self.assertAlmostEqual(rec["parts"]["history"], (705 - 300) / 550)
        self.assertEqual(rec["parts"]["capacity"], 1.0)
        self.assertEqual(rec["parts"]["clean"], 1.0)
        self.assertAlmostEqual(rec["additive"], (rec["parts"]["history"] + 1.0 + 1.0) / 3)
        self.assertGreater(rec["multiplicative"], 0.0)

    def test_zero_pillar_collapses_multiplicative_not_additive(self):
        rec = lca.score_row(row(annual_inc="1200"), lca.DEFAULT_COLUMNS)
        self.assertEqual(rec["parts"]["capacity"], 0.0)
        self.assertEqual(rec["multiplicative"], 0.0)
        self.assertGreater(rec["additive"], 0.0)
        self.assertEqual(rec["weakest"], "capacity")

    def test_score_row_missing_fico_or_capacity_returns_none(self):
        self.assertIsNone(lca.score_row(row(fico_range_low="", fico_range_high=""), lca.DEFAULT_COLUMNS))
        self.assertIsNone(lca.score_row(row(annual_inc=""), lca.DEFAULT_COLUMNS))

    def test_column_mapping_is_used(self):
        columns = dict(lca.DEFAULT_COLUMNS)
        columns["annual_inc"] = "income"
        r = row()
        r["income"] = r.pop("annual_inc")
        rec = lca.score_row(r, columns)
        self.assertEqual(rec["parts"]["capacity"], 1.0)


class TestMetrics(unittest.TestCase):
    def test_rankdata_averages_ties(self):
        np.testing.assert_allclose(lca.rankdata(np.array([10.0, 20.0, 20.0, 40.0])),
                                   [1.0, 2.5, 2.5, 4.0])

    def test_auc_perfect_reversed_and_tied(self):
        self.assertEqual(lca.auc([0.1, 0.2, 0.9, 1.0], [0, 0, 1, 1]), 1.0)
        self.assertEqual(lca.auc([1.0, 0.9, 0.2, 0.1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(lca.auc([0.5, 0.5, 0.5, 0.5], [0, 0, 1, 1]), 0.5)
        self.assertIsNone(lca.auc([0.1, 0.2], [0, 0]))

    def test_multiplicative_wins_when_additive_ties(self):
        additive = np.array([0.5, 0.5, 0.5, 0.5])
        multiplicative = np.array([0.0, 0.0, 1.0, 1.0])
        labels = np.array([1, 1, 0, 0])
        out = lca.compare_models(additive, multiplicative, labels)
        self.assertEqual(out["auc_additive"], 0.5)
        self.assertEqual(out["auc_multiplicative"], 1.0)
        self.assertEqual(out["auc_difference_multiplicative_minus_additive"], 0.5)
        self.assertEqual(out["divergence"]["low"]["n"], 2)
        self.assertEqual(out["divergence"]["low"]["default_rate"], 1.0)
        self.assertEqual(out["within_additive_bands"]["pooled_default_rate_gap"], 1.0)

    def test_divergence_uses_at_or_below_median_so_zero_ties_are_kept(self):
        additive = np.arange(1, 11, dtype=float)
        multiplicative = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0], dtype=float)
        labels = np.array([0, 0, 0, 0, 0, 1, 1, 1, 1, 1])
        out = lca.compare_models(additive, multiplicative, labels)
        self.assertEqual(out["divergence"]["low"]["n"], 5)
        self.assertEqual(out["divergence"]["low"]["default_rate"], 1.0)


class TestPillarDiagnostics(unittest.TestCase):
    def test_correlations_and_drop_one_shape(self):
        raw = lca.synthetic_rows(n=90, seed=5)
        scored, _, _ = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        labels = [r["label"] for r in scored]
        out = lca.pillar_diagnostics(scored, labels)
        self.assertEqual(set(out["pillar_correlations"]),
                         {"history_capacity", "history_clean", "capacity_clean"})
        self.assertEqual(set(out["drop_one_pillar"]),
                         {"history", "capacity", "clean"})
        for values in out["drop_one_pillar"].values():
            self.assertIsNotNone(values["additive_auc"])
            self.assertIsNotNone(values["multiplicative_auc"])

    def test_inert_pillar_adds_nothing_when_it_is_a_copy(self):
        scored = [
            {"parts": {"history": h, "capacity": h, "clean": 1.0 - h}, "label": y}
            for h, y in [(0.1, 1), (0.2, 1), (0.8, 0), (0.9, 0)]
        ]
        labels = [r["label"] for r in scored]
        out = lca.pillar_diagnostics(scored, labels)
        self.assertEqual(out["pillar_correlations"]["history_capacity"], 1.0)
        drop_capacity = out["drop_one_pillar"]["capacity"]
        drop_clean = out["drop_one_pillar"]["clean"]
        self.assertEqual(drop_capacity["additive_auc"], drop_clean["additive_auc"])

    def test_bootstrap_is_deterministic_and_reports_ci(self):
        raw = lca.synthetic_rows(n=90, seed=6)
        scored, _, _ = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        additive = np.array([r["additive"] for r in scored])
        multiplicative = np.array([r["multiplicative"] for r in scored])
        labels = np.array([r["label"] for r in scored])
        a = lca.bootstrap_auc_difference(additive, multiplicative, labels, n_boot=50, seed=7)
        b = lca.bootstrap_auc_difference(additive, multiplicative, labels, n_boot=50, seed=7)
        self.assertEqual(a, b)
        self.assertEqual(a["n_boot"], 50)
        self.assertLessEqual(a["ci95"][0], a["ci95"][1])
        self.assertTrue(0.0 <= a["p_one_sided_multiplicative_not_better"] <= 1.0)

    def test_bootstrap_zero_resamples_is_skipped(self):
        out = lca.bootstrap_auc_difference([0.1, 0.2], [0.1, 0.3], [0, 1], n_boot=0)
        self.assertEqual(out["n_boot"], 0)

    def test_summarize_includes_diagnostics_even_without_bootstrap(self):
        raw = lca.synthetic_rows(n=60, seed=8)
        scored, seen, excluded = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        out = lca.summarize(scored, seen, excluded)
        self.assertIn("pillar_correlations", out["pillar_diagnostics"])
        self.assertEqual(out["bootstrap_auc_difference"]["n_boot"], 0)
        self.assertIn("Pillar independence", lca.to_markdown(out))


class TestPipeline(unittest.TestCase):
    def test_build_rows_counts_exclusions(self):
        raw = [
            row(),
            row(fico_range_low="", fico_range_high=""),
            row(annual_inc=""),
            row(loan_status="Current"),
        ]
        scored, seen, excluded = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        self.assertEqual(seen, 4)
        self.assertEqual(len(scored), 1)
        self.assertEqual(excluded["missing_fico"], 1)
        self.assertEqual(excluded["missing_capacity"], 1)
        self.assertEqual(excluded["unresolved_status"], 1)

    def test_summarize_on_synthetic_groups_finds_hidden_zeros(self):
        raw = lca.synthetic_rows(n=90, seed=1)
        scored, seen, excluded = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        out = lca.summarize(scored, seen, excluded)
        self.assertGreater(out["n"], 0)
        self.assertIsNotNone(out["model_comparison"]["auc_additive"])
        self.assertIsNotNone(out["model_comparison"]["auc_multiplicative"])
        self.assertGreater(out["hidden_zeros"]["with_hidden_zero"], 0)
        self.assertGreater(out["hidden_zeros"]["default_rate_with_hidden_zero"],
                           out["hidden_zeros"]["default_rate_top_half_without_hidden_zero"])

    def test_end_to_end_csv_and_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "loan.csv"
            rows = lca.synthetic_rows(n=60, seed=2)
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            out_base = Path(d) / "report"
            with redirect_stdout(io.StringIO()):
                rc = lca.main([str(csv_path), "--out", str(out_base)])
            self.assertEqual(rc, 0)
            with open(str(out_base) + ".json") as f:
                result = json.load(f)
            self.assertEqual(result["source"], str(csv_path))
            self.assertGreater(result["n"], 0)
            self.assertTrue(Path(str(out_base) + ".md").exists())

    def test_load_rows_respects_max_rows(self):
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "loan.csv"
            rows = lca.synthetic_rows(n=10, seed=3)
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            self.assertEqual(len(list(lca.load_rows(csv_path, max_rows=4))), 4)

    def test_markdown_report_has_sections(self):
        raw = lca.synthetic_rows(n=30, seed=4)
        scored, seen, excluded = lca.build_rows(raw, lca.DEFAULT_COLUMNS)
        md = lca.to_markdown(lca.summarize(scored, seen, excluded))
        for heading in ("Additive vs multiplicative", "Divergence", "Hidden zeros", "Within-band"):
            self.assertIn(heading, md)


if __name__ == "__main__":
    unittest.main()
