"""Actuarial present values on a period life table.

Convention: one payment of 1 (the annual income) at the start of each year the person would have been alive,
starting at the age of death/injury x ("annuity-due"). Net rate r = discount rate minus income growth, so
v = 1/(1+r). Beyond the open age group (100+) mortality is held at the force m_100 (geometric tail).
Optional weights w(age) (e.g. employment probability) multiply each payment.
"""
import numpy as np
from scipy.optimize import brentq


def annuity(lx, mx_last, x, r, end=None, weights=None):
    lx = np.asarray(lx, float); top = len(lx) - 1
    v = 1.0 / (1.0 + r)
    stop = top if end is None else min(end, top + 1)
    ages = np.arange(x, min(stop, top + 1))
    w = np.ones(len(lx)) if weights is None else np.asarray(weights, float)
    pv = np.sum(lx[ages] / lx[x] * v ** (ages - x) * w[ages])
    if end is None or end > top:
        # tail from age `top` onward with constant force mx_last
        p = np.exp(-mx_last)
        n_tail = np.inf if end is None else end - top
        q = p * v
        geo = 1 / (1 - q) if np.isinf(n_tail) else (1 - q ** n_tail) / (1 - q)
        pv += lx[top] / lx[x] * v ** (top - x) * w[top] * geo
    return float(pv)


def implied_rate(lx, mx_last, x, target, end=None, lo=-0.04, hi=1.0):
    """Net rate r such that annuity(x, r) == target; NaN if no root in [lo, hi]."""
    f = lambda r: annuity(lx, mx_last, x, r, end) - target
    try:
        return brentq(f, lo, hi, xtol=1e-10)
    except ValueError:
        return np.nan


def mc_annuity(lx, mx_last, x, r, n=200_000, seed=1, end=None):
    """Independent Monte-Carlo check: simulate the number of payments K (years survived incl. year 0)."""
    rng = np.random.default_rng(seed)
    lx = np.asarray(lx, float); top = len(lx) - 1
    surv = lx[x:] / lx[x]
    # P(K >= k) = surv[k-1]; draw K by inverse transform over the table, tail geometric
    u = rng.random(n)
    k = np.searchsorted(-surv, -u, side="left")  # number of table ages with surv >= u
    beyond = k >= len(surv)
    if beyond.any():
        p = np.exp(-mx_last)
        extra = rng.geometric(1 - p, beyond.sum())
        k = k.astype(float); k[beyond] = len(surv) - 1 + extra
    if end is not None:
        k = np.minimum(k, end - x)
    v = 1 / (1 + r)
    pv = (1 - v ** k) / (1 - v) if r != 0 else k
    return float(pv.mean()), float(pv.std() / np.sqrt(n))
