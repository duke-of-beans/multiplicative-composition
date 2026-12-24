"""
Planted-form check for additive_audit: generate data with a KNOWN combining form
(additive, multiplicative, CES) plus noise, run audit() on the parts, and ask which
of audit's two scores (additive vs multiplicative) tracks the outcome better.

Usage: python planted_form_check.py [--reps 200] [--out report.json]
Needs numpy + pandas (same as additive_audit).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from additive_audit import audit  # noqa: E402

PARTS = ["a", "b", "c"]


def planted(form, n, noise, rng, rho=-2.0):
    X = rng.uniform(0.05, 1.0, (n, 3))
    if form == "additive":
        y = X.mean(1)
    elif form == "multiplicative":
        y = np.exp(np.log(X).mean(1))
    elif form == "ces":  # rho=-2: parts are strong complements, between geometric and min
        y = np.mean(X ** rho, axis=1) ** (1 / rho)
    else:
        raise ValueError(form)
    y = y + rng.normal(0, noise * y.std(), n)
    return pd.DataFrame(X, columns=PARTS).assign(y=y)


def pick(df):
    """Audit's two scores; the one more correlated with the outcome is the picked form."""
    _, d = audit(df, PARTS)
    ca = np.corrcoef(d.additive, d.y)[0, 1]
    cm = np.corrcoef(d.multiplicative, d.y)[0, 1]
    return "additive" if ca >= cm else "multiplicative"


def run(sizes=(30, 100, 300, 1000), noises=(0.25, 0.5, 1.0), reps=200, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for form in ("additive", "multiplicative", "ces"):
        for n in sizes:
            for noise in noises:
                picks = [pick(planted(form, n, noise, rng)) for _ in range(reps)]
                rows.append(dict(form=form, n=n, noise=noise, reps=reps,
                                 share_picks_multiplicative=float(np.mean([p == "multiplicative" for p in picks]))))
    return rows


def to_markdown(rows):
    out = ["| true form | n | noise | share picking multiplicative |", "|---|---|---|---|"]
    out += [f"| {r['form']} | {r['n']} | {r['noise']} | {r['share_picks_multiplicative']:.2f} |" for r in rows]
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--out", default="planted_form_report.json")
    a = ap.parse_args()
    res = run(reps=a.reps)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(to_markdown(res))
