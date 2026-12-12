"""
mc_property_tests.py -- property-based checks of the formal statements in
papers/paper1/paper_v2.tex (the Multiplicative Composition paper).

Hypothesis is not installed in this environment, so this is a small seeded
random-search harness (numpy only) with the same shape: each property has a
generator, a predicate, and reports the simplest counterexample it found.

Two kinds of property:
  universal   the paper says "for all"; PASS iff no counterexample in N trials.
  refutation  the paper says "X violates the axiom"; PASS iff a witness is found.

Usage:
  python3 data/prototypes/mc_property_tests.py [--trials 2000] [--seed 20261203]
                                               [--json-out PATH]
Exit code 0 always (it is a report); use --strict to exit 1 on any FAIL.
"""
import argparse
import json
import sys

import numpy as np

# --------------------------------------------------------------------------
# Functions under test
# --------------------------------------------------------------------------


def power_law(x, alpha, k=1.0):
    return k * np.prod(np.asarray(x, float) ** np.asarray(alpha, float))


def harmonic(x):
    x = np.asarray(x, float)
    return len(x) / np.sum(1.0 / x)


def ces(x, a, rho):
    x, a = np.asarray(x, float), np.asarray(a, float)
    return np.sum(a * x**rho) ** (1.0 / rho)


def f_min(x):
    return float(np.min(x))


# --------------------------------------------------------------------------
# Generators
# --------------------------------------------------------------------------


def g_pos(rng, n, lo=0.01, hi=100.0):
    return np.exp(rng.uniform(np.log(lo), np.log(hi), n))


def g_dims(rng, lo=1, hi=6):
    return int(rng.integers(lo, hi + 1))


def close(a, b, rtol=1e-9):
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


# --------------------------------------------------------------------------
# Properties. Each: (id, paper_ref, statement, kind, gen(rng)->case, check(case)->(ok, detail))
# --------------------------------------------------------------------------
PROPS = []


def prop(pid, ref, statement, kind="universal"):
    def deco(pair):
        gen, check = pair()
        PROPS.append(dict(id=pid, ref=ref, statement=statement, kind=kind, gen=gen, check=check))
        return pair

    return deco


# ---- Theorem 1 / Axioms -------------------------------------------------


@prop("T1a", "Thm 1, Ax 1", "k*prod x_i^a_i satisfies unit invariance with phi(lam)=prod lam_i^a_i")
def _():
    def gen(r):
        n = g_dims(r)
        return dict(x=g_pos(r, n, 0.1, 10), lam=g_pos(r, n, 0.1, 10), a=r.uniform(-3, 3, n), k=float(g_pos(r, 1)[0]))

    def chk(c):
        lhs = power_law(c["x"] * c["lam"], c["a"], c["k"])
        rhs = np.prod(c["lam"] ** c["a"]) * power_law(c["x"], c["a"], c["k"])
        return close(lhs, rhs), f"lhs={lhs!r} rhs={rhs!r}"

    return gen, chk


@prop("T1b", "Thm 1 proof, eq. multcauchyN", "F(lam*x) = F(lam) F(x) for F = f/f(1) (multiplicative Cauchy equation)")
def _():
    def gen(r):
        n = g_dims(r)
        return dict(x=g_pos(r, n, 0.1, 10), lam=g_pos(r, n, 0.1, 10), a=r.uniform(-3, 3, n))

    def chk(c):
        F = lambda z: power_law(z, c["a"]) / power_law(np.ones(len(c["a"])), c["a"])
        return close(F(c["lam"] * c["x"]), F(c["lam"]) * F(c["x"])), ""

    return gen, chk


@prop("T1c", "Thm 1, Ax 3", "alpha_i > 0 => f strictly increasing in x_i")
def _():
    def gen(r):
        n = g_dims(r)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), u=float(r.uniform(1e-3, 1)), a=r.uniform(0.01, 3, n))

    def chk(c):
        x2 = c["x"].copy()
        x2[c["i"]] *= 1 + c["u"]
        return power_law(x2, c["a"]) > power_law(c["x"], c["a"]), ""

    return gen, chk


