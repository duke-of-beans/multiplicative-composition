"""Independent recomputation of the Sleep-EDF HIRM additive audit.

This module deliberately does not import the existing audit scripts.  It reads
raw per-epoch CSV outputs (the HIRM Sleep_EDF_Batch schema) and computes the
headline statistics again with a small, explicit procedure.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

STAGE_LEVEL = {
    "w": 5,
    "wake": 5,
    "r": 4,
    "rem": 4,
    "1": 3,
    "n1": 3,
    "2": 2,
    "n2": 2,
    "3": 1,
    "n3": 1,
    "4": 0,
    "n4": 0,
}

STAGE_ALIASES = {
    "sleep stage w": "w",
    "sleep stage r": "r",
    "sleep stage 1": "1",
    "sleep stage 2": "2",
    "sleep stage 3": "3",
    "sleep stage 4": "4",
}

R_COLUMNS = ("R_theory", "R_obs", "R")


def parse_stage(value: str) -> int | None:
    key = str(value).strip().lower()
    key = STAGE_ALIASES.get(key, key)
    return STAGE_LEVEL.get(key)


def rankdata(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    order = np.argsort(values, kind="mergesort")
    sorted_values = values[order]
    ranks = np.empty(len(values), dtype=float)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and sorted_values[end] == sorted_values[start]:
            end += 1
        ranks[order[start:end]] = 0.5 * (start + end - 1) + 1.0
        start = end
    return ranks


def pearson(x: np.ndarray, y: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    return pearson(rankdata(x), rankdata(y))


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    pooled = math.sqrt(
        ((len(a) - 1) * np.var(a, ddof=1) + (len(b) - 1) * np.var(b, ddof=1))
        / (len(a) + len(b) - 2)
    )
    if pooled == 0:
        return float("nan")
    return float((np.mean(a) - np.mean(b)) / pooled)


def normalize_exponents(exponents: np.ndarray) -> np.ndarray:
    exponents = np.asarray(exponents, dtype=float)
    if exponents[0] <= 0:
        return exponents
    return exponents / exponents[0]


def fit_multiplicative_exponents(
    phi: np.ndarray,
    r: np.ndarray,
    d: np.ndarray,
    stage_level: np.ndarray,
    lo: float = 0.0,
    hi: float = 3.0,
    step: float = 0.1,
    passes: int = 2,
) -> np.ndarray:
    logs = np.column_stack([np.log(phi), np.log(r), np.log(d)])
    target_rank = rankdata(stage_level)
    target_rank = target_rank - np.mean(target_rank)
    best = np.ones(3, dtype=float)
    grid = np.arange(lo, hi + step / 2.0, step)
    for _ in range(passes):
        for axis in range(3):
            scores = []
            for value in grid:
                candidate = best.copy()
                candidate[axis] = value
                score = logs @ candidate
                scores.append(float(np.dot(rankdata(score) - (len(score) + 1) / 2.0, target_rank)))
            best[axis] = float(grid[int(np.argmax(scores))])
    return best


def fit_additive_weights(
    phi: np.ndarray,
    r: np.ndarray,
    d: np.ndarray,
    stage_level: np.ndarray,
    lo: float = 0.0,
    hi: float = 3.0,
    step: float = 0.1,
    passes: int = 2,
) -> np.ndarray:
    columns = np.column_stack([phi, r, d]).astype(float)
    std = np.std(columns, axis=0)
    std[std == 0] = 1.0
    z = (columns - np.mean(columns, axis=0)) / std
    target_rank = rankdata(stage_level)
    target_rank = target_rank - np.mean(target_rank)
    best = np.ones(3, dtype=float)
    grid = np.arange(lo, hi + step / 2.0, step)
    for _ in range(passes):
        for axis in range(3):
            scores = []
            for value in grid:
                candidate = best.copy()
                candidate[axis] = value
                score = z @ candidate
                scores.append(float(np.dot(rankdata(score) - (len(score) + 1) / 2.0, target_rank)))
            best[axis] = float(grid[int(np.argmax(scores))])
    return best


def multiplicative_score(
    phi: np.ndarray, r: np.ndarray, d: np.ndarray, exponents: np.ndarray
) -> np.ndarray:
    a, b, c = np.asarray(exponents, dtype=float)
    return np.exp(a * np.log(phi) + b * np.log(r) + c * np.log(d))


def additive_score(
    phi: np.ndarray, r: np.ndarray, d: np.ndarray, weights: np.ndarray
) -> np.ndarray:
    w = np.asarray(weights, dtype=float)
    return w[0] * phi + w[1] * r + w[2] * d


def sigmoid(x: np.ndarray) -> np.ndarray:
    out = np.empty_like(x, dtype=float)
    positive = x >= 0
    out[positive] = 1.0 / (1.0 + np.exp(-x[positive]))
    exp_x = np.exp(x[~positive])
    out[~positive] = exp_x / (1.0 + exp_x)
    return out


def fit_logistic_1d(x: np.ndarray, y: np.ndarray, l2: float = 1e-6, iters: int = 50) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    design = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2, dtype=float)
    penalty = l2 * np.eye(2)
    for _ in range(iters):
        p = sigmoid(design @ beta)
        weights = np.clip(p * (1.0 - p), 1e-12, None)
        gradient = design.T @ (y - p) - l2 * beta
        hessian = (design * weights[:, None]).T @ design + penalty
        try:
            step = np.linalg.solve(hessian, gradient)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(hessian, gradient, rcond=None)[0]
        beta += step
        if float(np.linalg.norm(step)) < 1e-9:
            break
    return beta


def predict_logistic_1d(beta: np.ndarray, x: np.ndarray) -> np.ndarray:
    design = np.column_stack([np.ones(len(x)), x])
    return (sigmoid(design @ beta) >= 0.5).astype(int)


def stratified_folds(y: np.ndarray, folds: int, seed: int) -> list[np.ndarray]:
    y = np.asarray(y, dtype=int)
    rng = np.random.default_rng(seed)
    assignments = np.empty(len(y), dtype=int)
    for label in np.unique(y):
        indices = np.flatnonzero(y == label)
        indices = rng.permutation(indices)
        assignments[indices] = np.arange(len(indices)) % folds
    return [np.flatnonzero(assignments == fold) for fold in range(folds)]


def balanced_accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    recalls = []
    for label in (0, 1):
        mask = y_true == label
        if np.any(mask):
            recalls.append(float(np.mean(y_pred[mask] == label)))
    return float(np.mean(recalls)) if recalls else float("nan")


def cross_validated_accuracy(
    phi: np.ndarray,
    r: np.ndarray,
    d: np.ndarray,
    stage_level: np.ndarray,
    transition: np.ndarray,
    folds: int,
    seed: int,
) -> dict:
    fold_indices = stratified_folds(transition, folds, seed)
    mult_acc = []
    add_acc = []
    mult_bal = []
    add_bal = []
    for test_idx in fold_indices:
        train_mask = np.ones(len(transition), dtype=bool)
        train_mask[test_idx] = False
        train_idx = np.flatnonzero(train_mask)
        if len(np.unique(transition[train_idx])) < 2 or len(test_idx) == 0:
            continue
        mult_exp = fit_multiplicative_exponents(
            phi[train_idx], r[train_idx], d[train_idx], stage_level[train_idx]
        )
        add_w = fit_additive_weights(
            phi[train_idx], r[train_idx], d[train_idx], stage_level[train_idx]
        )
        mult_raw = multiplicative_score(phi, r, d, mult_exp)
        add_raw = additive_score(phi, r, d, add_w)
        mult_mean, mult_std = float(np.mean(mult_raw[train_idx])), float(np.std(mult_raw[train_idx]))
        add_mean, add_std = float(np.mean(add_raw[train_idx])), float(np.std(add_raw[train_idx]))
        mult_std = mult_std if mult_std > 0 else 1.0
        add_std = add_std if add_std > 0 else 1.0
        mult_z = (mult_raw - mult_mean) / mult_std
        add_z = (add_raw - add_mean) / add_std
        mult_beta = fit_logistic_1d(mult_z[train_idx], transition[train_idx])
        add_beta = fit_logistic_1d(add_z[train_idx], transition[train_idx])
        mult_pred = predict_logistic_1d(mult_beta, mult_z[test_idx])
        add_pred = predict_logistic_1d(add_beta, add_z[test_idx])
        mult_acc.append(float(np.mean(mult_pred == transition[test_idx])))
        add_acc.append(float(np.mean(add_pred == transition[test_idx])))
        mult_bal.append(balanced_accuracy(transition[test_idx], mult_pred))
        add_bal.append(balanced_accuracy(transition[test_idx], add_pred))
    return {
        "multiplicative_accuracy_pct": 100.0 * float(np.mean(mult_acc)) if mult_acc else float("nan"),
        "additive_accuracy_pct": 100.0 * float(np.mean(add_acc)) if add_acc else float("nan"),
        "multiplicative_balanced_accuracy_pct": 100.0 * float(np.nanmean(mult_bal)) if mult_bal else float("nan"),
        "additive_balanced_accuracy_pct": 100.0 * float(np.nanmean(add_bal)) if add_bal else float("nan"),
        "folds_used": len(mult_acc),
    }


def records_to_arrays(records: list[dict], r_column: str) -> dict:
    phi_values = []
    r_values = []
    d_values = []
    levels = []
    groups = []
    for index, record in enumerate(records):
        stage = parse_stage(record.get("stage", ""))
        if stage is None:
            continue
        try:
            phi = float(record["Phi"])
            r = float(record[r_column])
            d = float(record["D_eff"])
        except (KeyError, TypeError, ValueError):
            continue
        if not all(math.isfinite(value) and value > 0 for value in (phi, r, d)):
            continue
        phi_values.append(phi)
        r_values.append(r)
        d_values.append(d)
        levels.append(stage)
        groups.append(record.get("_group", index))
    result = {
        "phi": np.asarray(phi_values, dtype=float),
        "r": np.asarray(r_values, dtype=float),
        "d": np.asarray(d_values, dtype=float),
        "stage_level": np.asarray(levels, dtype=int),
        "group": np.asarray(groups, dtype=object),
    }
    return result


def transition_targets(arrays: dict) -> tuple[np.ndarray, np.ndarray]:
    levels = arrays["stage_level"]
    groups = arrays["group"]
    keep = np.zeros(len(levels), dtype=bool)
    target = np.zeros(len(levels), dtype=int)
    for group in np.unique(groups):
        indices = np.flatnonzero(groups == group)
        if len(indices) < 2:
            continue
        for left, right in zip(indices[:-1], indices[1:]):
            keep[left] = True
            target[left] = int(levels[left] != levels[right])
    return np.flatnonzero(keep), target


def load_records(path: Path) -> tuple[list[dict], list[Path]]:
    if path.is_file():
        paths = [path]
    else:
        paths = sorted(path.glob("S[0-9]*_R*.csv"))
        if not paths:
            paths = sorted(path.glob("*.csv"))
    if not paths:
        raise FileNotFoundError(f"no CSV epoch outputs found under {path}")
    records = []
    for file_path in paths:
        with file_path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                row = dict(row)
                row["_group"] = str(file_path)
                records.append(row)
    return records, paths


def choose_r_column(records: list[dict], requested: str) -> str:
    if requested != "auto":
        return requested
    if not records:
        raise ValueError("empty epoch set")
    available = set(records[0].keys())
    for column in R_COLUMNS:
        if column in available:
            return column
    raise ValueError(f"none of {R_COLUMNS} present in CSV header")


def compute_metrics(records: list[dict], r_column: str, folds: int, seed: int) -> dict:
    arrays = records_to_arrays(records, r_column)
    if len(arrays["stage_level"]) < 2:
        raise ValueError("fewer than two valid epochs")
    transition_idx, transition = transition_targets(arrays)
    if len(transition_idx) < 10 or len(np.unique(transition[transition_idx])) < 2:
        raise ValueError("not enough stage transitions for a classification audit")
    subset = {key: arrays[key][transition_idx] for key in ("phi", "r", "d", "stage_level")}
    exponents = fit_multiplicative_exponents(
        subset["phi"], subset["r"], subset["d"], subset["stage_level"]
    )
    weights = fit_additive_weights(
        subset["phi"], subset["r"], subset["d"], subset["stage_level"]
    )
    accuracy = cross_validated_accuracy(
        subset["phi"],
        subset["r"],
        subset["d"],
        subset["stage_level"],
        transition[transition_idx],
        folds,
        seed,
    )
    wake = arrays["r"][arrays["stage_level"] == 5]
    n4 = arrays["r"][arrays["stage_level"] == 0]
    normalized = normalize_exponents(exponents)
    return {
        "n_epochs": int(len(arrays["stage_level"])),
        "n_transition_epochs": int(len(transition_idx)),
        "transition_rate_pct": 100.0 * float(np.mean(transition[transition_idx])),
        "r_column": r_column,
        "multiplicative_accuracy_pct": accuracy["multiplicative_accuracy_pct"],
        "additive_accuracy_pct": accuracy["additive_accuracy_pct"],
        "multiplicative_balanced_accuracy_pct": accuracy["multiplicative_balanced_accuracy_pct"],
        "additive_balanced_accuracy_pct": accuracy["additive_balanced_accuracy_pct"],
        "folds_used": accuracy["folds_used"],
        "cohens_d_r_wake_vs_n4": cohens_d(wake, n4),
        "cohens_d_r_n": int(len(wake) + len(n4)),
        "optimal_exponents": {
            "phi": float(exponents[0]),
            "r": float(exponents[1]),
            "d": float(exponents[2]),
        },
        "normalized_exponents": {
            "phi": float(normalized[0]),
            "r": float(normalized[1]),
            "d": float(normalized[2]),
        },
        "additive_weights": {
            "phi": float(weights[0]),
            "r": float(weights[1]),
            "d": float(weights[2]),
        },
        "phi_d_pearson_r": pearson(arrays["phi"], arrays["d"]),
    }


def load_baseline(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def diff_rows(reported: dict, computed: dict) -> list[dict]:
    tolerances = reported.get("tolerances", {})
    pairs = [
        ("n_epochs", reported.get("n_epochs"), computed.get("n_epochs"), tolerances.get("n_epochs", 0)),
        (
            "multiplicative_accuracy_pct",
            reported.get("multiplicative_accuracy_pct"),
            computed.get("multiplicative_accuracy_pct"),
            tolerances.get("multiplicative_accuracy_pct", 1.0),
        ),
        (
            "additive_accuracy_pct",
            reported.get("additive_accuracy_pct"),
            computed.get("additive_accuracy_pct"),
            tolerances.get("additive_accuracy_pct", 1.0),
        ),
        (
            "cohens_d_r_wake_vs_n4",
            reported.get("cohens_d_r"),
            computed.get("cohens_d_r_wake_vs_n4"),
            tolerances.get("cohens_d_r", 0.05),
        ),
        (
            "exponent_r_normalized",
            reported.get("optimal_exponents", {}).get("r"),
            computed.get("normalized_exponents", {}).get("r"),
            tolerances.get("exponent_r_normalized", 0.15),
        ),
        (
            "exponent_d_over_phi",
            (
                reported.get("optimal_exponents", {}).get("d", 0) / reported["optimal_exponents"]["phi"]
                if reported.get("optimal_exponents", {}).get("phi")
                else None
            ),
            computed.get("normalized_exponents", {}).get("d"),
            tolerances.get("exponent_d_over_phi", 0.15),
        ),
        (
            "phi_d_pearson_r",
            reported.get("phi_d_pearson_r"),
            computed.get("phi_d_pearson_r"),
            tolerances.get("phi_d_pearson_r", 0.02),
        ),
    ]
    rows = []
    for metric, expected, actual, tolerance in pairs:
        if expected is None or actual is None:
            delta = None
            status = "N/A"
        elif isinstance(expected, int) and isinstance(actual, int) and metric == "n_epochs":
            delta = actual - expected
            status = "MATCH" if abs(delta) <= tolerance else "DRIFT"
        elif isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
            delta = float(actual) - float(expected)
            status = "MATCH" if abs(delta) <= tolerance else "DRIFT"
        else:
            delta = None
            status = "N/A"
        rows.append(
            {
                "metric": metric,
                "reported": expected,
                "recomputed": actual,
                "delta": delta,
                "tolerance": tolerance,
                "status": status,
            }
        )
    return rows


def format_value(value) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def format_report(baseline: dict, computed: dict, rows: list[dict], input_label: str) -> str:
    lines = []
    lines.append("Sleep-EDF HIRM additive audit - independent recomputation")
    lines.append(f"input: {input_label}")
    lines.append(f"reported baseline: {baseline.get('source', 'unknown')}")
    lines.append("")
    lines.append("computed headline")
    lines.append(
        f"  epochs={computed['n_epochs']} transitions={computed['n_transition_epochs']} "
        f"({computed['transition_rate_pct']:.1f}%) folds={computed['folds_used']}"
    )
    lines.append(
        f"  accuracy multi={computed['multiplicative_accuracy_pct']:.4f}% "
        f"add={computed['additive_accuracy_pct']:.4f}% "
        f"(balanced {computed['multiplicative_balanced_accuracy_pct']:.2f}% vs "
        f"{computed['additive_balanced_accuracy_pct']:.2f}%)"
    )
    lines.append(
        f"  Cohen's d R (W - N4)={computed['cohens_d_r_wake_vs_n4']:.4f} "
        f"(n={computed['cohens_d_r_n']})"
    )
    exp = computed["optimal_exponents"]
    nex = computed["normalized_exponents"]
    lines.append(
        f"  best exponents: Phi^{exp['phi']:.3f} x R^{exp['r']:.3f} x D^{exp['d']:.3f} "
        f"(normalized Phi^{nex['phi']:.3f} x R^{nex['r']:.3f} x D^{nex['d']:.3f})"
    )
    lines.append(f"  Phi-D Pearson r={computed['phi_d_pearson_r']:.4f}")
    lines.append("")
    lines.append("diff against audit report")
    lines.append(f"  {'metric':30s} {'reported':>12s} {'recomputed':>12s} {'delta':>10s}  status")
    for row in rows:
        lines.append(
            f"  {row['metric']:30s} {format_value(row['reported']):>12s} "
            f"{format_value(row['recomputed']):>12s} {format_value(row['delta']):>10s}  {row['status']}"
        )
    drifts = [row["metric"] for row in rows if row["status"] == "DRIFT"]
    lines.append("")
    if drifts:
        lines.append(f"verdict: DRIFT on {len(drifts)} metric(s): {', '.join(drifts)}")
    else:
        lines.append("verdict: all metrics within tolerance")
    return "\n".join(lines)


def synthetic_epochs(n_per_recording: int = 400, recordings: int = 8, seed: int = 7) -> list[dict]:
    rng = np.random.default_rng(seed)
    stage_cycle = ["Sleep stage W", "Sleep stage 1", "Sleep stage 2", "Sleep stage 3", "Sleep stage 4", "Sleep stage 3", "Sleep stage 2", "Sleep stage R"]
    phi_base = {"Sleep stage W": 5.0, "Sleep stage R": 4.2, "Sleep stage 1": 3.0, "Sleep stage 2": 2.2, "Sleep stage 3": 1.3, "Sleep stage 4": 0.8}
    records = []
    for recording in range(recordings):
        stage_index = recording % len(stage_cycle)
        for _ in range(n_per_recording):
            stage = stage_cycle[stage_index]
            phi = phi_base[stage] * float(np.exp(rng.normal(0.0, 0.18)))
            d = float(phi ** 0.9 * np.exp(rng.normal(0.0, 0.20)))
            r = float(1.0 + rng.normal(0.0, 0.08))
            r = max(r, 1e-6)
            records.append(
                {
                    "stage": stage,
                    "Phi": phi,
                    "R_theory": r,
                    "D_eff": max(d, 1e-6),
                    "_group": f"demo-{recording}",
                }
            )
            log_score = math.log(phi) + math.log(r) + math.log(d)
            switch_probability = 1.0 / (1.0 + math.exp(0.8 * (log_score - 1.5)))
            if rng.random() < switch_probability:
                stage_index = (stage_index + 1) % len(stage_cycle)
    return records


def default_baseline_path() -> Path:
    return Path(__file__).with_name("reported_sleep_edf_audit.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="CSV file or directory of HIRM Sleep_EDF_Batch CSVs")
    parser.add_argument("--demo", action="store_true", help="use deterministic synthetic epochs instead of raw data")
    parser.add_argument("--baseline", type=Path, default=default_baseline_path())
    parser.add_argument("--r-column", default="auto", choices=["auto", *R_COLUMNS])
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)

    if args.demo == (args.input is not None):
        parser.error("choose exactly one of --input or --demo")
    if args.folds < 2:
        parser.error("--folds must be at least 2")

    if args.demo:
        records = synthetic_epochs()
        r_column = "R_theory"
        input_label = "SYNTHETIC DEMO (not the Sleep-EDF audit data)"
    else:
        try:
            records, paths = load_records(args.input)
        except FileNotFoundError as error:
            print(f"error: {error}", file=sys.stderr)
            print("hint: pass the HIRM Sleep_EDF_Batch directory, or use --demo", file=sys.stderr)
            return 2
        try:
            r_column = choose_r_column(records, args.r_column)
        except ValueError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
        input_label = f"{args.input} ({len(paths)} file(s))"

    baseline = load_baseline(args.baseline)
    try:
        computed = compute_metrics(records, r_column, args.folds, args.seed)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    rows = diff_rows(baseline, computed)
    report = format_report(baseline, computed, rows, input_label)
    print(report)
    if args.json_out:
        payload = {
            "input": input_label,
            "baseline": baseline,
            "computed": computed,
            "diff": rows,
        }
        args.json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
