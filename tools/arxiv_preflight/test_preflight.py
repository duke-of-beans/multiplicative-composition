#!/usr/bin/env python3
"""Tests for tools/arxiv_preflight/preflight.py. Run: python3 -m unittest discover tools/arxiv_preflight"""

import unittest
from pathlib import Path

from preflight import FAIL, PASS, WARN, abstract_field, plain_length, preflight, report_ok

PAPER = Path(__file__).resolve().parents[2] / "papers" / "paper1" / "paper_v2.tex"


def good_source(abstract="We prove one thing about composition.", body="", bib=True):
    bib_block = (
        "\\begin{thebibliography}{9}\n\\bibitem{a} A (2020). \\cite{a}\n\\end{thebibliography}\n"
        if bib
        else ""
    )
    return (
        "\\documentclass{article}\n"
        "\\title{T}\n\\author{D}\n"
        "\\begin{document}\n"
        f"\\begin{{abstract}}{abstract}\\end{{abstract}}\n"
        "See \\cite{a} and \\ref{sec:one}.\n"
        "\\section{One}\\label{sec:one}\n"
        f"{body}\n"
        f"{bib_block}"
        "\\end{document}\n"
    )


def status(checks, name):
    for c in checks:
        if c.name == name:
            return c.status, c.detail
    raise AssertionError(f"no check named {name}")


class TestPreflight(unittest.TestCase):
    def test_clean_source_is_ready(self):
        checks = preflight(good_source())
        self.assertTrue(report_ok(checks))
        self.assertEqual(status(checks, "citations resolved")[0], PASS)
        self.assertEqual(status(checks, "references resolved")[0], PASS)

    def test_missing_bibitem_fails(self):
        src = good_source(bib=False)
        checks = preflight(src)
        self.assertEqual(status(checks, "citations resolved")[0], FAIL)
        self.assertFalse(report_ok(checks))

    def test_undefined_reference_fails(self):
        src = good_source().replace("\\ref{sec:one}", "\\ref{sec:two}")
        checks = preflight(src)
        self.assertEqual(status(checks, "references resolved")[0], FAIL)

    def test_unbalanced_environment_fails(self):
        src = good_source().replace("\\end{document}", "\\begin{itemize}\n\\end{document}")
        checks = preflight(src)
        self.assertEqual(status(checks, "environments balanced")[0], FAIL)

    def test_unbalanced_braces_fail(self):
        src = good_source(body="\\textbf{open")
        checks = preflight(src)
        self.assertEqual(status(checks, "braces balanced")[0], FAIL)

    def test_shell_escape_fails(self):
        src = good_source(body="\\immediate\\write18{rm -rf /}")
        checks = preflight(src)
        self.assertEqual(status(checks, "no shell escape")[0], FAIL)

    def test_missing_abstract_fails(self):
        src = "\\documentclass{article}\n\\title{T}\\author{D}\n\\begin{document}x\\end{document}\n"
        checks = preflight(src)
        self.assertEqual(status(checks, "abstract present")[0], FAIL)

    def test_long_abstract_fails(self):
        long_abstract = " ".join(["Sentence about composition and units."] * 60)
        checks = preflight(good_source(abstract=long_abstract))
        name, detail = status(checks, "abstract fits arXiv field")
        self.assertEqual(name, FAIL)
        self.assertIn("limit 1920", detail)

    def test_abstract_field_trims_on_sentence_boundary(self):
        long_abstract = " ".join(["A short sentence here."] * 200)
        src = good_source(abstract=long_abstract)
        field = abstract_field(src)
        self.assertLessEqual(plain_length(field), 1920)
        self.assertTrue(field.endswith("."))
        self.assertTrue(long_abstract.startswith(field))

    def test_missing_graphic_fails_when_base_dir_given(self):
        src = good_source(body="\\includegraphics{figures/nope.pdf}")
        checks = preflight(src, base_dir=Path(__file__).resolve().parent)
        self.assertEqual(status(checks, "source files present")[0], FAIL)
        self.assertIn("nope.pdf", status(checks, "source files present")[1])

    def test_absolute_path_fails(self):
        src = good_source(body="\\input{/home/someone/secret.tex}")
        checks = preflight(src)
        self.assertEqual(status(checks, "source files present")[0], FAIL)

    def test_uncited_bibitem_is_a_warning(self):
        src = good_source().replace(
            "\\end{thebibliography}",
            "\\bibitem{b} B (2021).\n\\end{thebibliography}",
        )
        checks = preflight(src)
        self.assertEqual(status(checks, "bibliography used")[0], WARN)
        self.assertTrue(report_ok(checks))

    def test_nonascii_is_a_warning_only(self):
        checks = preflight(good_source(body="na\u00efve"))
        self.assertEqual(status(checks, "ascii source")[0], WARN)
        self.assertTrue(report_ok(checks))

    def test_comments_do_not_count(self):
        src = good_source(body="% \\cite{ghost}\n% \\ref{ghost}\n% \\write18{x}")
        checks = preflight(src)
        self.assertEqual(status(checks, "citations resolved")[0], PASS)
        self.assertEqual(status(checks, "references resolved")[0], PASS)
        self.assertEqual(status(checks, "no shell escape")[0], PASS)


@unittest.skipUnless(PAPER.exists(), f"paper not found at {PAPER}")
class TestRealPaper(unittest.TestCase):
    def test_paper1_hard_checks(self):
        source = PAPER.read_text(encoding="utf-8")
        checks = preflight(source, base_dir=PAPER.parent)
        failures = sorted(c.name for c in checks if c.status == FAIL)
        self.assertEqual(
            failures,
            ["abstract fits arXiv field"],
            f"paper_v2.tex preflight failures beyond the known abstract-length gap: {failures}",
        )
        field = abstract_field(source)
        self.assertLessEqual(plain_length(field), 1920)
        self.assertGreater(plain_length(field), 500)
        self.assertTrue(field.endswith("."))


if __name__ == "__main__":
    unittest.main()
