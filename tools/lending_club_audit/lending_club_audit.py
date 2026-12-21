"""
lending_club_audit -- does a multiplicative credit score predict default better than an additive one?

Paper 4 (The Additive Audit) prediction in the credit domain: three credit pillars
-- repayment history, capacity to pay, clean record -- cannot stand in for each
other. An additive score lets two strong pillars carry a zero on the third; a
geometric score collapses when any pillar is zero. The zero-income borrower with a
long clean file is the canonical case: additive says "prime", multiplicative says
"insolvent".

This tool reads the public Lending Club loan-level CSV (or a CSV with the same
canonical columns) and reports:

  1. AUC of the additive score vs the multiplicative score for the default outcome.
  2. The divergence zone: loans in the top half by additive score but the bottom
     half by multiplicative score, and their default rate against their additive
     peers.
  3. Hidden zeros: top-half-by-additive loans with a pillar at or below a threshold.
  4. Within-band test: inside each additive-score decile, does the lower-
     multiplicative half default more? This holds the additive score fixed.

Dimensions are fixed monotone maps with constants set in advance (see
research/LENDING_CLUB_CREDIT_PREREG.md), so nothing is fitted on the outcome and
no data-dependent scaling leaks across loans.

Usage:
  python3 lending_club_audit.py loan.csv [--out audit] [--columns-file map.json]
        [--include-late] [--max-rows N] [--zero 0.05] [--demo]

Only the Python standard library and numpy are required.
"""
import argparse
import csv
import json
import sys

import numpy as np

DEFAULT_COLUMNS = {
    "id": "id",
    "loan_status": "loan_status",
    "fico_low": "fico_range_low",
    "fico_high": "fico_range_high",
    "annual_inc": "annual_inc",
    "installment": "installment",
    "delinq_2yrs": "delinq_2yrs",
    "pub_rec": "pub_rec",
    "pub_rec_bankruptcies": "pub_rec_bankruptcies",
    "tax_liens": "tax_liens",
}

FICO_FLOOR = 300.0
FICO_CEIL = 850.0
COVERAGE_ZERO = 2.0
COVERAGE_ONE = 10.0


def clip01(x):
    return float(min(1.0, max(0.0, x)))


def parse_number(value, percent=False):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    if not s or s.lower() in ("n/a", "na", "null", "none", "nan", "--"):
        return None
    if s.endswith("%"):
        s = s[:-1].strip()
        percent = True
    try:
        x = float(s)
    except ValueError:
        return None
    return x / 100.0 if percent else x


def fico_score(low, high):
    vals = [v for v in (low, high) if v is not None]
    if not vals:
        return None
    mid = sum(vals) / len(vals)
    return clip01((mid - FICO_FLOOR) / (FICO_CEIL - FICO_FLOOR))


def capacity_score(annual_inc, installment):
    if annual_inc is None or installment is None:
        return None
    if installment <= 0:
        return 1.0
    monthly_income = max(annual_inc, 0.0) / 12.0
    coverage = monthly_income / installment
    return clip01((coverage - COVERAGE_ZERO) / (COVERAGE_ONE - COVERAGE_ZERO))


def clean_score(delinq_2yrs, pub_rec, bankruptcies, tax_liens):
    marks = 0.0
    for v in (delinq_2yrs, pub_rec, bankruptcies, tax_liens):
        if v is not None and v > 0:
            marks += v
    return 1.0 / (1.0 + marks)


def score_row(row, columns):
    get = lambda key: row.get(columns.get(key, key))
    lo = parse_number(get("fico_low"))
    hi = parse_number(get("fico_high"))
    history = fico_score(lo, hi)
    capacity = capacity_score(parse_number(get("annual_inc")),
                              parse_number(get("installment")))
    if history is None or capacity is None:
        return None
    clean = clean_score(parse_number(get("delinq_2yrs"), percent=False),
                        parse_number(get("pub_rec")),
                        parse_number(get("pub_rec_bankruptcies")),
                        parse_number(get("tax_liens")))
    parts = {"history": history, "capacity": capacity, "clean": clean}
    values = np.array([history, capacity, clean], dtype=float)
    additive = float(values.mean())
    multiplicative = 0.0 if values.min() <= 0.0 else float(np.exp(np.log(values).mean()))
    return {
        "parts": parts,
        "weakest": min(parts, key=parts.get),
        "weakest_value": float(values.min()),
        "additive": additive,
        "multiplicative": multiplicative,
    }


