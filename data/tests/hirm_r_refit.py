"""
hirm_r_refit.py -- is HIRM's R dead, or was it measured with a stuck gauge?

Runs on G7 (local, free). Reads the raw Sleep-EDF recordings and the existing
per-epoch HIRM results (Phi, D_eff, R_obs, expert sleep stage), recomputes R four
new ways from the raw EEG, and tests whether R adds anything to Phi and D.

Finding that motivated this (2026-12-10): R_obs is Lempel-Ziv complexity clipped
to [0, 1]. In recording S000_R1 it sits exactly at the ceiling (1.0) in 4,164 of
5,299 epochs. A measure pinned at its ceiling cannot vary, so any fitted exponent
for it will be near zero regardless of whether self-reference matters.

Candidate R measures (all from the same three channels and 30-s epochs as Phi):
  R_obs_replica  the original measure, re-computed here, clipped (sanity check)
  R_lzc          the same Lempel-Ziv measure WITHOUT the clip
  R_ais          active information storage: how much of the signal's present is
                 predictable from its own immediate past (bits, AR(10) Gaussian)
  R_pe           permutation entropy (order 4): ordinal-pattern complexity, 0..1
  R_self         self-similarity across moments: correlation of this epoch's
                 log power spectrum with the epoch 30 s earlier, mapped to 0..1

Test: expert-scored aware epochs (Wake, REM) vs non-aware (N2, N3, N4); N1
excluded as transitional. Standard trimming keeps wake only from 30 min before
the first sleep epoch to 30 min after the last. Logistic regression on log
components (the multiplicative form, linear in logs), leave-one-subject-out,
so the score always comes from people the model has not seen.

Usage (on G7):
  python r_refit.py <edf_dir> <batch_csv_dir> <hirm_core_dir> <out_dir>
"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt, welch

CHANNELS = ["EEG Fpz-Cz", "EEG Pz-Oz", "EOG horizontal"]
FS = 100
EPOCH = 30 * FS
AWARE = {"Sleep stage W", "Sleep stage R"}
NONAWARE = {"Sleep stage 2", "Sleep stage 3", "Sleep stage 4"}
CORE = None


def read_edf(path, want):
    """Minimal EDF reader (no external package). Returns {label: physical signal}."""
    with open(path, "rb") as f:
        h = f.read(256)
        nrec, dur, ns = int(h[236:244]), float(h[244:252]), int(h[252:256])
        hdr = f.read(256 * ns)

        def field(off, width):
            base = off * ns
            return [hdr[base + i * width: base + (i + 1) * width].decode("ascii", "ignore").strip()
                    for i in range(ns)]
        labels = field(0, 16)
        # field offsets in units of ns blocks: label16 transducer80 dim8 pmin8 pmax8 dmin8 dmax8 prefilter80 nsamp8
        offs = {"label": 0, "pmin": 16 + 80 + 8, "pmax": 16 + 80 + 16, "dmin": 16 + 80 + 24,
                "dmax": 16 + 80 + 32, "nsamp": 16 + 80 + 40 + 80}

        def get(name):
            base = offs[name] * ns
            return [hdr[base + i * 8: base + (i + 1) * 8].decode("ascii", "ignore").strip() for i in range(ns)]
        pmin, pmax = np.array(get("pmin"), float), np.array(get("pmax"), float)
        dmin, dmax = np.array(get("dmin"), float), np.array(get("dmax"), float)
        nsamp = np.array(get("nsamp"), int)
        raw = np.frombuffer(f.read(), dtype="<i2")
    rec_len = nsamp.sum()
    nrec = len(raw) // rec_len
    raw = raw[: nrec * rec_len].reshape(nrec, rec_len)
    out, start = {}, 0
    for i, lab in enumerate(labels):
        if lab in want:
            d = raw[:, start:start + nsamp[i]].reshape(-1).astype(float)
            out[lab] = (d - dmin[i]) * (pmax[i] - pmin[i]) / (dmax[i] - dmin[i]) + pmin[i]
        start += nsamp[i]
    return out


def lzc_norm(sig, lzc_fn):
    binary = (sig > np.median(sig)).astype(np.int8)
    n = len(binary)
    return lzc_fn(binary) * np.log2(n) / n


def r_lzc(epoch, lzc_fn):
    step = max(1, epoch.shape[1] // 300)
    return float(np.mean([lzc_norm(epoch[c, ::step], lzc_fn) for c in range(epoch.shape[0])]))


def r_ais(epoch, k=10):
    vals = []
    for x in epoch:
        x = (x - x.mean()) / (x.std() + 1e-12)
        X = np.column_stack([x[k - j - 1: len(x) - j - 1] for j in range(k)])
        y = x[k:]
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        vals.append(0.5 * np.log2(y.var() / max(resid.var(), 1e-12)))
    return float(np.mean(vals))


def r_pe(epoch, order=4):
    from math import factorial
    vals = []
    for x in epoch:
        emb = np.column_stack([x[i: len(x) - order + i + 1] for i in range(order)])
        ranks = np.argsort(emb, axis=1)
        codes = (ranks * (order ** np.arange(order))).sum(axis=1)
        _, cnt = np.unique(codes, return_counts=True)
        p = cnt / cnt.sum()
        vals.append(float(-(p * np.log2(p)).sum() / np.log2(factorial(order))))
    return float(np.mean(vals))


def log_spectrum(epoch):
    _, p = welch(epoch, fs=FS, nperseg=256, axis=1)
    return np.log(p[:, 1:115] + 1e-20)        # 0.4 to 45 Hz


def process(job):
    edf, csv = job
    sys.path.insert(0, CORE)
    from consciousness_measure import ConsciousnessMeasure
    lzc_fn = ConsciousnessMeasure._lzc_fast
    b = pd.read_csv(csv)
    sig = read_edf(edf, set(CHANNELS))
    if not all(c in sig for c in CHANNELS):
        return None
    n = min(len(sig[c]) for c in CHANNELS)
    sos = butter(4, [0.5, 45], btype="band", fs=FS, output="sos")
    data = np.vstack([sosfiltfilt(sos, sig[c][:n]) for c in CHANNELS])
    sleep_t = b.loc[~b["stage"].isin(["Sleep stage W"]) & b["stage"].str.startswith("Sleep stage"), "time"]
    if sleep_t.empty:
        return None
    lo, hi = sleep_t.min() - 1800, sleep_t.max() + 1800
    rows, prev_spec = [], {}
    for _, r in b.iterrows():
        t = float(r["time"])
        s0 = int(round(t * FS))
        if s0 + EPOCH > n:
            continue
        ep = data[:, s0:s0 + EPOCH]
        spec = log_spectrum(ep)
        prev_spec[t] = spec
        if not (lo <= t <= hi):
            continue
        before = prev_spec.get(t - 30)
        if before is None:
            self_sim = np.nan
        else:
            cs = [np.corrcoef(spec[c], before[c])[0, 1] for c in range(len(CHANNELS))]
            self_sim = (np.mean(cs) + 1) / 2
        lz = r_lzc(ep, lzc_fn)
        rows.append(dict(file=os.path.basename(csv), subject=int(r["subject"]), recording=int(r["recording"]),
                         time=t, stage=r["stage"], Phi=r["Phi"], D_eff=r["D_eff"], R_obs=r["R_obs"],
                         R_obs_replica=min(max(lz, 0.0), 1.0), R_lzc=lz, R_ais=r_ais(ep),
                         R_pe=r_pe(ep), R_self=self_sim))
    return pd.DataFrame(rows)


def analyse(df):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.preprocessing import StandardScaler
    out = dict(epochs=int(len(df)), subjects=int(df.subject.nunique()), recordings=int(df.file.nunique()))
    out["stage_counts"] = df.stage.value_counts().to_dict()
    out["R_obs_at_ceiling_fraction"] = round(float((df.R_obs >= 0.9999).mean()), 4)
    out["R_obs_replica_at_ceiling_fraction"] = round(float((df.R_obs_replica >= 0.9999).mean()), 4)
    out["replica_vs_stored_R_obs_spearman"] = round(float(df[["R_obs", "R_obs_replica"]].corr("spearman").iloc[0, 1]), 4)
    cands = ["R_obs", "R_lzc", "R_ais", "R_pe", "R_self"]
    cols = ["Phi", "D_eff"] + cands
    out["spearman_matrix"] = df[cols].corr("spearman").round(3).to_dict()
    stage_order = ["Sleep stage W", "Sleep stage R", "Sleep stage 1", "Sleep stage 2", "Sleep stage 3", "Sleep stage 4"]
    out["mean_by_stage"] = {c: {s.split()[-1]: round(float(df.loc[df.stage == s, c].mean()), 4)
                                for s in stage_order if (df.stage == s).any()} for c in cols}
    d = df[df.stage.isin(AWARE | NONAWARE)].dropna(subset=cols).copy()
    d = d[(d[["Phi", "D_eff"] + cands] > 0).all(axis=1)]
    y = d.stage.isin(AWARE).astype(int).to_numpy()
    groups = d.subject.to_numpy()
    out["test_epochs"] = int(len(d))
    out["test_aware_fraction"] = round(float(y.mean()), 4)

    def loso(feats, logs=True):
        X = np.column_stack([np.log(d[f]) if logs else d[f] for f in feats])
        pred = np.zeros(len(y))
        coefs = []
        for g in np.unique(groups):
            tr, te = groups != g, groups == g
            sc = StandardScaler().fit(X[tr])
            m = LogisticRegression(max_iter=2000).fit(sc.transform(X[tr]), y[tr])
            pred[te] = m.predict_proba(sc.transform(X[te]))[:, 1]
            coefs.append(m.coef_[0])
        coefs = np.array(coefs)
        return dict(features=feats, form="multiplicative (logs)" if logs else "additive (raw)",
                    auc=round(float(roc_auc_score(y, pred)), 4),
                    mean_std_coef=dict(zip(feats, np.round(coefs.mean(0), 3).tolist())),
                    sign_stable=dict(zip(feats, [bool(np.all(np.sign(coefs[:, j]) == np.sign(coefs[0, j])))
                                                 for j in range(len(feats))])))
    base = loso(["Phi", "D_eff"])
    out["baseline"] = base
    out["models"] = []
    for c in cands:
        m = loso(["Phi", "D_eff", c])
        m["delta_auc_vs_baseline"] = round(m["auc"] - base["auc"], 4)
        a = loso(["Phi", "D_eff", c], logs=False)
        m["additive_auc"] = a["auc"]
        m["R_alone_auc"] = loso([c])["auc"]
        out["models"].append(m)
    best = max(out["models"], key=lambda m: m["delta_auc_vs_baseline"])
    out["best_R"] = best["features"][-1]
    return out


def main(edf_dir, batch_dir, core_dir, out_dir):
    global CORE
    CORE = core_dir
    os.makedirs(out_dir, exist_ok=True)
    jobs = []
    for f in sorted(os.listdir(batch_dir)):
        if not (f.startswith("S") and f.endswith(".csv") and "_R" in f):
            continue
        subj, rec = int(f[1:4]), int(f.split("_R")[1][0])
        edf = os.path.join(edf_dir, f"SC4{subj:02d}{rec}E0-PSG.edf")
        if os.path.exists(edf):
            jobs.append((edf, os.path.join(batch_dir, f)))
    with Pool(min(len(jobs), max(1, (os.cpu_count() or 2) - 2)), initializer=_init, initargs=(core_dir,)) as p:
        parts = [x for x in p.map(process, jobs) if x is not None]
    df = pd.concat(parts, ignore_index=True)
    df.to_csv(os.path.join(out_dir, "r_refit_epochs.csv"), index=False)
    res = analyse(df)
    res["generated"] = "2026-12-10"
    res["recordings_processed"] = [os.path.basename(j[1]) for j in jobs]
    with open(os.path.join(out_dir, "r_refit_results.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("DONE", len(df))


def _init(core_dir):
    global CORE
    CORE = core_dir


if __name__ == "__main__":
    main(*sys.argv[1:5])
