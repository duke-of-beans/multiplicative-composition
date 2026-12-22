"""
marginal_inversion_check.py -- numpy-only regression checks for the O-Ring
marginal inversion as stated in Paper 1 v2 (Section 5) and
research/UNIT_INVARIANCE_THEOREM.md section 4.3.

The paper used to claim that marginal returns are "steepest when x_i is
smallest". That is only true when the exponents are equal. The exact statement
is that, at a common point, d f / d x_i = f * alpha_i / x_i shares the factor f,
so the marginals are ordered exactly as alpha_i / x_i. These checks pin that
down and give an explicit counterexample to the "smallest x" heuristic.

Each check prints PASS/FAIL. Exit code 1 if any check fails. Run:
    python3 data/tests/marginal_inversion_check.py
"""
import sys

import numpy as np

ok = True


def report(tag, cond, msg):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {tag}  {msg}")


def f(x, alpha):
    return float(np.prod(np.asarray(x, float) ** np.asarray(alpha, float)))


def marginals(x, alpha):
    x = np.asarray(x, float)
    alpha = np.asarray(alpha, float)
    fv = f(x, alpha)
    return fv * alpha / x


rng = np.random.default_rng(20261222)

# M1: with random unequal exponents, argmax marginal == argmax alpha_i / x_i.
m1 = True
for _ in range(1000):
    n = rng.integers(2, 6)
    xs = rng.uniform(0.2, 5.0, n)
    al = rng.uniform(0.05, 3.0, n)
    m1 &= int(np.argmax(marginals(xs, al))) == int(np.argmax(al / xs))
report("M1", m1, "argmax d f/d x_i == argmax alpha_i / x_i over 1000 random unequal-exponent draws")

# M2: equal exponents reduce the rule to the weakest dimension.
m2 = True
for _ in range(200):
    n = rng.integers(2, 6)
    xs = rng.uniform(0.2, 5.0, n)
    al = np.full(n, 0.7)
    m2 &= int(np.argmax(marginals(xs, al))) == int(np.argmin(xs))
report("M2", m2, "with equal exponents, argmax marginal == argmin x_i")

# M3: explicit counterexample to the old "smallest x" claim. Here x_0 = 1 < 2 = x_1
# but alpha_1 / x_1 is far larger, so the marginal is largest at the NON-smallest
# dimension. The old wording would have named the wrong dimension.
xs = np.array([1.0, 2.0])
al = np.array([0.1, 3.0])
mg = marginals(xs, al)
report("M3", int(np.argmin(xs)) == 0 and int(np.argmax(mg)) == 1,
       f"smallest x is dim 0 but largest marginal is dim 1 (marginals {mg.round(3).tolist()})")

# M4: the sign of d/dx (df/dx) is governed by alpha_i alone (from C7):
# alpha_i > 1 => df/dx_i increasing in x_i; alpha_i < 1 => decreasing.
xs = rng.uniform(0.5, 3.0, 3)
k = 1.0
for a, want_sign in [(2.0, 1), (0.5, -1)]:
    x0 = xs[0]
    others = np.prod(xs[1:] ** np.array([0.5, 0.5]))
    d1 = lambda t: k * a * t ** (a - 1) * others
    h = 1e-6
    slope = (d1(x0 + h) - d1(x0 - h)) / (2 * h)
    report(f"M4 alpha={a}", int(np.sign(slope)) == want_sign,
           f"d/dx (df/dx) sign {int(np.sign(slope))} (concave when alpha<1, convex when alpha>1)")

# M5: the binding-constraint rule is budget-consistent -- a small equal-cost
# investment raises f most where alpha_i / x_i is largest.
xs = np.array([0.2, 1.0, 1.0])
al = np.array([2.0, 1.0, 1.0])
base = f(xs, al)
step = 1e-4
gains = []
for i in range(len(xs)):
    xt = xs.copy()
    xt[i] += step
    gains.append((f(xt, al) - base) / step)
report("M5", int(np.argmax(gains)) == int(np.argmax(al / xs)),
       f"equal-cost unit investment raises f most at argmax alpha_i/x_i (gains {np.round(gains, 4).tolist()})")

sys.exit(0 if ok else 1)
