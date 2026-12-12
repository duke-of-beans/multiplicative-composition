"""
hirm_dimensions_full.py -- do HIRM's dimensions, measured as DIFFERENT things,
compose multiplicatively? Full public Sleep-EDF cassette set (up to 153 nights).

Runs on G7 (local, free). Standard-library EDF/EDF+ readers; numpy, scipy,
pandas, scikit-learn only.

WHY (2026-12-10): in the pipeline behind HIRM's Sleep-EDF results
(sleep_edf_validation.py with ConsciousnessMeasure(Phi_method='LZC')),
  Phi   = Lempel-Ziv complexity per channel, averaged (no cross-channel term)
  R_obs = the same Lempel-Ziv complexity at 1/10 resolution, clipped to [0, 1]
  D_eff = spectral entropy
All three measure how irregular the signal is. None measures integration
between regions. So the earlier results compared three readings of one thing.

THIS SCRIPT computes, per 30-s epoch (non-overlapping, scored by experts):
  LZC     Lempel-Ziv complexity, full resolution (HIRM's current Phi, exact code)
  R_obs   HIRM's current R (exact code, clipped)
  SE      spectral entropy (HIRM's current D, exact code)
  PE      permutation entropy, order 4 (richness of local patterns)
  SMI     symbolic mutual information between the two EEG channels: information
          SHARED between front and back of the head. Zero if the regions are
          independent. Primary lag 8 samples (80 ms); lags 4 and 16 also stored.
  wSMI    the weighted version (King et al. 2013), which discounts identical and
          opposite patterns (common-source artefact). Can be slightly negative, so
          it is used only in raw (additive) fits, as a check.

TEST: aware (Wake, REM) vs non-aware (N2, N3, N4); N1 excluded. Wake trimmed to
30 min either side of sleep. Logistic regression, 10-fold cross-validation by
PERSON (no person in both training and test). Compares, on the same epochs:
  - each measure alone
  - HIRM as currently measured: LZC x R_obs x SE  (multiplicative = logs) vs additive
  - HIRM with separated dimensions: SMI x PE x SE (integration x pattern richness x
    differentiation) vs additive
  - signs of every exponent (MC needs all positive for necessary dimensions)

Usage: python hirm_dimensions_full.py <edf_dir> <hirm_core_dir> <out_dir>
"""
import json
import os
import re
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt

CHANNELS = ["EEG Fpz-Cz", "EEG Pz-Oz", "EOG horizontal"]
FS, EPOCH = 100, 3000
AWARE = {"Sleep stage W", "Sleep stage R"}
NONAWARE = {"Sleep stage 2", "Sleep stage 3", "Sleep stage 4"}
CORE = None


# ---------------------------------------------------------------- EDF readers
def _header(f):
    h = f.read(256)
    ns = int(h[252:256])
    hdr = f.read(256 * ns)

    def col(off, width):
        b = off * ns
        return [hdr[b + i * width: b + (i + 1) * width].decode("latin-1").strip() for i in range(ns)]
    o = 16 + 80 + 8
    meta = dict(labels=col(0, 16),
                pmin=np.array(col(o, 8), float), pmax=np.array(col(o + 8, 8), float),
                dmin=np.array(col(o + 16, 8), float), dmax=np.array(col(o + 24, 8), float),
                nsamp=np.array(col(o + 32 + 80, 8), int))
    return meta