@prop("T1d", "Thm 1, Ax 3 (converse)", "alpha_i <= 0 => f is NOT strictly increasing in x_i (so necessity forces alpha_i > 0)")
def _():
    def gen(r):
        n = g_dims(r)
        a = r.uniform(0.01, 3, n)
        i = int(r.integers(n))
        a[i] = -float(r.uniform(0, 3))
        return dict(x=g_pos(r, n, 0.1, 10), i=i, u=float(r.uniform(1e-3, 1)), a=a)

    def chk(c):
        x2 = c["x"].copy()
        x2[c["i"]] *= 1 + c["u"]
        return power_law(x2, c["a"]) <= power_law(c["x"], c["a"]) * (1 + 1e-12), ""

    return gen, chk


@prop("A2", "Ax 2 (continuity on the interior)", "relative perturbation delta of x moves f by at most (sum|a_i|+1)*2*delta")
def _():
    def gen(r):
        n = g_dims(r)
        return dict(x=g_pos(r, n, 0.1, 10), d=r.uniform(-1e-7, 1e-7, n), a=r.uniform(-3, 3, n))

    def chk(c):
        f0, f1 = power_law(c["x"], c["a"]), power_law(c["x"] * (1 + c["d"]), c["a"])
        bound = 2 * (np.sum(np.abs(c["a"])) + 1) * np.max(np.abs(c["d"]))
        return abs(f1 / f0 - 1) <= bound, f"rel change={abs(f1/f0-1):.3g} bound={bound:.3g}"

    return gen, chk


# ---- Zero multiplier (Corollary zero-collapse) --------------------------


@prop("Z1", "Cor zero-collapse", "alpha>0: for every eta there is delta with x_i<delta => f<eta (explicit delta from the proof)")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), a=r.uniform(0.2, 2, n), k=float(g_pos(r, 1, 0.1, 10)[0]),
                    logeta=float(r.uniform(-30, -1)))

    def chk(c):
        i, a, x = c["i"], c["a"], c["x"]
        rest = np.log(c["k"]) + sum(a[j] * np.log(x[j]) for j in range(len(a)) if j != i)
        logdelta = (c["logeta"] - rest) / a[i]
        for margin in (np.log(0.5), np.log(1e-3)):  # x_i = 0.5*delta, 1e-3*delta
            logf = rest + a[i] * (logdelta + margin)
            if not logf < c["logeta"]:
                return False, f"log f={logf} >= log eta={c['logeta']}"
        return True, ""

    return gen, chk


@prop("Z2", "Cor zero-collapse", "alpha>0: f along x_i = 10^-k, k=1..12 is strictly decreasing, and f(x_i=1e-12) < f(x_i=1e-1)")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), a=r.uniform(0.2, 2, n))

    def chk(c):
        vals = []
        for k in range(1, 13):
            x = c["x"].copy()
            x[c["i"]] = 10.0 ** -k
            vals.append(power_law(x, c["a"]))
        return all(np.diff(vals) < 0), f"f along the ladder: first={vals[0]:.3g} last={vals[-1]:.3g}"

    return gen, chk


@prop("Z3", "Sec 2.5 'Without necessity'", "alpha_i < 0 => f diverges as x_i -> 0 (zero-collapse fails)")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        a = r.uniform(0.2, 2, n)
        i = int(r.integers(n))
        a[i] = -float(r.uniform(0.2, 2))
        return dict(x=g_pos(r, n, 0.1, 10), i=i, a=a)

    def chk(c):
        lo, hi = c["x"].copy(), c["x"].copy()
        lo[c["i"]], hi[c["i"]] = 1e-9, 1e-3
        return power_law(lo, c["a"]) > power_law(hi, c["a"]), ""

    return gen, chk


@prop("Z4", "Sec 2.6 CES list, rho<=0", "CES with rho<0: f(x_i=eps) <= a_i^(1/rho)*eps -> 0 (zero-collapse), checked at eps=1e-6, 1e-12")
def _():
    def gen(r):
        n = g_dims(r, 2, 4)
        a = r.uniform(0.05, 1, n)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), a=a / a.sum(), rho=float(-r.uniform(0.05, 5)))

    def chk(c):
        out = []
        for eps in (1e-6, 1e-12):
            x = c["x"].copy()
            x[c["i"]] = eps
            bound = c["a"][c["i"]] ** (1 / c["rho"]) * eps
            out.append(ces(x, c["a"], c["rho"]) <= bound * (1 + 1e-9))
        x1, x2 = c["x"].copy(), c["x"].copy()
        x1[c["i"]], x2[c["i"]] = 1e-6, 1e-12
        out.append(ces(x2, c["a"], c["rho"]) < ces(x1, c["a"], c["rho"]))
        return all(out), ""

    return gen, chk