def classify_status(status, include_late=False):
    s = (status or "").strip().lower()
    if not s:
        return None
    if "charged off" in s or "default" in s:
        return 1
    if include_late and ("late (" in s or "grace period" in s):
        return 1
    if "fully paid" in s:
        return 0
    return None


def rankdata(a):
    a = np.asarray(a, dtype=float)
    n = len(a)
    order = np.argsort(a, kind="mergesort")
    ranks = np.empty(n, dtype=float)
    ranks[order] = np.arange(1, n + 1, dtype=float)
    sorted_a = a[order]
    i = 0
    while i < n:
        j = i + 1
        while j < n and sorted_a[j] == sorted_a[i]:
            j += 1
        if j - i > 1:
            ranks[order[i:j]] = (i + 1 + j) / 2.0
        i = j
    return ranks


def auc(score, label):
    """AUC where a higher score means a higher chance of label == 1."""
    score = np.asarray(score, dtype=float)
    label = np.asarray(label, dtype=int)
    n_pos = int(label.sum())
    n_neg = int(len(label) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    r = rankdata(score)
    return float((r[label == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def rate(labels):
    return float(np.mean(labels)) if len(labels) else None


def _round(x, digits=4):
    return None if x is None else round(float(x), digits)


def compare_models(additive, multiplicative, labels, zero=0.05, bands=10):
    additive = np.asarray(additive, dtype=float)
    multiplicative = np.asarray(multiplicative, dtype=float)
    y = np.asarray(labels, dtype=int)
    n = len(y)
    if n == 0:
        return {"n": 0}

    auc_add = auc(-additive, y)
    auc_mult = auc(-multiplicative, y)
    corr = None
    if len(additive) > 1 and additive.std() > 0 and multiplicative.std() > 0:
        corr = round(float(np.corrcoef(additive, multiplicative)[0, 1]), 4)

    med_add = float(np.median(additive))
    med_mult = float(np.median(multiplicative))
    top_add = additive >= med_add

    div = {
        "top_additive_bottom_multiplicative": {
            "n": int((top_add & (multiplicative <= med_mult)).sum()),
            "default_rate": _round(rate(y[top_add & (multiplicative <= med_mult)])),
        },
        "top_additive_top_multiplicative": {
            "n": int((top_add & (multiplicative > med_mult)).sum()),
            "default_rate": _round(rate(y[top_add & (multiplicative > med_mult)])),
        },
    }

    edges = np.quantile(additive, np.linspace(0.0, 1.0, bands + 1))
    band_rows = []
    gaps = []
    weights = []
    for b in range(bands):
        lo = edges[b]
        hi = edges[b + 1]
        if b == bands - 1:
            sel = (additive >= lo) & (additive <= hi)
        else:
            sel = (additive >= lo) & (additive < hi)
        if not sel.any():
            continue
        m_med = float(np.median(multiplicative[sel]))
        low = sel & (multiplicative <= m_med)
        high = sel & (multiplicative > m_med)
        row = {
            "band": b + 1,
            "additive_range": [round(float(lo), 4), round(float(hi), 4)],
            "n": int(sel.sum()),
            "default_rate_low_multiplicative": _round(rate(y[low])),
            "default_rate_high_multiplicative": _round(rate(y[high])),
            "n_low": int(low.sum()),
            "n_high": int(high.sum()),
        }
        rows_present = [r for r in (row["default_rate_low_multiplicative"],
                                    row["default_rate_high_multiplicative"]) if r is not None]
        if len(rows_present) == 2:
            gap = rows_present[0] - rows_present[1]
            row["gap"] = round(gap, 4)
            gaps.append(gap)
            weights.append(row["n"])
        band_rows.append(row)

    pooled_gap = None
    if gaps:
        pooled_gap = float(np.average(gaps, weights=weights))

    return {
        "n": int(n),
        "default_rate": round(rate(y) or 0.0, 4),
        "auc_additive": round(auc_add, 4) if auc_add is not None else None,
        "auc_multiplicative": round(auc_mult, 4) if auc_mult is not None else None,
        "auc_difference_multiplicative_minus_additive": (
            round(auc_mult - auc_add, 4) if auc_add is not None and auc_mult is not None else None),
        "correlation_additive_multiplicative": corr,
        "divergence": {
            "low": div["top_additive_bottom_multiplicative"],
            "high": div["top_additive_top_multiplicative"],
        },
        "within_additive_bands": {
            "bands": band_rows,
            "pooled_default_rate_gap": round(pooled_gap, 4) if pooled_gap is not None else None,
            "reading": ("within the same additive score, the lower-multiplicative half defaults more"
                        if pooled_gap is not None and pooled_gap > 0 else
                        "no within-band penalty for a low multiplicative score"),
        },
    }


PILLARS = ("history", "capacity", "clean")


def pillar_diagnostics(scored, labels):
    """Collinearity and drop-one tests.

    The HIRM audit (2026-12-18) found that its R dimension was inert because it
    was nearly collinear with Phi (r = 0.822). This applies the same check to the
    three credit pillars before any result is trusted: pairwise correlations, and
    the AUC of each two-pillar score, so a pillar that adds nothing is visible.
    """
    y = np.asarray(labels, dtype=int)
    parts = {name: np.array([r["parts"][name] for r in scored]) for name in PILLARS}
    corr = np.corrcoef(np.vstack([parts[n] for n in PILLARS]))
    correlations = {}
    for i, a in enumerate(PILLARS):
        for j, b in enumerate(PILLARS):
            if j > i:
                correlations[f"{a}_{b}"] = round(float(corr[i, j]), 4) if not np.isnan(corr[i, j]) else None
    drop_one = {}
    for drop in PILLARS:
        keep = [n for n in PILLARS if n != drop]
        add = np.mean(np.vstack([parts[n] for n in keep]), axis=0)
        stack = np.vstack([parts[n] for n in keep])
        mult = np.where(stack.min(axis=0) <= 0.0, 0.0,
                        np.exp(np.mean(np.log(np.clip(stack, 1e-300, None)), axis=0)))
        drop_one[drop] = {
            "additive_auc": _round(auc(-add, y)),
            "multiplicative_auc": _round(auc(-mult, y)),
        }
    return {
        "pillar_correlations": correlations,
        "drop_one_pillar": drop_one,
        "reading": ("a pillar whose two-pillar AUCs match the full-model AUC adds little"
                    if any(v["additive_auc"] is not None for v in drop_one.values())
                    else "no scored loans"),
    }


def bootstrap_auc_difference(additive, multiplicative, labels, n_boot=1000, seed=0):
    """Percentile bootstrap for AUC(multiplicative) - AUC(additive).

    Pre-registered direction is multiplicative better, so the one-sided p is the
    share of resamples with a difference at or below zero. Resamples that end up
    with a single class are skipped.
    """
    additive = np.asarray(additive, dtype=float)
    multiplicative = np.asarray(multiplicative, dtype=float)
    y = np.asarray(labels, dtype=int)
    n = len(y)
    if n == 0 or n_boot <= 0:
        return {"n_boot": 0}
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        yy = y[idx]
        if yy.min() == yy.max():
            continue
        a = auc(-additive[idx], yy)
        m = auc(-multiplicative[idx], yy)
        if a is None or m is None:
            continue
        diffs.append(m - a)
    if not diffs:
        return {"n_boot": 0}
    diffs = np.asarray(diffs)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    below = float(np.mean(diffs <= 0.0))
    return {
        "n_boot": int(len(diffs)),
        "n_boot_requested": int(n_boot),
        "seed": int(seed),
        "mean_difference": _round(float(diffs.mean())),
        "ci95": [_round(float(lo)), _round(float(hi))],
        "excludes_zero": bool(lo > 0.0 or hi < 0.0),
        "p_one_sided_multiplicative_not_better": _round(below),
    }


def build_rows(raw_rows, columns, include_late=False):
    scored = []
    seen = 0
    excluded = {"missing_fico": 0, "missing_capacity": 0, "unresolved_status": 0}
    for row in raw_rows:
        seen += 1
        get = lambda key: row.get(columns.get(key, key))
        lo = parse_number(get("fico_low"))
        hi = parse_number(get("fico_high"))
        if lo is None and hi is None:
            excluded["missing_fico"] += 1
            continue
        if parse_number(get("annual_inc")) is None or parse_number(get("installment")) is None:
            excluded["missing_capacity"] += 1
            continue
        label = classify_status(get("loan_status"), include_late=include_late)
        if label is None:
            excluded["unresolved_status"] += 1
            continue
        rec = score_row(row, columns)
        if rec is None:
            excluded["missing_capacity"] += 1
            continue
        rec["label"] = label
        rec["id"] = get("id")
        scored.append(rec)
    return scored, seen, excluded


def summarize(scored, seen, excluded, zero=0.05, bands=10, bootstrap=0, seed=0):
    if not scored:
        return {"rows_read": seen, "excluded": excluded, "n": 0}
    additive = np.array([r["additive"] for r in scored])
    multiplicative = np.array([r["multiplicative"] for r in scored])
    labels = np.array([r["label"] for r in scored], dtype=int)
    weakest_values = np.array([r["weakest_value"] for r in scored])
    weakest_names = [r["weakest"] for r in scored]

    result = {
        "rows_read": int(seen),
        "excluded": excluded,
        "n": int(len(scored)),
        "default_rate": round(float(labels.mean()), 4),
        "model_comparison": compare_models(additive, multiplicative, labels, zero=zero, bands=bands),
        "pillar_diagnostics": pillar_diagnostics(scored, labels),
        "bootstrap_auc_difference": bootstrap_auc_difference(
            additive, multiplicative, labels, n_boot=bootstrap, seed=seed),
    }
    med_add = float(np.median(additive))
    top = additive >= med_add
    hidden = top & (weakest_values <= zero)
    peers = top & (weakest_values > zero)
    counts = {}
    for name, val, is_hidden in zip(weakest_names, weakest_values, hidden):
        if is_hidden and val <= zero:
            counts[name] = counts.get(name, 0) + 1
    result["hidden_zeros"] = {
        "rule": f"top half by additive score, with a pillar <= {zero}",
        "threshold": zero,
        "rows_in_top_half": int(top.sum()),
        "with_hidden_zero": int(hidden.sum()),
        "share_of_top_half": round(float(hidden.sum()) / max(int(top.sum()), 1), 4),
        "default_rate_with_hidden_zero": _round(rate(labels[hidden])),
        "default_rate_top_half_without_hidden_zero": _round(rate(labels[peers])),
        "by_weakest_pillar": counts,
    }
    return result


def _pct(x):
    return "n/a" if x is None else f"{x:.1%}"


def to_markdown(result):
    if not result.get("n"):
        return "# Lending Club credit audit\n\nNo scored loans.\n"
    m = result["model_comparison"]
    h = result["hidden_zeros"]
    d = m["divergence"]
    w = m["within_additive_bands"]
    lines = [
        "# Lending Club credit audit",
        "",
        f"Loans scored: {result['n']} of {result['rows_read']} read. "
        f"Default rate: {_pct(result['default_rate'])}.",
        "",
        "## Additive vs multiplicative",
        "",
        "| Model | AUC |",
        "|---|---|",
        f"| additive (mean of pillars) | {m['auc_additive']} |",
        f"| multiplicative (geometric mean) | {m['auc_multiplicative']} |",
        "",
        f"AUC difference (multiplicative - additive): **{m['auc_difference_multiplicative_minus_additive']}**. "
        f"Correlation of the two scores: {m['correlation_additive_multiplicative']}.",
    ]
    b = result.get("bootstrap_auc_difference") or {}
    if b.get("n_boot"):
        lines += [
            "",
            f"Bootstrap ({b['n_boot']} resamples, seed {b['seed']}): "
            f"95% CI for the AUC difference {b['ci95']}, "
            f"one-sided p (multiplicative not better) {b['p_one_sided_multiplicative_not_better']}. "
            f"{'Excludes zero.' if b['excludes_zero'] else 'Includes zero.'}",
        ]
    p = result.get("pillar_diagnostics") or {}
    if p.get("pillar_correlations"):
        lines += [
            "",
            "## Pillar independence",
            "",
            "| Pair | Correlation |",
            "|---|---|",
        ]
        for name, value in p["pillar_correlations"].items():
            lines.append(f"| {name} | {value} |")
        lines += [
            "",
            "Drop-one AUC (two-pillar score, additive / multiplicative):",
            "",
            "| Dropped pillar | Additive AUC | Multiplicative AUC |",
            "|---|---|---|",
        ]
        for name, values in p["drop_one_pillar"].items():
            lines.append(f"| {name} | {values['additive_auc']} | {values['multiplicative_auc']} |")
    lines += [
        "",
        "## Divergence at the same additive level",
        "",
        f"Top half by additive and bottom half by multiplicative: {d['low']['n']} loans, "
        f"default rate {_pct(d['low']['default_rate'])}. "
        f"Top half on both: {d['high']['n']} loans, "
        f"default rate {_pct(d['high']['default_rate'])}.",
        "",
        "## Hidden zeros",
        "",
        f"{h['with_hidden_zero']} of {h['rows_in_top_half']} top-half loans "
        f"({h['share_of_top_half']:.1%}) have a pillar at or below {h['threshold']}. "
        f"Default rate {_pct(h['default_rate_with_hidden_zero'])} vs "
        f"{_pct(h['default_rate_top_half_without_hidden_zero'])} for top-half "
        f"loans without one.",
        "",
        "## Within-band test",
        "",
        f"Pooled default-rate gap (low-multiplicative half minus high-multiplicative half, "
        f"holding the additive score inside deciles): {w['pooled_default_rate_gap']}. "
        f"{w['reading'].capitalize()}.",
        "",
    ]
    return "\n".join(lines)


def synthetic_rows(n=400, seed=0):
    """Three groups for the demo: thin-file mid scores, strong-file low-income
    hidden zeros, and prime loans. The middle group is the case the audit is for."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        group = i % 3
        if group == 1:
            fico = float(rng.integers(780, 821))
            annual_inc = float(rng.integers(1200, 4000))
            installment = float(rng.integers(300, 500))
            marks = 0
            default = 1 if rng.random() < 0.70 else 0
        elif group == 2:
            fico = float(rng.integers(740, 801))
            annual_inc = float(rng.integers(60000, 100000))
            installment = float(rng.integers(400, 700))
            marks = 0
            default = 1 if rng.random() < 0.03 else 0
        else:
            fico = float(rng.integers(600, 700))
            annual_inc = float(rng.integers(15000, 40000))
            installment = float(rng.integers(600, 1000))
            marks = int(rng.integers(0, 3))
            default = 1 if rng.random() < 0.20 else 0
        rows.append({
            "id": str(i),
            "loan_status": "Charged Off" if default else "Fully Paid",
            "fico_range_low": str(fico - 5),
            "fico_range_high": str(fico + 5),
            "annual_inc": str(annual_inc),
            "installment": str(installment),
            "delinq_2yrs": str(marks),
            "pub_rec": "0",
            "pub_rec_bankruptcies": "0",
            "tax_liens": "0",
        })
    return rows


def load_rows(path, max_rows=None):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if max_rows is not None and i >= max_rows:
                break
            yield row


def main(argv=None):
    ap = argparse.ArgumentParser(description="Additive vs multiplicative credit score audit.")
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--out", default="lending_club_audit")
    ap.add_argument("--columns-file")
    ap.add_argument("--include-late", action="store_true")
    ap.add_argument("--max-rows", type=int)
    ap.add_argument("--zero", type=float, default=0.05)
    ap.add_argument("--bands", type=int, default=10)
    ap.add_argument("--bootstrap", type=int, default=0,
                    help="bootstrap resamples for the AUC difference (0 = skip)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(argv)

    columns = dict(DEFAULT_COLUMNS)
    if a.columns_file:
        with open(a.columns_file) as f:
            columns.update(json.load(f))

    if a.demo:
        raw = synthetic_rows()
        seen = len(raw)
        scored, seen, excluded = build_rows(raw, columns, a.include_late)
        result = summarize(scored, seen, excluded, zero=a.zero, bands=a.bands,
                           bootstrap=a.bootstrap, seed=a.seed)
        result["source"] = "synthetic demo"
        result["columns"] = columns
        print(json.dumps(result, indent=1, default=str))
        print()
        print(to_markdown(result))
        return 0

    if not a.csv:
        ap.error("csv is required unless --demo is given")

    raw = load_rows(a.csv, max_rows=a.max_rows)
    scored, seen, excluded = build_rows(raw, columns, a.include_late)
    result = summarize(scored, seen, excluded, zero=a.zero, bands=a.bands,
                           bootstrap=a.bootstrap, seed=a.seed)
    result["source"] = a.csv
    result["columns"] = columns
    result["include_late"] = a.include_late

    with open(a.out + ".json", "w") as f:
        json.dump(result, f, indent=1, default=str)
    with open(a.out + ".md", "w") as f:
        f.write(to_markdown(result))
    print(to_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