def read_psg(path):
    with open(path, "rb") as f:
        m = _header(f)
        raw = np.frombuffer(f.read(), dtype="<i2")
    rl = m["nsamp"].sum()
    raw = raw[: (len(raw) // rl) * rl].reshape(-1, rl)
    out, s = {}, 0
    for i, lab in enumerate(m["labels"]):
        if lab in CHANNELS:
            d = raw[:, s:s + m["nsamp"][i]].reshape(-1).astype(float)
            out[lab] = (d - m["dmin"][i]) * (m["pmax"][i] - m["pmin"][i]) / (m["dmax"][i] - m["dmin"][i]) + m["pmin"][i]
        s += m["nsamp"][i]
    return out


def read_hypnogram(path):
    """EDF+ annotations -> list of (onset_s, duration_s, label)."""
    with open(path, "rb") as f:
        _header(f)
        txt = f.read().decode("latin-1")
    ev = []
    for tal in txt.split("\x00"):
        if not tal or "\x14" not in tal:
            continue
        head, *anns = tal.split("\x14")
        mo = re.match(r"([+-]\d+(?:\.\d+)?)(?:\x15(\d+(?:\.\d+)?))?", head)
        if not mo:
            continue
        on, du = float(mo.group(1)), float(mo.group(2) or 0)
        for a in anns:
            if a.startswith("Sleep stage") or a == "Movement time":
                ev.append((on, du, a))
    return ev


# ---------------------------------------------------------------- measures
def lzc_fast_exact(signal):
    """Exactly HIRM's ConsciousnessMeasure._lempel_ziv_complexity (same binarisation, same
    Kaspar-Schuster variant, same normalisation), restructured so each phrase costs one C-level
    substring search instead of a Python loop over every earlier position.

    In HIRM's variant, a phrase starting at k ends the scan early only if the rest of the string
    s[k:] already occurs starting at some i < k; otherwise the next phrase starts at
    k + lcp(s[k-1:], s[k:]) + 1. Equality with the original is checked by verify_lzc()."""
    median = np.median(signal)
    s = (np.asarray(signal) > median).astype(np.uint8).tobytes()
    n = len(s)
    if n < 2:
        return 0.0
    k, c = 1, 1
    while k + 1 <= n:
        t = s.find(s[k:])
        if t != -1 and t < k:
            break
        j = 0
        while k + j < n and s[k - 1 + j] == s[k + j]:
            j += 1
        c += 1
        k += j + 1
    c += 1
    return c / (n / np.log2(n))


def lzc_original(signal):
    """Verbatim copy of HIRM's ConsciousnessMeasure._lempel_ziv_complexity, for verification."""
    median = np.median(signal)
    binary = ''.join(['1' if x > median else '0' for x in signal])
    n = len(binary)
    if n < 2:
        return 0.0
    i, k, l = 0, 1, 1
    c = 1
    while k + l <= n:
        if binary[i + l - 1] == binary[k + l - 1]:
            l += 1
        else:
            i += 1
            if i == k:
                c += 1
                k += l
                i = 0
                l = 1
            else:
                l = 1
    c += 1
    norm = n / np.log2(n) if n > 1 else 1.0
    return c / norm


def verify_lzc(trials=300, seed=0):
    rng = np.random.default_rng(seed)
    for t in range(trials):
        n = int(rng.choice([2, 3, 5, 17, 100, 300, 3000]))
        kind = t % 4
        x = rng.normal(size=n)
        if kind == 1:
            x = np.sin(np.arange(n) / rng.uniform(1, 30)) + 0.05 * rng.normal(size=n)
        elif kind == 2:
            x = np.repeat(rng.normal(size=max(1, n // 7)), 7)[:n]
        elif kind == 3:
            x = np.cumsum(rng.normal(size=n))
        if lzc_fast_exact(x) != lzc_original(x):
            return False, t
    return True, trials


def perm_entropy(x, order=4):
    from math import factorial
    emb = np.column_stack([x[i: len(x) - order + i + 1] for i in range(order)])
    codes = (np.argsort(emb, axis=1) * (order ** np.arange(order))).sum(axis=1)
    _, c = np.unique(codes, return_counts=True)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum() / np.log2(factorial(order)))


_PATS = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
_IDX = {p: i for i, p in enumerate(_PATS)}
_OPP = np.array([_IDX[tuple(2 - np.array(p))] for p in _PATS])


def symbols(x, tau):
    emb = np.column_stack([x[0: len(x) - 2 * tau], x[tau: len(x) - tau], x[2 * tau:]])
    r = np.argsort(np.argsort(emb, axis=1), axis=1)
    key = r[:, 0] * 9 + r[:, 1] * 3 + r[:, 2]
    lut = np.full(27, -1)
    for p, i in _IDX.items():
        lut[p[0] * 9 + p[1] * 3 + p[2]] = i
    return lut[key]


def smi_pair(a, b, tau):
    """(SMI, wSMI): symbolic mutual information between two channels, unweighted and
    weighted (King et al. 2013). SMI >= 0 (used in the multiplicative fits); wSMI can
    be slightly negative, so it is analysed only in raw (additive) form."""
    sa, sb = symbols(a, tau), symbols(b, tau)
    joint = np.zeros((6, 6))
    np.add.at(joint, (sa, sb), 1)
    joint /= joint.sum()
    pa, pb = joint.sum(1), joint.sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        term = np.nan_to_num(joint * np.log(joint / np.outer(pa, pb)))
    w = np.ones((6, 6))
    for i in range(6):
        w[i, i] = 0
        w[i, _OPP[i]] = 0
    return float(term.sum() / np.log(6)), float((w * term).sum() / np.log(6))


# ---------------------------------------------------------------- per night
def process(job):
    psg, hyp = job
    sys.path.insert(0, CORE)
    from consciousness_measure import ConsciousnessMeasure
    cm = ConsciousnessMeasure(Phi_method="LZC", temporal_window=EPOCH, D_max=1.5, Phi_scale=10.0, sfreq=FS)
    name = os.path.basename(psg)
    subj, night = int(name[3:5]), int(name[5])
    sig = read_psg(psg)
    if not all(c in sig for c in CHANNELS):
        return None
    n = min(len(sig[c]) for c in CHANNELS)
    sos = butter(4, [0.5, 45], btype="band", fs=FS, output="sos")
    data = np.vstack([sosfiltfilt(sos, sig[c][:n]) for c in CHANNELS])
    stages = []
    for on, du, lab in read_hypnogram(hyp):
        for k in range(int(round(du / 30))):
            stages.append((on + 30 * k, lab))
    st = pd.DataFrame(stages, columns=["t", "stage"])
    sleep = st[st.stage.isin({"Sleep stage 1", "Sleep stage 2", "Sleep stage 3", "Sleep stage 4", "Sleep stage R"})]
    if sleep.empty:
        return None
    lo, hi = sleep.t.min() - 1800, sleep.t.max() + 1800
    st = st[(st.t >= lo) & (st.t <= hi)]
    rows = []
    for t, lab in zip(st.t, st.stage):
        s0 = int(round(t * FS))
        if s0 + EPOCH > n:
            continue
        ep = data[:, s0:s0 + EPOCH]
        conn = np.abs(np.corrcoef(ep))
        np.fill_diagonal(conn, 1.0)
        conn += 0.1 * np.eye(3)
        r = dict(file=name, subject=subj, night=night, t=t, stage=lab,
                 LZC=float(np.mean([lzc_fast_exact(ep[c]) for c in range(3)])) * cm.Phi_scale,
                 R_obs=cm.calculate_R_obs(ep), SE=cm.calculate_D_eff(ep),
                 PE=float(np.mean([perm_entropy(ep[c]) for c in range(3)])))
        for tau in (4, 8, 16):
            r[f"SMI_{tau}"], r[f"wSMI_{tau}"] = smi_pair(ep[0], ep[1], tau)
        rows.append(r)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- analysis
def analyse(df):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    from sklearn.preprocessing import StandardScaler
    meas = ["LZC", "R_obs", "SE", "PE", "SMI_8", "SMI_4", "SMI_16"]
    allm = meas + ["wSMI_8", "wSMI_4", "wSMI_16"]
    out = dict(epochs=int(len(df)), nights=int(df.file.nunique()), people=int(df.subject.nunique()),
               stage_counts=df.stage.value_counts().to_dict(),
               R_obs_at_ceiling_fraction=round(float((df.R_obs >= 0.9999).mean()), 4),
               spearman=df[allm].corr("spearman").round(3).to_dict(),
               mean_by_stage={m: df.groupby("stage")[m].mean().round(4).to_dict() for m in allm})
    d = df[df.stage.isin(AWARE | NONAWARE)].copy()
    d = d[(d[meas] > 0).all(axis=1)]
    y = d.stage.isin(AWARE).astype(int).to_numpy()
    g = d.subject.to_numpy()
    out["test_epochs"], out["test_aware_fraction"] = int(len(d)), round(float(y.mean()), 4)
    folds = list(GroupKFold(10).split(d, y, g))

    def fit(feats, logs=True):
        X = np.column_stack([np.log(d[f]) if logs else d[f] for f in feats])
        pred, coefs = np.zeros(len(y)), []
        for tr, te in folds:
            sc = StandardScaler().fit(X[tr])
            m = LogisticRegression(max_iter=3000).fit(sc.transform(X[tr]), y[tr])
            pred[te] = m.predict_proba(sc.transform(X[te]))[:, 1]
            coefs.append(m.coef_[0])
        c = np.array(coefs)
        return dict(features=feats, form="multiplicative" if logs else "additive",
                    auc=round(float(roc_auc_score(y, pred)), 4),
                    coef=dict(zip(feats, np.round(c.mean(0), 3).tolist())),
                    all_positive_every_fold=bool((c > 0).all()))

    out["alone"] = {m: fit([m])["auc"] for m in meas}
    out["alone"].update({m + " (raw)": fit([m], logs=False)["auc"] for m in ["wSMI_8", "wSMI_4", "wSMI_16"]})
    out["hirm_as_measured"] = [fit(["LZC", "R_obs", "SE"]), fit(["LZC", "R_obs", "SE"], logs=False)]
    out["hirm_separated"] = [fit(["SMI_8", "PE", "SE"]), fit(["SMI_8", "PE", "SE"], logs=False)]
    out["separated_pairs"] = [fit(["SMI_8", "PE"]), fit(["SMI_8", "SE"]), fit(["PE", "SE"])]
    out["separated_lag_check"] = [fit([f"SMI_{t}", "PE", "SE"]) for t in (4, 16)]
    out["separated_weighted_integration_additive"] = fit(["wSMI_8", "PE", "SE"], logs=False)
    return out


def main(edf_dir, core_dir, out_dir):
    global CORE
    CORE = core_dir
    os.makedirs(out_dir, exist_ok=True)
    files = os.listdir(edf_dir)
    jobs = []
    for f in sorted(files):
        if f.endswith("-PSG.edf") and f.startswith("SC4"):
            hyp = [h for h in files if h.startswith(f[:7]) and h.endswith("-Hypnogram.edf")]
            if hyp:
                jobs.append((os.path.join(edf_dir, f), os.path.join(edf_dir, hyp[0])))
    if len(sys.argv) > 4:
        jobs = jobs[: int(sys.argv[4])]
    ok, n = verify_lzc()
    print("lzc_fast_exact matches original on", n, "trials:", ok, flush=True)
    if not ok:
        raise SystemExit("fast LZC does not match HIRM's original; refusing to run")
    print("nights", len(jobs), flush=True)
    with Pool(max(1, (os.cpu_count() or 2) - 2), initializer=_init, initargs=(core_dir,)) as p:
        parts = []
        for i, x in enumerate(p.imap_unordered(process, jobs)):
            if x is not None:
                parts.append(x)
            print("night", i + 1, len(jobs), flush=True)
    df = pd.concat(parts, ignore_index=True)
    df.to_csv(os.path.join(out_dir, "dimensions_epochs.csv"), index=False)
    res = analyse(df)
    res["generated"] = "2026-12-10"
    with open(os.path.join(out_dir, "dimensions_results.json"), "w") as f:
        json.dump(res, f, indent=1)
    print("DONE", len(df), flush=True)


def _init(core_dir):
    global CORE
    CORE = core_dir


if __name__ == "__main__":
    main(*sys.argv[1:4])