@prop("Z5", "Sec 2.6 CES list, 0<rho<=1", "CES with 0<rho<=1: f stays strictly positive with one input at 0 (no zero-collapse)")
def _():
    def gen(r):
        n = g_dims(r, 2, 4)
        a = r.uniform(0.05, 1, n)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), a=a / a.sum(), rho=float(r.uniform(0.05, 1)))

    def chk(c):
        x = c["x"].copy()
        x[c["i"]] = 0.0
        v = ces(x, c["a"], c["rho"])
        return v > 0, f"f={v}"

    return gen, chk


# ---- Monotonicity ---------------------------------------------------------


@prop("M1", "Sec 2.5 'Without unit invariance'", "CES rho<0 is strictly increasing in each input (satisfies the necessity axiom)")
def _():
    def gen(r):
        n = g_dims(r, 2, 4)
        a = r.uniform(0.05, 1, n)
        return dict(x=g_pos(r, n, 0.1, 10), i=int(r.integers(n)), u=float(r.uniform(1e-2, 1)), a=a / a.sum(),
                    rho=float(-r.uniform(0.05, 5)))

    def chk(c):
        x2 = c["x"].copy()
        x2[c["i"]] *= 1 + c["u"]
        return ces(x2, c["a"], c["rho"]) > ces(c["x"], c["a"], c["rho"]), ""

    return gen, chk


@prop("M2", "Sec 2.7 ordinal form", "weighted geometric mean ranking is unchanged by any per-dimension change of units")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), y=g_pos(r, n, 0.1, 10), lam=g_pos(r, n, 1e-3, 1e3), a=r.uniform(0.1, 2, n))

    def chk(c):
        f = lambda z: power_law(z, c["a"])
        d0, d1 = f(c["x"]) - f(c["y"]), f(c["lam"] * c["x"]) - f(c["lam"] * c["y"])
        if abs(d0) < 1e-9 * max(f(c["x"]), f(c["y"])):
            return True, "near-tie skipped"
        return np.sign(d0) == np.sign(d1), f"d0={d0:.3g} d1={d1:.3g}"

    return gen, chk


# ---- Scale behaviour ------------------------------------------------------


@prop("S1", "Sec 2.4 table row 'Homogeneity of degree alpha'", "f(c*x) = c^(sum a_i) f(x) for a common scale c")
def _():
    def gen(r):
        n = g_dims(r)
        return dict(x=g_pos(r, n, 0.1, 10), c=float(g_pos(r, 1, 1e-2, 1e2)[0]), a=r.uniform(-3, 3, n))

    def chk(c):
        lhs = power_law(c["c"] * c["x"], c["a"])
        rhs = c["c"] ** np.sum(c["a"]) * power_law(c["x"], c["a"])
        return close(lhs, rhs), f"lhs={lhs!r} rhs={rhs!r}"

    return gen, chk


@prop("S2", "Thm 1 / Sec 2.4 table row 'Separability derived'", "contribution of x_i does not depend on x_j: f(xi',xj')f(xi,xj) = f(xi',xj)f(xi,xj')")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), i=0, j=1, xi=float(g_pos(r, 1, 0.1, 10)[0]), xj=float(g_pos(r, 1, 0.1, 10)[0]),
                    a=r.uniform(-2, 2, n))

    def chk(c):
        def f(xi, xj):
            x = c["x"].copy()
            x[c["i"]], x[c["j"]] = xi, xj
            return power_law(x, c["a"])

        xi0, xj0 = c["x"][c["i"]], c["x"][c["j"]]
        return close(f(c["xi"], c["xj"]) * f(xi0, xj0), f(c["xi"], xj0) * f(xi0, c["xj"])), ""

    return gen, chk


# ---- Refutations: "X violates unit invariance" (Table, Sec 2.5) ----------


def _unit_invariance_witness(f, gen_x, n):
    def gen(r):
        return dict(x=gen_x(r, n), y=gen_x(r, n), lam=g_pos(r, n, 0.1, 10))

    def chk(c):
        # unit invariance <=> f(lam*x)/f(x) is the same for every state x
        r1 = f(c["lam"] * c["x"]) / f(c["x"])
        r2 = f(c["lam"] * c["y"]) / f(c["y"])
        return close(r1, r2, 1e-6), f"ratio at x={r1:.6g}, at y={r2:.6g}"

    return gen, chk


