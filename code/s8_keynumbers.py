"""S8: key numbers for the report (read from stage outputs) + an independent recomputation that does not import
lifetable.py / actuarial.py / rules.py: it rebuilds the C1 life table from census_single_age.csv with its own code,
re-derives the calibration factor by bisection, and computes annuities by explicit loops."""
import os, json
import numpy as np, pandas as pd
from common import PROC, TAB, RAW, Checker


def key_numbers():
    I = pd.read_csv(os.path.join(TAB, "implied_rates_national.csv")).set_index(["sex", "age"])
    M = pd.read_csv(os.path.join(TAB, "multipliers_national.csv"))
    R7 = pd.read_csv(os.path.join(TAB, "s7_robustness.csv"))
    O = pd.read_csv(os.path.join(TAB, "s7_observed_net_rates.csv")).dropna(subset=["net_r"])
    T = pd.read_csv(os.path.join(TAB, "s6_three_regimes.csv")).set_index("age")
    D = pd.read_csv(os.path.join(TAB, "s6_dependants.csv"))
    RR = pd.read_csv(os.path.join(TAB, "s6_retirement.csv"))
    PR = pd.read_csv(os.path.join(TAB, "s6_provinces.csv"))
    k = {}
    for s in "mf":
        for a in [0, 20, 40, 60, 75, 85, 90]:
            k[f"implied_B1_{s}_{a}"] = I.loc[(s, a), "implied_r_B1"]
        k[f"no_root_min_age_{s}"] = int(I.loc[s][I.loc[s].implied_r_B1.isna()].index.min())
        q = M[(M.sex == s) & np.isclose(M.r, 0.01)].set_index("age")
        for a in [0, 20, 40, 50, 60, 75]:
            k[f"B1_r1_{s}_{a}"] = q.loc[a, "B1_lifetime"]; k[f"B3_r1_{s}_{a}"] = q.loc[a, "B3_worklife"]
        k[f"B1_rm2_{s}_20"] = M[(M.sex == s) & np.isclose(M.r, -0.02) & (M.age == 20)].B1_lifetime.values[0]
        k[f"B3_cross_r1_{s}"] = int(R7[(R7.variant == "C1") & (R7.sex == s)].B3_cross_age_r1.values[0])
        k[f"robust_imp20_min_{s}"] = R7[R7.sex == s].imp20.min()
        z = RR[RR.sex == s]
        k[f"ret_cross_old_{s}"] = int(z[z.B2_old < z.statutory].age.min()); k[f"ret_cross_new_{s}"] = int(z[z.B2_new < z.statutory].age.min())
        p = PR[(PR.region != "全国") & (PR.sex == s)]
        li, lm = np.log(p.urban_income), np.log(p.B1_age30)
        k[f"prov_income_share_{s}"] = (np.var(li) + np.cov(li, lm, bias=True)[0, 1]) / np.var(li + lm)
        k[f"prov_B1_age30_min_{s}"] = p.B1_age30.min(); k[f"prov_B1_age30_max_{s}"] = p.B1_age30.max()
    k["obs_net_min"], k["obs_net_max"] = O.net_r.min(), O.net_r.max()
    k["tort_ratio_20"], k["state_ratio_80"], k["work_ratio_75"] = T.loc[20, "tort_ratio"], T.loc[80, "state_ratio"], T.loc[75, "work_injury_ratio"]
    k["award_stat_20"], k["award_act_20_m"] = T.loc[20, "tort"], T.loc[20, "actuarial_B1"]
    k["dep_mother75_ratio"] = D[(D.kind.str.contains("父母")) & (D.dep_age == 75)].ratio.values[0]
    k["dep_child0_ratio"] = D[(D.kind == "未成年子女") & (D.dep_age == 0)].ratio.values[0]
    return k


def independent(k):
    """Rebuild C1 from census counts with separate code; recompute a subset of key numbers."""
    cs = pd.read_csv(os.path.join(PROC, "census_single_age.csv")); nat = cs[cs.area == "全国"].sort_values("age")
    target = {"m": 75.37, "f": 80.88}

    def table(mx, s):
        m0 = mx[0]
        a0 = (0.14929 - 1.99545 * m0 if s == "m" else 0.14903 - 2.05527 * m0)  # valid for m0 < 0.017
        lx = [1.0]; Lsum = 0.0
        for i, m in enumerate(mx[:-1]):
            ax = a0 if i == 0 else 0.5
            q = m / (1 + (1 - ax) * m)
            Lsum += lx[-1] - (1 - ax) * lx[-1] * q
            lx.append(lx[-1] * (1 - q))
        Lsum += lx[-1] / mx[-1]
        return np.array(lx), Lsum  # e0 = Lsum since l0 = 1

    out = {}
    for s in "mf":
        raw = (nat["d_" + s] / nat["pop_" + s]).values
        lo, hi = 1.0, 2.0
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if table(mid * raw, s)[1] > target[s] else (lo, mid)
        mx = mid * raw; lx, _ = table(mx, s)

        def ann(x, r):
            pv, surv = 0.0, 1.0
            for t in range(x, 300):
                a = min(t, 100)
                pv += surv * (1 + r) ** -(t - x)
                surv *= (lx[a + 1] / lx[a]) if a < 100 else np.exp(-mx[100])
            return pv

        for a in [0, 20, 40, 60, 75]:
            out[f"B1_r1_{s}_{a}"] = ann(a, 0.01)
        stat = lambda x: 5 if x >= 75 else (20 - (x - 60) if x >= 60 else 20)
        for a in [20, 60, 75]:
            lo_r, hi_r = -0.04, 1.0
            for _ in range(100):
                mid_r = (lo_r + hi_r) / 2
                lo_r, hi_r = (mid_r, hi_r) if ann(a, mid_r) > stat(a) else (lo_r, mid_r)
            out[f"implied_B1_{s}_{a}"] = mid_r
    inc = 56502
    out["award_act_20_m"] = out["B1_r1_m_20"] * inc
    out["tort_ratio_20"] = 20 * inc / out["award_act_20_m"]
    return out


def main():
    ck = Checker("S8 关键数字与独立复核")
    k = key_numbers()
    pd.Series(k, name="value").rename_axis("key").to_csv(os.path.join(TAB, "key_numbers.csv"))
    ind = independent(k)
    worst = 0
    for key, v in ind.items():
        rel = abs(v - k[key]) / max(abs(k[key]), 1e-9)
        tol = 2e-3 if key.startswith("implied") else 1e-3
        ok = rel < tol or abs(v - k[key]) < 2e-4
        worst = max(worst, rel)
        ck.check(f"独立复核 {key}", ok, f"报告 {k[key]:.6g} vs 独立 {v:.6g}")
    return ck.close()
