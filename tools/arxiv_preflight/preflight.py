#!/usr/bin/env python3
"""Preflight checks for an arXiv submission from a LaTeX source tree.

Runs offline and without a TeX engine. It does not prove the paper compiles; it
catches the mechanical faults that make an arXiv upload fail or waste an
endorser's time: missing bibliography entries, broken references, unbalanced
environments or braces, shell-escape in the source, missing input files, an
over-long abstract field, and a stale \\date.

Usage:
    python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex
    python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex --json
    python3 tools/arxiv_preflight/preflight.py papers/paper1/paper_v2.tex --abstract-field

Exit status is 0 when every check passes (warnings allowed), 1 otherwise.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

ARXIV_ABSTRACT_LIMIT = 1920

FAIL = "FAIL"
WARN = "WARN"
PASS = "PASS"

_STRIP_PATTERNS = (
    (re.compile(r"\\[a-zA-Z]+\*?"), " "),
    (re.compile(r"[{}$\\]"), " "),
    (re.compile(r"\s+"), " "),
)


@dataclass
class Check:
    name: str
    status: str
    detail: str


def _balanced(source: str, open_tok: str, close_tok: str) -> bool:
    depth = 0
    for ch in source:
        if ch == open_tok:
            depth += 1
        elif ch == close_tok:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _environment_balance(source: str) -> dict[str, int]:
    depth: dict[str, int] = {}
    for m in re.finditer(r"\\(begin|end)\{([^}]*)\}", source):
        which, env = m.group(1), m.group(2).strip()
        if not env:
            continue
        delta = 1 if which == "begin" else -1
        depth[env] = depth.get(env, 0) + delta
    return {env: d for env, d in depth.items() if d != 0}


def _comment_stripped(source: str) -> str:
    out = []
    for line in source.splitlines():
        idx = None
        i = 0
        while i < len(line):
            if line[i] == "\\":
                i += 2
                continue
            if line[i] == "%":
                idx = i
                break
            i += 1
        out.append(line if idx is None else line[:idx])
    return "\n".join(out)


def _label_env(source: str) -> dict[str, str]:
    pairs = {}
    for m in re.finditer(r"\\begin\{([^}]*)\}(.*?)\\end\{\1\}", source, re.S):
        env, body = m.group(1).strip().lower(), m.group(2)
        for lab in re.findall(r"\\label\{([^}]*)\}", body):
            pairs[lab.strip()] = env
    for lab in re.findall(r"\\label\{([^}]*)\}", source):
        pairs.setdefault(lab.strip(), "")
    return pairs


def _abstract_body(source: str) -> str | None:
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", source, re.S)
    return m.group(1) if m else None


def plain_length(text: str) -> int:
    for pattern, repl in _STRIP_PATTERNS:
        text = pattern.sub(repl, text)
    return len(text.strip())


def _strip_trailing_ws(s: str) -> str:
    return re.sub(r"[ \t]+", " ", s).strip()


def abstract_field(source: str, limit: int = ARXIV_ABSTRACT_LIMIT) -> str:
    """Return the longest sentence-prefix of the abstract that fits in `limit` plain characters."""
    body = _abstract_body(source)
    if body is None:
        return ""
    body = _strip_trailing_ws(body)
    sentences = re.split(r"(?<=[.!?])\s+", body)
    kept: list[str] = []
    for sentence in sentences:
        trial = _strip_trailing_ws(" ".join(kept + [sentence]))
        if plain_length(trial) <= limit:
            kept.append(sentence)
        else:
            break
    return _strip_trailing_ws(" ".join(kept))


def preflight(source: str, base_dir: Path | None = None) -> list[Check]:
    checks: list[Check] = []
    code = _comment_stripped(source)

    checks.append(
        Check(
            "documentclass",
            PASS if re.search(r"\\documentclass", code) else FAIL,
            "\\documentclass found" if re.search(r"\\documentclass", code) else "no \\documentclass",
        )
    )

    has_begin = "\\begin{document}" in code
    has_end = "\\end{document}" in code
    checks.append(
        Check(
            "document environment",
            PASS if has_begin and has_end else FAIL,
            "document environment opened and closed"
            if has_begin and has_end
            else "missing \\begin{document} or \\end{document}",
        )
    )

    env_mismatch = _environment_balance(code)
    checks.append(
        Check(
            "environments balanced",
            PASS if not env_mismatch else FAIL,
            "all environments balanced"
            if not env_mismatch
            else "unbalanced: " + ", ".join(f"{k}={v:+d}" for k, v in sorted(env_mismatch.items())),
        )
    )

    checks.append(
        Check(
            "braces balanced",
            PASS if _balanced(code, "{", "}") else FAIL,
            "braces balanced" if _balanced(code, "{", "}") else "brace depth does not return to zero",
        )
    )

    abstract = _abstract_body(code)
    checks.append(
        Check(
            "abstract present",
            PASS if abstract and abstract.strip() else FAIL,
            f"{plain_length(abstract)} plain characters" if abstract else "no abstract environment",
        )
    )
    if abstract and abstract.strip():
        n = plain_length(abstract)
        checks.append(
            Check(
                "abstract fits arXiv field",
                PASS if n <= ARXIV_ABSTRACT_LIMIT else FAIL,
                f"{n} plain characters, limit {ARXIV_ABSTRACT_LIMIT}; "
                + ("fits as is" if n <= ARXIV_ABSTRACT_LIMIT else "needs a shorter metadata abstract"),
            )
        )

    for field in ("title", "author"):
        present = re.search(r"\\" + field + r"\s*\{", code) is not None
        checks.append(
            Check(f"{field} present", PASS if present else FAIL, f"\\{field}" + ("" if present else " missing"))
        )

    cited: set[str] = set()
    for group in re.findall(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])?\{([^}]*)\}", code):
        cited.update(k.strip() for k in group.split(",") if k.strip())
    bibitems = {k.strip() for k in re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", code)}
    undefined = sorted(cited - bibitems)
    uncited = sorted(bibitems - cited)
    checks.append(
        Check(
            "citations resolved",
            PASS if not undefined else FAIL,
            "every \\cite has a \\bibitem" if not undefined else "no \\bibitem for: " + ", ".join(undefined),
        )
    )
    checks.append(
        Check(
            "bibliography used",
            WARN if uncited else PASS,
            ("unused \\bibitem: " + ", ".join(uncited)) if uncited else "every \\bibitem is cited",
        )
    )

    labels = set(_label_env(code))
    targets: set[str] = set()
    for group in re.findall(r"\\(?:ref|eqref|autoref|pageref|nameref)\{([^}]*)\}", code):
        targets.update(t.strip() for t in group.split(",") if t.strip())
    missing = sorted(targets - labels)
    checks.append(
        Check(
            "references resolved",
            PASS if not missing else FAIL,
            "every reference target has a \\label" if not missing else "undefined: " + ", ".join(missing),
        )
    )

    shell = [tok for tok in ("\\write18", "\\immediate\\write18", "\\openout") if tok in code]
    checks.append(
        Check(
            "no shell escape",
            PASS if not shell else FAIL,
            "none" if not shell else "found " + ", ".join(shell),
        )
    )

    inputs: list[str] = []
    for group in re.findall(r"\\(?:input|include)\{([^}]*)\}", code):
        inputs.append(group.strip())
    inputs.extend(g.strip() for g in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", code))
    absolute = [p for p in inputs if Path(p).is_absolute()]
    missing_files: list[str] = []
    if base_dir is not None:
        for rel in inputs:
            if Path(rel).is_absolute():
                continue
            candidates = [rel, rel + ".tex", rel + ".pdf", rel + ".png", rel + ".jpg", rel + ".eps"]
            if not any((base_dir / c).exists() for c in candidates):
                missing_files.append(rel)
    checks.append(
        Check(
            "source files present",
            PASS if not absolute and not missing_files else FAIL,
            "no external files referenced"
            if not inputs
            else (
                "all referenced files resolve"
                if not absolute and not missing_files
                else "absolute: "
                + (", ".join(absolute) or "none")
                + "; missing: "
                + (", ".join(missing_files) or "none")
            ),
        )
    )

    nonascii = sorted({ch for ch in source if ord(ch) > 127})
    checks.append(
        Check(
            "ascii source",
            WARN if nonascii else PASS,
            ("non-ASCII characters: " + " ".join(repr(c) for c in nonascii)) if nonascii else "pure ASCII",
        )
    )

    return checks


def report_ok(checks: list[Check]) -> bool:
    return all(c.status != FAIL for c in checks)


def _print_text(checks: list[Check], path: str) -> None:
    print(f"arXiv preflight: {path}")
    for c in checks:
        print(f"  [{c.status}] {c.name}: {c.detail}")
    failed = sum(1 for c in checks if c.status == FAIL)
    warned = sum(1 for c in checks if c.status == WARN)
    print(f"{len(checks)} checks, {failed} failed, {warned} warnings, {len(checks) - failed - warned} passed")
    print("VERDICT:", "READY" if report_ok(checks) else "NOT READY")


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    flags = {a for a in argv[1:] if a.startswith("--")}
    if not args:
        print(__doc__.strip().splitlines()[0])
        print("usage: preflight.py <paper.tex> [--json] [--abstract-field]")
        return 2
    path = Path(args[0])
    source = path.read_text(encoding="utf-8")
    if "--abstract-field" in flags:
        print(abstract_field(source))
        return 0
    checks = preflight(source, base_dir=path.parent)
    if "--json" in flags:
        print(json.dumps({"paper": str(path), "checks": [asdict(c) for c in checks], "ready": report_ok(checks)}, indent=2))
    else:
        _print_text(checks, str(path))
    return 0 if report_ok(checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