@prop("R1", "Sec 2.4 table row 5", "harmonic mean violates unit invariance", kind="refutation")
def _():
    return _unit_invariance_witness(harmonic, lambda r, n: g_pos(r, n, 0.1, 10), 2)


@prop("R2", "Sec 2.4 table row 5", "CES with rho<0 violates unit invariance", kind="refutation")
def _():
    st = {}

    def gen(r):
        n = g_dims(r, 2, 3)
        a = r.uniform(0.05, 1, n)
        st.update(a=a / a.sum(), rho=float(-r.uniform(0.1, 4)))
        return dict(x=g_pos(r, n, 0.1, 10), y=g_pos(r, n, 0.1, 10), lam=g_pos(r, n, 0.1, 10), a=st["a"], rho=st["rho"])

    def chk(c):
        f = lambda z: ces(z, c["a"], c["rho"])
        r1, r2 = f(c["lam"] * c["x"]) / f(c["x"]), f(c["lam"] * c["y"]) / f(c["y"])
        return close(r1, r2, 1e-6), f"rho={c['rho']:.3g} ratio at x={r1:.6g}, at y={r2:.6g}"

    return gen, chk


@prop("R3", "Sec 2.4 table row 5", "min() violates unit invariance", kind="refutation")
def _():
    return _unit_invariance_witness(f_min, lambda r, n: g_pos(r, n, 0.1, 10), 2)


# ---- Marginal returns / O-Ring inversion (Sec 5) ---------------------------


@prop("O1", "eq. (marginal)", "df/dx_i = alpha_i f / x_i (central finite difference)")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.5, 10), i=int(r.integers(n)), a=r.uniform(0.1, 2, n))

    def chk(c):
        h = 1e-6 * c["x"][c["i"]]
        xp, xm = c["x"].copy(), c["x"].copy()
        xp[c["i"]] += h
        xm[c["i"]] -= h
        fd = (power_law(xp, c["a"]) - power_law(xm, c["a"])) / (2 * h)
        an = c["a"][c["i"]] * power_law(c["x"], c["a"]) / c["x"][c["i"]]
        return close(fd, an, 1e-6), f"fd={fd!r} analytic={an!r}"

    return gen, chk


@prop("O2", "Sec 1.1 contribution 3", "ratio of marginals = (a_i/x_i)/(a_j/x_j)")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.5, 10), a=r.uniform(0.1, 2, n))

    def chk(c):
        f = lambda z: power_law(z, c["a"])

        def d(i):
            h = 1e-6 * c["x"][i]
            xp, xm = c["x"].copy(), c["x"].copy()
            xp[i] += h
            xm[i] -= h
            return (f(xp) - f(xm)) / (2 * h)

        want = (c["a"][0] / c["x"][0]) / (c["a"][1] / c["x"][1])
        return close(d(0) / d(1), want, 1e-5), ""

    return gen, chk


@prop("O3", "Sec 5.2, 'f/x_i is a decreasing function of x_i'", "(as written, for any alpha_i>0 allowed by Thm 1) f/x_i decreasing in x_i")
def _():
    def gen(r):
        n = g_dims(r, 1, 4)
        return dict(x=g_pos(r, n, 0.5, 10), i=0, u=float(r.uniform(0.01, 1)), a=r.uniform(0.05, 3, n))

    def chk(c):
        x2 = c["x"].copy()
        x2[c["i"]] *= 1 + c["u"]
        g = lambda z: power_law(z, c["a"]) / z[c["i"]]
        return g(x2) < g(c["x"]), f"alpha_i={c['a'][c['i']]:.3g}"

    return gen, chk


@prop("O4", "Sec 5.2, concavity claim", "alpha_i < 1 => d2f/dx_i2 < 0 (second finite difference)")
def _():
    def gen(r):
        n = g_dims(r, 1, 4)
        return dict(x=g_pos(r, n, 0.5, 10), i=0, a=r.uniform(0.05, 0.95, n))

    def chk(c):
        h = 1e-3 * c["x"][c["i"]]
        xp, xm = c["x"].copy(), c["x"].copy()
        xp[c["i"]] += h
        xm[c["i"]] -= h
        f = lambda z: power_law(z, c["a"])
        return f(xp) - 2 * f(c["x"]) + f(xm) < 0, ""

    return gen, chk


