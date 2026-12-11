"""Period life-table construction (single-age and abridged)."""
import numpy as np, pandas as pd


def a0_andreev_kingkade(m0, sex):
    """Infant separation factor (Andreev & Kingkade 2015, as used by the Human Mortality Database)."""
    if sex == "m":
        return 0.14929 - 1.99545 * m0 if m0 < 0.02300 else (0.02832 + 3.26201 * m0 if m0 < 0.08307 else 0.29915)
    return 0.14903 - 2.05527 * m0 if m0 < 0.01724 else (0.04667 + 3.88089 * m0 if m0 < 0.06891 else 0.31411)


def single_age(mx, sex):
    """mx: array for ages 0..100+ (last is open). Returns DataFrame with qx, lx, dx, Lx, Tx, ex."""
    mx = np.asarray(mx, float)
    n = len(mx)
    ax = np.full(n, 0.5)
    ax[0] = a0_andreev_kingkade(mx[0], sex)
    qx = mx / (1 + (1 - ax) * mx)
    qx[-1] = 1.0
    lx = np.empty(n); lx[0] = 1.0
    for i in range(1, n):
        lx[i] = lx[i - 1] * (1 - qx[i - 1])
    dx = lx * qx
    Lx = lx - (1 - ax) * dx
    Lx[-1] = lx[-1] / mx[-1]
    Tx = Lx[::-1].cumsum()[::-1]
    return pd.DataFrame(dict(age=np.arange(n), mx=mx, ax=ax, qx=qx, lx=lx, dx=dx, Lx=Lx, Tx=Tx, ex=Tx / lx))


def abridged(mx, starts, sex):
    """Abridged table from grouped rates; last group open. ax = n/2 except ages 0 and 1-4."""
    mx = np.asarray(mx, float); starts = list(starts)
    n = np.array([starts[i + 1] - starts[i] for i in range(len(starts) - 1)] + [np.inf])
    ax = n / 2
    ax[0] = a0_andreev_kingkade(mx[0], sex)
    ax[1] = 1.5
    qx = np.where(np.isinf(n), 1.0, n * mx / (1 + (n - ax) * mx))
    lx = np.empty(len(mx)); lx[0] = 1.0
    for i in range(1, len(mx)):
        lx[i] = lx[i - 1] * (1 - qx[i - 1])
    dx = lx * qx
    Lx = np.where(np.isinf(n), lx / mx, n * lx - (n - ax) * dx)
    Tx = Lx[::-1].cumsum()[::-1]
    return pd.DataFrame(dict(age=starts, n=n, mx=mx, qx=qx, lx=lx, Lx=Lx, ex=Tx / lx))


def scale_to_e0(mx, sex, target, lo=0.5, hi=3.0):
    """Find k so that the table from k*mx has e0 == target (bisection)."""
    for _ in range(100):
        k = (lo + hi) / 2
        e0 = single_age(k * np.asarray(mx), sex).ex[0]
        lo, hi = (k, hi) if e0 > target else (lo, k)
    return (lo + hi) / 2
