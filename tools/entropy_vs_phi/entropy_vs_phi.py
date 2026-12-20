"""Test replacement R candidates against Phi and D before choosing R.

The Sleep-EDF audit found R_obs inert (conscious vs unconscious Cohen's d about
-0.020) while Phi and D correlate at 0.822.  The natural next move is to swap
the R proxy.  This tool tests two candidates *before* that swap:

  * permutation entropy (Bandt-Pompe), orders 3-6
  * recurrence determinism (RQA DET)

For every 30 s epoch it computes both from the raw EEG, then reports, per
order, the correlation with the Phi proxy and the D proxy, plus the effect size
on the aware-vs-non-aware stage split.

Three modes:

  --from-repo      Re-report the permutation-entropy numbers that already exist
                   on disk for the real Sleep-EDF audit (order 4 only).  This is
                   the only mode that can run without the raw recordings.
  --edf-dir DIR    Full run.  Reads raw Sleep-EDF EDF files, pairs them with the
                   HIRM per-epoch CSVs (columns time, stage, Phi, D_eff) and
                   recomputes PE orders 3-6 and recurrence determinism.
  --demo           Synthetic end-to-end check with no external data.

numpy only (no pandas/scipy/sklearn).  The EDF reader is the minimal one used in
data/tests/hirm_r_refit.py; 100 Hz, European-data Sleep-EDF layout.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]

LEVEL = {
    "Sleep stage W": 5, "W": 5, "wake": 5, "Wake": 5,
    "Sleep stage R": 4, "R": 4, "REM": 4,
    "Sleep stage 1": 3, "1": 3, "N1": 3,
    "Sleep stage 2": 2, "2": 2, "N2": 2,
    "Sleep stage 3": 1, "3": 1, "N3": 1,
    "Sleep stage 4": 0, "4": 0, "N4": 0,
}
AWARE_LEVELS = (5, 4)
NONAWARE_LEVELS = (2, 1, 0)
STAGE_NAMES = {5: "W", 4: "R", 3: "1", 2: "2", 1: "3", 0: "4"}

DEFAULT_CHANNELS = ("EEG Fpz-Cz", "EEG Pz-Oz", "EOG horizontal")
FS_DEFAULT = 100.0


# --------------------------------------------------------------------------- #
# Rank-based statistics (numpy only)
# --------------------------------------------------------------------------- #
def ranks(x):
    x = np.asarray(x, float)
    order = np.argsort(x, kind="mergesort")
    out = np.empty(len(x), float)
    xs = x[order]
    i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        out[order[i:j]] = 0.5 * (i + j - 1) + 1.0
        i = j
    return out


def pearson(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


def cohens_d(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    pooled = math.sqrt(
        ((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1))
        / (len(a) + len(b) - 2)
    )
    if pooled == 0:
        return float("nan")
    return float((a.mean() - b.mean()) / pooled)


def auc_score(scores, labels):
    """Rank AUC: chance an aware epoch scores above a non-aware one."""
    scores = np.asarray(scores, float)
    labels = np.asarray(labels, bool)
    n1 = int(labels.sum())
    n0 = int((~labels).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = ranks(scores)
    return float((r[labels].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def best_threshold(values, labels):
    """Best accuracy for 'aware if value >= t', over distinct thresholds."""
    values = np.asarray(values, float)
    labels = np.asarray(labels, bool)
    n = len(values)
    P = int(labels.sum())
    N = n - P
    if n == 0 or P == 0 or N == 0:
        return {"accuracy_pct": float("nan"), "sensitivity_pct": float("nan"),
                "specificity_pct": float("nan"), "balanced_accuracy_pct": float("nan")}
    order = np.argsort(values, kind="mergesort")
    vs = values[order]
    ys = labels[order]
    pos_below = np.concatenate([[0], np.cumsum(ys)])
    neg_below = np.arange(n + 1) - pos_below
    valid = np.concatenate([[True], vs[1:] != vs[:-1], [True]])
    acc = np.where(valid, (P - pos_below + neg_below) / n, -1.0)
    k = int(np.argmax(acc))
    tp = P - pos_below[k]
    tn = neg_below[k]
    return {
        "accuracy_pct": 100.0 * float(acc[k]),
        "sensitivity_pct": 100.0 * float(tp) / P,
        "specificity_pct": 100.0 * float(tn) / N,
        "balanced_accuracy_pct": 50.0 * (tp / P + tn / N),
    }


# --------------------------------------------------------------------------- #
# Permutation entropy (Bandt-Pompe)
# --------------------------------------------------------------------------- #
def ordinal_patterns(x, order=4, tau=1):
    """Integer codes for every length-`order` ordinal pattern in x."""
    x = np.asarray(x, float)
    n = len(x) - (order - 1) * tau
    if n <= 0:
        return np.empty(0, dtype=np.int64)
    emb = np.column_stack([x[i * tau: i * tau + n] for i in range(order)])
    rk = np.argsort(emb, axis=1, kind="mergesort")
    weights = (order ** np.arange(order)).astype(np.int64)
    return rk.astype(np.int64) @ weights


def permutation_entropy(x, order=4, tau=1, normalize=True):
    """Normalised Shannon entropy of the ordinal-pattern distribution, 0..1."""
    codes = ordinal_patterns(x, order, tau)
    if codes.size == 0:
        return float("nan")
    _, counts = np.unique(codes, return_counts=True)
    p = counts / counts.sum()
    h = float(-(p * np.log2(p)).sum())
    if normalize:
        h /= math.log2(math.factorial(order))
    return h


# --------------------------------------------------------------------------- #
# Recurrence determinism (RQA DET)
# --------------------------------------------------------------------------- #
def _embed(x, dim, tau):
    n = len(x) - (dim - 1) * tau
    if n <= 0:
        return np.empty((0, dim), dtype=float)
    return np.column_stack([x[i * tau: i * tau + n] for i in range(dim)])


def _run_lengths(mask):
    m = np.asarray(mask, bool)
    if m.size == 0:
        return np.empty(0, dtype=np.int64)
    padded = np.concatenate(([False], m, [False])).astype(np.int8)
    d = np.diff(padded)
    starts = np.flatnonzero(d == 1)
    ends = np.flatnonzero(d == -1)
    return (ends - starts).astype(np.int64)


def recurrence_determinism(x, dim=3, tau=1, eps_quantile=10.0, l_min=2,
                           theiler=1, max_samples=250):
    """Share of recurrence points that sit on diagonal lines length >= l_min.

    The epoch is strided down to at most `max_samples` points (default 250) so
    the O(n^2) pairwise matrix stays small; that is a deliberate speed/accuracy
    trade for a per-epoch scan over ~90k epochs.  Distances are Chebyshev and
    the radius is the `eps_quantile` percentile of off-diagonal distances.
    """
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 4:
        return float("nan")
    if len(x) > max_samples:
        step = int(math.ceil(len(x) / float(max_samples)))
        x = x[::step]
    x = x - x.mean()
    sd = x.std()
    x = x / sd if sd > 0 else x
    V = _embed(x, dim, tau)
    n = len(V)
    if n < 3:
        return float("nan")
    diff = np.abs(V[:, None, :] - V[None, :, :]).max(axis=2)
    iu = np.triu_indices(n, k=theiler + 1)
    dists = diff[iu]
    if dists.size == 0:
        return float("nan")
    eps = float(np.percentile(dists, eps_quantile))
    R = diff <= eps
    total = int(np.count_nonzero(np.triu(R, k=theiler + 1)))
    if total == 0:
        return float("nan")
    line_points = 0
    for off in range(theiler + 1, n):
        lengths = _run_lengths(np.diagonal(R, offset=off))
        if lengths.size:
            keep = lengths[lengths >= l_min]
            line_points += int(keep.sum())
    return float(line_points) / total


# --------------------------------------------------------------------------- #
# Minimal EDF reader (same layout as data/tests/hirm_r_refit.py)
# --------------------------------------------------------------------------- #
def read_edf(path, want, fs=FS_DEFAULT):
    """Return {label: physical signal} for the wanted channel labels."""
    with open(path, "rb") as f:
        h = f.read(256)
        ns = int(h[252:256])
        hdr = f.read(256 * ns)

        def field(off, width):
            base = off * ns
            return [hdr[base + i * width: base + (i + 1) * width]
                    .decode("ascii", "ignore").strip() for i in range(ns)]

        labels = field(0, 16)
        offs = {"pmin": 16 + 80 + 8, "pmax": 16 + 80 + 16,
                "dmin": 16 + 80 + 24, "dmax": 16 + 80 + 32,
                "nsamp": 16 + 80 + 40 + 80}

        def get(name):
            base = offs[name] * ns
            return [hdr[base + i * 8: base + (i + 1) * 8]
                    .decode("ascii", "ignore").strip() for i in range(ns)]

        pmin = np.array(get("pmin"), float)
        pmax = np.array(get("pmax"), float)
        dmin = np.array(get("dmin"), float)
        dmax = np.array(get("dmax"), float)
        nsamp = np.array(get("nsamp"), int)
        raw = np.frombuffer(f.read(), dtype="<i2")

    rec_len = int(nsamp.sum())
    if rec_len <= 0:
        return {}
    nrec = len(raw) // rec_len
    raw = raw[: nrec * rec_len].reshape(nrec, rec_len)
    out, start = {}, 0
    for i, lab in enumerate(labels):
        if lab in want:
            d = raw[:, start:start + nsamp[i]].reshape(-1).astype(float)
            scale = (pmax[i] - pmin[i]) / (dmax[i] - dmin[i])
            out[lab] = (d - dmin[i]) * scale + pmin[i]
        start += nsamp[i]
    return out


# --------------------------------------------------------------------------- #
# Stage separation / correlation report
# --------------------------------------------------------------------------- #
def analyse_metric(values, phi, d_eff, level, name):
    values = np.asarray(values, float)
    phi = np.asarray(phi, float)
    d_eff = np.asarray(d_eff, float)
    level = np.asarray(level, int)
    finite = np.isfinite(values) & np.isfinite(phi) & np.isfinite(d_eff)
    v, p, dd, lv = values[finite], phi[finite], d_eff[finite], level[finite]

    aware = np.isin(lv, AWARE_LEVELS)
    nonaware = np.isin(lv, NONAWARE_LEVELS)
    test = aware | nonaware
    y = aware[test]
    out = {
        "name": name,
        "n": int(finite.sum()),
        "n_test": int(test.sum()),
        "pearson_with_phi": pearson(v, p),
        "spearman_with_phi": spearman(v, p),
        "pearson_with_d_eff": pearson(v, dd),
        "spearman_with_d_eff": spearman(v, dd),
        "cohens_d_aware_vs_nonaware": cohens_d(v[aware], v[nonaware]),
        "auc_aware_vs_nonaware": auc_score(v[test], y),
        "best_threshold": best_threshold(v[test], y),
        "spearman_with_stage_level": spearman(v, lv),
        "mean_by_stage": {
            STAGE_NAMES[s]: float(v[lv == s].mean())
            for s in sorted(set(lv.tolist()), reverse=True)
        },
    }
    out["max_abs_correlation_with_phi_or_d"] = max(
        abs(out["pearson_with_phi"]), abs(out["spearman_with_phi"]),
        abs(out["pearson_with_d_eff"]), abs(out["spearman_with_d_eff"]),
    )
    return out


def summarise(per_order, rd, phi, d_eff, level, fail_threshold=0.8):
    metrics = []
    for order in sorted(per_order):
        metrics.append(analyse_metric(per_order[order], phi, d_eff, level,
                                      "permutation_entropy_order_%d" % order))
    metrics.append(analyse_metric(rd, phi, d_eff, level, "recurrence_determinism"))
    for m in metrics:
        m["trips_fail_threshold"] = bool(
            m["max_abs_correlation_with_phi_or_d"] >= fail_threshold)
    return {
        "fail_threshold_abs_r": fail_threshold,
        "metrics": metrics,
        "metrics_tripping_threshold": [m["name"] for m in metrics
                                       if m["trips_fail_threshold"]],
    }


# --------------------------------------------------------------------------- #
# Full per-epoch run on raw Sleep-EDF
# --------------------------------------------------------------------------- #
def _detrend(x):
    n = len(x)
    if n < 2:
        return x
    t = np.arange(n, dtype=float)
    coef = np.polyfit(t, x, 1)
    return x - np.polyval(coef, t)


def _process_recording(job):
    (edf_path, csv_path, channels, orders, fs, rd_cfg,
     detrend, max_epochs) = job
    sig = read_edf(edf_path, set(channels), fs)
    if not sig:
        return None
    usable = [c for c in channels if c in sig]
    n = min(len(sig[c]) for c in usable)
    epoch_len = int(round(30 * fs))
    rows_phi, rows_d, rows_level = [], [], []
    per_order = {o: [] for o in orders}
    rd = []
    with open(csv_path, newline="") as fh:
        for i, row in enumerate(csv.DictReader(fh)):
            if max_epochs and i >= max_epochs:
                break
            stage = row.get("stage")
            if stage not in LEVEL:
                continue
            try:
                t = float(row["time"])
                phi = float(row["Phi"])
                d_eff = float(row["D_eff"])
            except (KeyError, ValueError):
                continue
            s0 = int(round(t * fs))
            if s0 < 0 or s0 + epoch_len > n:
                continue
            epoch = np.vstack([sig[c][s0:s0 + epoch_len] for c in usable])
            if detrend:
                epoch = np.vstack([_detrend(ch) for ch in epoch])
            vals = {o: [] for o in orders}
            rd_vals = []
            for ch in epoch:
                if not np.all(np.isfinite(ch)):
                    continue
                for o in orders:
                    vals[o].append(permutation_entropy(ch, order=o))
                rd_vals.append(recurrence_determinism(ch, **rd_cfg))
            if not rd_vals:
                continue
            for o in orders:
                per_order[o].append(float(np.mean(vals[o])))
            rd.append(float(np.nanmean(rd_vals)))
            rows_phi.append(phi)
            rows_d.append(d_eff)
            rows_level.append(LEVEL[stage])
    if not rows_phi:
        return None
    return {
        "recording": os.path.basename(csv_path),
        "edf": os.path.basename(edf_path),
        "n_epochs": len(rows_phi),
        "phi": rows_phi,
        "d_eff": rows_d,
        "level": rows_level,
        "per_order": per_order,
        "rd": rd,
    }


def run_edf(args):
    edf_dir = Path(args.edf_dir)
    csv_dir = Path(args.batch_csv_dir)
    if not edf_dir.is_dir():
        raise SystemExit("--edf-dir not found: %s" % edf_dir)
    if not csv_dir.is_dir():
        raise SystemExit("--batch-csv-dir not found: %s" % csv_dir)
    orders = [int(o) for o in args.orders.split(",") if o.strip()]
    channels = tuple(c.strip() for c in args.channels.split(",") if c.strip())
    rd_cfg = dict(dim=args.rd_dim, tau=args.rd_tau,
                  eps_quantile=args.rd_eps_quantile, l_min=args.rd_lmin,
                  theiler=args.rd_theiler, max_samples=args.rd_max_samples)

    # If the EDFs are not flat in --edf-dir, find them once under it.  This lets
    # --edf-dir point at the HIRM checkout root rather than the exact cassette
    # directory.
    def edf_name(subj, rec):
        return "SC4%02d%dE0-PSG.edf" % (subj, rec)

    found = {}
    if not any(edf_dir.glob("SC4*E0-PSG.edf")):
        found = {p.name: p for p in edf_dir.rglob("SC4*E0-PSG.edf")}

    jobs = []
    for f in sorted(os.listdir(csv_dir)):
        if not (f.startswith("S") and f.endswith(".csv") and "_R" in f):
            continue
        subj, rec = int(f[1:4]), int(f.split("_R")[1][0])
        edf = edf_dir / edf_name(subj, rec)
        if not edf.exists():
            edf = found.get(edf_name(subj, rec))
        if edf is not None and edf.exists():
            jobs.append((str(edf), str(csv_dir / f), channels, orders,
                         args.fs, rd_cfg, not args.no_detrend, args.max_epochs))
    if args.limit_recordings:
        jobs = jobs[: args.limit_recordings]
    if not jobs:
        raise SystemExit("no S*_R*.csv / SC4*E0-PSG.edf pairs in the given paths")

    all_phi, all_d, all_level = [], [], []
    per_order = {o: [] for o in orders}
    all_rd = []
    recordings = []

    if args.jobs and args.jobs > 1:
        from multiprocessing import Pool
        with Pool(min(args.jobs, len(jobs))) as pool:
            results = pool.map(_process_recording, jobs)
    else:
        results = [_process_recording(j) for j in jobs]

    for r in results:
        if r is None:
            continue
        recordings.append(r["recording"])
        all_phi.extend(r["phi"])
        all_d.extend(r["d_eff"])
        all_level.extend(r["level"])
        all_rd.extend(r["rd"])
        for o in orders:
            per_order[o].extend(r["per_order"][o])

    if not all_phi:
        raise SystemExit("no usable epochs (check channel labels and --fs)")

    report = {
        "mode": "edf",
        "data": {
            "edf_dir": str(edf_dir),
            "batch_csv_dir": str(csv_dir),
            "recordings": recordings,
            "n_recordings": len(recordings),
            "n_epochs": len(all_phi),
            "channels": list(channels),
            "fs": args.fs,
            "orders": orders,
            "recurrence": rd_cfg,
            "detrend": not args.no_detrend,
        },
        "result": summarise(per_order, all_rd, all_phi, all_d, all_level,
                            args.fail_threshold),
    }
    return report


# --------------------------------------------------------------------------- #
# Report what the repo already contains on real Sleep-EDF
# --------------------------------------------------------------------------- #
def run_from_repo(args, repo_root=REPO_ROOT):
    r_refit = Path(args.r_refit_json)
    if not r_refit.is_absolute():
        r_refit = repo_root / r_refit
    dims = Path(args.dimensions_json)
    if not dims.is_absolute():
        dims = repo_root / dims
    out = {
        "mode": "from_repo",
        "data": {
            "r_refit": str(r_refit),
            "dimensions": str(dims),
        },
        "pe_orders_available": [4] if r_refit.exists() else [],
        "not_computed": ["permutation entropy orders 3, 5, 6",
                         "recurrence determinism"],
    }
    if r_refit.exists():
        d = json.loads(r_refit.read_text())
        model = next((m for m in d.get("models", [])
                      if m.get("features", [])[-1:] == ["R_pe"]), None)
        out["sleep_edf_9_subject"] = {
            "n_epochs": d.get("epochs"),
            "n_subjects": d.get("subjects"),
            "n_recordings": d.get("recordings"),
            "r_pe_spearman_with_phi": d["spearman_matrix"]["Phi"]["R_pe"],
            "r_pe_spearman_with_d_eff": d["spearman_matrix"]["D_eff"]["R_pe"],
            "r_obs_spearman_with_phi": d["spearman_matrix"]["Phi"]["R_obs"],
            "r_obs_spearman_with_d_eff": d["spearman_matrix"]["D_eff"]["R_obs"],
            "pe_alone_auc": model["R_alone_auc"] if model else None,
            "phi_d_baseline_auc": d["baseline"]["auc"],
            "pe_added_auc": model["auc"] if model else None,
            "pe_delta_auc_vs_phi_d": model["delta_auc_vs_baseline"] if model else None,
            "pe_mean_by_stage": d["mean_by_stage"]["R_pe"],
        }
    if dims.exists():
        d = json.loads(dims.read_text())
        out["sleep_edf_full"] = {
            "n_epochs": d.get("epochs"),
            "n_people": d.get("people"),
            "n_nights": d.get("nights"),
            "pe_spearman_with_phi_lzc": d.get("spearman_selected", {}).get("LZC_PE"),
            "pe_alone_auc": d.get("auc_alone", {}).get("PE"),
            "phi_lzc_alone_auc": d.get("auc_alone", {}).get("LZC"),
            "pe_mean_by_stage": d.get("mean_by_stage", {}).get("PE"),
        }
    threshold = args.fail_threshold
    vals = []
    if "sleep_edf_9_subject" in out:
        s = out["sleep_edf_9_subject"]
        vals.append(("9-subject PE order 4 vs Phi", s["r_pe_spearman_with_phi"]))
    if "sleep_edf_full" in out:
        f = out["sleep_edf_full"]
        vals.append(("full-set PE order 4 vs Phi (LZC)", f["pe_spearman_with_phi_lzc"]))
    out["fail_threshold_abs_r"] = threshold
    out["threshold_checks"] = [
        {"comparison": name, "abs_spearman": abs(v),
         "trips_fail_threshold": bool(abs(v) >= threshold)}
        for name, v in vals if v is not None
    ]
    out["verdict"] = (
        "Order-4 permutation entropy is available on real Sleep-EDF. On the "
        "9-subject audit it correlates %.3f with Phi and %.3f with D_eff; on the "
        "full 78-person set it correlates %.3f with Phi (LZC). Orders 3,5,6 and "
        "recurrence determinism need the raw per-epoch EEG, which is not in this repo."
        % (
            out.get("sleep_edf_9_subject", {}).get("r_pe_spearman_with_phi", float("nan")),
            out.get("sleep_edf_9_subject", {}).get("r_pe_spearman_with_d_eff", float("nan")),
            out.get("sleep_edf_full", {}).get("pe_spearman_with_phi_lzc", float("nan")),
        )
    ) if "sleep_edf_9_subject" in out and "sleep_edf_full" in out else (
        "Order-4 permutation entropy numbers are available in the repo; the raw "
        "per-epoch EEG needed for orders 3,5,6 and recurrence determinism is not."
    )
    return out


# --------------------------------------------------------------------------- #
# Synthetic end-to-end check
# --------------------------------------------------------------------------- #
def run_demo(args):
    rng = np.random.default_rng(args.seed)
    n_per_stage = args.demo_epochs
    # Stage means follow the real Sleep-EDF ordering: less complex when deeper.
    phi_mu = {5: 21.0, 4: 15.8, 3: 18.0, 2: 14.4, 1: 9.2, 0: 7.6}
    d_mu = {5: 0.634, 4: 0.619, 3: 0.646, 2: 0.619, 1: 0.505, 0: 0.460}
    orders = [int(o) for o in args.orders.split(",") if o.strip()]
    per_order = {o: [] for o in orders}
    rd = []
    phi, d_eff, level = [], [], []
    n_samples = 30 * int(args.fs)
    for s in sorted(phi_mu, reverse=True):
        for _ in range(n_per_stage):
            p = max(1e-6, phi_mu[s] + 4.2 * rng.standard_normal())
            dd = float(np.clip(d_mu[s] + 0.049 * rng.standard_normal(), 1e-6, 1.0))
            # A signal whose ordinal complexity tracks p, plus noise so RD is not
            # a deterministic function of PE.
            drive = np.sin(np.linspace(0, 6 * np.pi, n_samples) *
                           (1.0 + 0.05 * p))
            x = drive + 0.4 * rng.standard_normal(n_samples)
            if s <= 2:  # deeper stages: more low-frequency structure
                x = np.cumsum(x)
                x = x - np.linspace(x[0], x[-1], n_samples)
            for o in orders:
                per_order[o].append(permutation_entropy(x, order=o))
            rd.append(recurrence_determinism(x, dim=args.rd_dim, tau=args.rd_tau,
                                             eps_quantile=args.rd_eps_quantile,
                                             l_min=args.rd_lmin,
                                             theiler=args.rd_theiler,
                                             max_samples=args.rd_max_samples))
            phi.append(p)
            d_eff.append(dd)
            level.append(s)
    report = {
        "mode": "demo",
        "data": {"synthetic_epochs": len(phi), "orders": orders,
                 "seed": args.seed},
        "result": summarise(per_order, rd, phi, d_eff, level,
                            args.fail_threshold),
    }
    return report


# --------------------------------------------------------------------------- #
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-repo", action="store_true",
                    help="report the order-4 PE numbers already on disk")
    ap.add_argument("--edf-dir", help="directory of raw Sleep-EDF EDF files")
    ap.add_argument("--batch-csv-dir", help="HIRM Sleep_EDF_Batch CSV directory")
    ap.add_argument("--demo", action="store_true", help="synthetic end-to-end run")
    ap.add_argument("--orders", default="3,4,5,6")
    ap.add_argument("--channels", default=",".join(DEFAULT_CHANNELS))
    ap.add_argument("--fs", type=float, default=FS_DEFAULT)
    ap.add_argument("--no-detrend", action="store_true")
    ap.add_argument("--rd-dim", type=int, default=3)
    ap.add_argument("--rd-tau", type=int, default=1)
    ap.add_argument("--rd-eps-quantile", type=float, default=10.0)
    ap.add_argument("--rd-lmin", type=int, default=2)
    ap.add_argument("--rd-theiler", type=int, default=1)
    ap.add_argument("--rd-max-samples", type=int, default=250)
    ap.add_argument("--fail-threshold", type=float, default=0.8)
    ap.add_argument("--max-epochs", type=int, default=0)
    ap.add_argument("--limit-recordings", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--demo-epochs", type=int, default=60)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--r-refit-json",
                    default="data/results/hirm_r_refit_results.json")
    ap.add_argument("--dimensions-json",
                    default="data/results/hirm_dimensions_full_summary.json")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    if args.edf_dir:
        if not args.batch_csv_dir:
            ap.error("--edf-dir needs --batch-csv-dir")
        report = run_edf(args)
    elif args.demo:
        report = run_demo(args)
    else:
        report = run_from_repo(args)

    text = json.dumps(report, indent=2)
    print(text)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