@prop("O5", "Sec 5.2 'invest in the weakest first' (equal exponents)", "equal alphas: argmax_i df/dx_i = argmin_i x_i")
def _():
    def gen(r):
        n = g_dims(r, 2, 6)
        return dict(x=g_pos(r, n, 0.1, 10), a=np.full(n, float(r.uniform(0.05, 2))))

    def chk(c):
        m = c["a"] * power_law(c["x"], c["a"]) / c["x"]
        return int(np.argmax(m)) == int(np.argmin(c["x"])), ""

    return gen, chk


@prop("O6", "Sec 5.6 last sentence / Sec 5.4 'smallest alpha-weighted value'", "(as written) unequal alphas: argmax_i df/dx_i = argmin_i x_i")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), a=r.uniform(0.05, 2, n))

    def chk(c):
        m = c["a"] * power_law(c["x"], c["a"]) / c["x"]
        return int(np.argmax(m)) == int(np.argmin(c["x"])), f"argmax marginal={int(np.argmax(m))} argmin x={int(np.argmin(c['x']))}"

    return gen, chk


@prop("O7", "Sec 1.1 contribution 3 ('weakest relative to its weight')", "unequal alphas: argmax_i df/dx_i = argmin_i x_i/alpha_i")
def _():
    def gen(r):
        n = g_dims(r, 2, 5)
        return dict(x=g_pos(r, n, 0.1, 10), a=r.uniform(0.05, 2, n))

    def chk(c):
        m = c["a"] * power_law(c["x"], c["a"]) / c["x"]
        return int(np.argmax(m)) == int(np.argmin(c["x"] / c["a"])), ""

    return gen, chk


@prop("O8", "Sec 5.5 numeric illustration", "x=(8,7,9,2,6), a_i=0.2: f=5.53, df/dx_4=0.553, df/dx_3=0.123, ratio 4.5 (single deterministic case)")
def _():
    def gen(r):
        return dict(x=np.array([8, 7, 9, 2, 6.0]), a=np.full(5, 0.2))

    def chk(c):
        f = power_law(c["x"], c["a"])
        m4, m3 = 0.2 * f / 2, 0.2 * f / 9
        ok = abs(f - 5.53) < 0.005 and abs(m4 - 0.553) < 0.0005 and abs(m3 - 0.123) < 0.0005 and abs(m4 / m3 - 4.5) < 0.05
        return ok, f"recomputed f={f:.4f}, df/dx_4={m4:.4f}, df/dx_3={m3:.4f}, ratio={m4/m3:.3f}"

    return gen, chk


# ---- Paper 2: volume factorization, Fisher power law, axiom recovery -------

_NOISE = {  # name -> (d/dz log p, p, I_p)
    "gauss": (lambda z: -z, lambda z: np.exp(-z * z / 2) / np.sqrt(2 * np.pi), 1.0),
    "logistic": (lambda z: -np.tanh(z / 2), lambda z: 0.25 / np.cosh(z / 2) ** 2, 1.0 / 3.0),
}

def fisher_numeric(theta, q, sigma, noise):
    """E[score^2] by quadrature, score = d/dtheta log p((y-theta^q)/sigma) by central difference."""
    dlogp, p, _ = _NOISE[noise]
    h = 1e-6 * theta
    zmax = 12.0 if noise == "gauss" else 30.0  # keep p() above float underflow; tail mass is negligible
    _Z = np.linspace(-zmax, zmax, 60001)
    y = theta**q + sigma * _Z  # y such that z = _Z at the true theta
    ll = lambda t: np.log(p((y - t**q) / sigma))
    score = (ll(theta + h) - ll(theta - h)) / (2 * h)
    return float(np.trapezoid(score**2 * p(_Z), _Z))


def _chan(r):
    n = g_dims(r, 2, 5)
    return dict(th=g_pos(r, n, 0.2, 5), q=r.uniform(1.1, 3.5, n), s=g_pos(r, n, 0.2, 5), I=r.uniform(0.2, 3, n))


@prop("V1", "Thm 1 (Volume factorization)", "diagonal g: sqrt(det g) = prod sqrt(g_ii)")
def _():
    def gen(r):
        return dict(g=g_pos(r, g_dims(r, 1, 6), 1e-3, 1e3))

    def chk(c):
        return close(np.sqrt(np.linalg.det(np.diag(c["g"]))), np.prod(np.sqrt(c["g"])), 1e-9), ""

    return gen, chk


@prop("F1", "Prop fisher", "Gaussian/logistic location channel: g_ii = I_p q^2 theta^(2(q-1)) / sigma^2 (quadrature of the score)")
def _():
    def gen(r):
        return dict(th=float(g_pos(r, 1, 0.3, 4)[0]), q=float(r.uniform(1.1, 3.5)), s=float(g_pos(r, 1, 0.3, 4)[0]),
                    noise=str(r.choice(list(_NOISE))))

    def chk(c):
        want = _NOISE[c["noise"]][2] * c["q"] ** 2 * c["th"] ** (2 * (c["q"] - 1)) / c["s"] ** 2
        got = fisher_numeric(c["th"], c["q"], c["s"], c["noise"])
        return close(got, want, 1e-4), f"{c['noise']}: quadrature={got!r} formula={want!r}"

    return gen, chk


def _E(c, th=None):  # E = sqrt(det g) = prod sqrt(c_i) th_i^alpha_i
    th = c["th"] if th is None else th
    ci = c["I"] * c["q"] ** 2 / c["s"] ** 2
    return float(np.prod(np.sqrt(ci) * th ** (c["q"] - 1)))


@prop("AR1", "Prop axioms (1) zero-collapse", "q_i>1: g_ii(theta_i)->0 and E->0 as theta_i->0 (theta_i=1e-12 vs 1e-3)")
def _():
    def chk(c):
        i = 0
        lo, hi = c["th"].copy(), c["th"].copy()
        lo[i], hi[i] = 1e-12, 1e-3
        want = _E(c) * (1e-12 / c["th"][i]) ** (c["q"][i] - 1)  # exact power-law decay of E in theta_i
        return _E(c, lo) < _E(c, hi) and close(_E(c, lo), want, 1e-9), ""

    return _chan, chk


@prop("AR2", "Prop axioms (1) + Sec 4.3 remark", "q_i=1 (linear channel): g_ii is constant, so there is NO zero-collapse", kind="refutation")
def _():
    def gen(r):
        c = _chan(r)
        c["q"][0] = 1.0
        return c

    def chk(c):  # violation of 'E collapses' = E does not shrink as theta_0 -> 0
        lo = c["th"].copy()
        lo[0] = 1e-12
        return not close(_E(c, lo), _E(c), 1e-6), ""

    return gen, chk


@prop("AR3", "Prop axioms (3) monotonicity", "dE/dtheta_i > 0 for theta_i>0 (alpha_i = q_i-1 > 0)")
def _():
    def chk(c):
        up = c["th"].copy()
        up[0] *= 1.05
        return _E(c, up) > _E(c), ""

    return _chan, chk


@prop("AR4", "Prop axioms (4) homogeneity", "E(lam*theta) = lam^(sum alpha_i) E(theta)")
def _():
    def gen(r):
        c = _chan(r)
        c["lam"] = float(g_pos(r, 1, 0.1, 10)[0])
        return c

    def chk(c):
        return close(_E(c, c["lam"] * c["th"]), c["lam"] ** np.sum(c["q"] - 1) * _E(c), 1e-9), ""

    return gen, chk


@prop("AR5", "Prop axioms (5) separability", "E = prod h_i(theta_i), h_i = sqrt(g_ii); E from det of the diagonal metric matches")
def _():
    def chk(c):
        g = c["I"] * c["q"] ** 2 * c["th"] ** (2 * (c["q"] - 1)) / c["s"] ** 2
        return close(np.sqrt(np.linalg.det(np.diag(g))), _E(c), 1e-9), ""

    return _chan, chk


# ---- Paper 3: Zero-Collapse and O-Ring Inversion -----------------------------


@prop("P3Z", "Paper 3 Prop zero (Zero-Collapse)", "x_j = 0 exactly (alpha_j>0) => f(x) = 0 whatever the other x_i")
def _():
    def gen(r):
        n = g_dims(r, 2, 6)
        x = g_pos(r, n, 1e-3, 1e6)
        x[int(r.integers(n))] = 0.0
        return dict(x=x, a=r.uniform(0.01, 3, n), k=float(g_pos(r, 1)[0]))

    return gen, lambda c: (power_law(c["x"], c["a"], c["k"]) == 0.0, "")


@prop("P3Z2", "Paper 3 Prop zero, alpha_j<0", "x_j = 0 with alpha_j<0: f is not 0 (inf/nan) -- Prop assumes alpha>0", kind="refutation")
def _():
    def gen(r):
        n = g_dims(r, 2, 4)
        a = r.uniform(0.1, 2, n)
        a[0] = -float(r.uniform(0.1, 2))
        x = g_pos(r, n, 0.1, 10)
        x[0] = 0.0
        return dict(x=x, a=a)

    def chk(c):
        with np.errstate(all="ignore"):
            return power_law(c["x"], c["a"]) == 0.0, ""

    return gen, chk


@prop("P3O", "Paper 3 Prop inversion", "alpha_i = alpha_j, x_i < x_j => df/dx_i > df/dx_j (analytic marginals, x>0)")
def _():
    def gen(r):
        n = g_dims(r, 2, 6)
        a = np.full(n, float(r.uniform(0.05, 2)))
        a[2:] = r.uniform(0.05, 2, n - 2)  # other dims arbitrary
        x = g_pos(r, n, 0.1, 10)
        return dict(x=x, a=a)

    def chk(c):
        x, a = c["x"], c["a"]
        i, j = (0, 1) if x[0] < x[1] else (1, 0)
        m = a * power_law(x, a) / x
        return m[i] > m[j], ""

    return gen, chk


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------


def _size(case):
    """Crude shrink key: fewer dimensions, then smaller log-magnitudes."""
    n = max((len(v) for v in case.values() if isinstance(v, np.ndarray)), default=1)
    mag = sum(float(np.sum(np.abs(np.log(np.abs(v) + 1e-300)))) for v in case.values() if isinstance(v, np.ndarray))
    return (n, mag)


def _fmt(case):
    return {k: (np.round(v, 4).tolist() if isinstance(v, np.ndarray) else (round(v, 4) if isinstance(v, float) else v))
            for k, v in case.items()}


def run_property(p, trials, seed):
    rng = np.random.default_rng(seed)
    n_tested = n_viol = 0
    best = None
    for _ in range(1 if p["id"] == "O8" else trials):
        case = p["gen"](rng)
        ok, detail = p["check"](case)
        n_tested += 1
        if not ok:
            n_viol += 1
            if best is None or _size(case) < best[0]:
                best = (_size(case), case, detail)
    if p["kind"] == "universal":
        status = "PASS" if n_viol == 0 else "FAIL"
    else:
        status = "PASS" if n_viol > 0 else "FAIL"
    return dict(id=p["id"], ref=p["ref"], statement=p["statement"], kind=p["kind"], status=status, trials=n_tested,
                violations=n_viol, counterexample=None if best is None else dict(case=_fmt(best[1]), detail=best[2]))


def run_all(trials=2000, seed=20261203):
    return [run_property(p, trials, seed + i) for i, p in enumerate(PROPS)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--json-out")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    results = run_all(args.trials, args.seed)
    for r in results:
        extra = ""
        if r["kind"] == "refutation":
            extra = f"  (witness in {r['violations']}/{r['trials']} trials)"
        elif r["violations"]:
            extra = f"  ({r['violations']}/{r['trials']} counterexamples)"
        print(f"{r['status']}  {r['id']:<4} [{r['ref']}] {r['statement']}{extra}")
        if r["counterexample"]:
            label = "witness" if r["kind"] == "refutation" else "counterexample"
            print(f"        {label}: {r['counterexample']['case']}  {r['counterexample']['detail']}")
    npass = sum(r["status"] == "PASS" for r in results)
    nfail = len(results) - npass
    print(f"\n{npass} PASS, {nfail} FAIL of {len(results)} properties ({args.trials} trials each, seed {args.seed})")
    if args.json_out:
        with open(args.json_out, "w") as fh:
            json.dump(dict(trials=args.trials, seed=args.seed, passed=npass, failed=nfail, results=results), fh, indent=2)
    return 1 if (args.strict and nfail) else 0


if __name__ == "__main__":
    sys.exit(main())
