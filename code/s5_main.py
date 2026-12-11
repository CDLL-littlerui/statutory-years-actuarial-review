"""S5: main analysis — statutory years vs actuarial multipliers, and the implied net discount rate.

Benchmarks (what the lost "annual per-capita disposable income" stream is taken to cover):
  B1 lifetime      : every year the deceased would have lived (per-capita income accrues to all ages)
  B2 to_retirement : until the new statutory retirement age (male 63, female 58)
  B3 worklife      : every year alive, weighted by the census employment rate at that age (long form, 2020)
Net rate r = discount rate - income growth.
"""
import os, re, json
import numpy as np, pandas as pd
from common import PROC, TAB, RAW, Checker
from rules import statutory_years
from actuarial import annuity, implied_rate

RATES = [-0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 0.04, 0.05]
RET = {"m": 63, "f": 58}


def employment_rates():
    """Employed (long-form table 4-3) / population (long-form table 1-4), by 5-year group and sex -> single ages."""
    cen = os.path.join(RAW, "census2020")
    emp = pd.read_excel(os.path.join(cen, "B0403.xls"), header=None)
    pop = pd.read_excel(os.path.join(cen, "B0104.xls"), header=None)
    # population by single age (long form)
    P = {}
    for _, r in pop.iterrows():
        a = str(r[0]).replace(" ", "")
        if re.fullmatch(r"\d+", a) or a.startswith("100"):
            P[100 if a.startswith("100") else int(a)] = (float(r[2]), float(r[3]))
    # employed: blocks 合计 / 男 / 女
    block, E = None, {"m": {}, "f": {}}
    for _, r in emp.iterrows():
        a = str(r[0]).replace(" ", "").replace("　", "")
        if a in ("男", "女"):
            block = {"男": "m", "女": "f"}[a]
        elif block and "岁" in a:
            lo = int(re.findall(r"\d+", a)[0])
            hi = int(re.findall(r"\d+", a)[1]) if "-" in a else 100
            E[block][(lo, hi)] = float(r[1])
    w = {s: np.zeros(101) for s in "mf"}
    for i, s in enumerate("mf"):
        for (lo, hi), n_emp in E[s].items():
            denom = sum(P[a][i] for a in range(lo, hi + 1) if a in P)
            w[s][lo:hi + 1] = n_emp / denom
    return w, E


def implied_rate_w(lx, ml, x, target, w, lo=-0.03, hi=1.0):
    from scipy.optimize import brentq
    f = lambda r: annuity(lx, ml, x, r, weights=w) - target
    try:
        return brentq(f, lo, hi, xtol=1e-10)
    except ValueError:
        return np.nan


def main():
    ck = Checker("S5 主分析：乘数与隐含贴现率")
    LT = pd.read_csv(os.path.join(PROC, "life_tables.csv"))
    w, E = employment_rates()
    pd.DataFrame({"age": range(101), "emp_m": w["m"], "emp_f": w["f"]}).to_csv(os.path.join(PROC, "employment_rates.csv"), index=False)
    ck.check("就业率在 [0,1] 内，16 岁以下为 0", all(((w[s] >= 0) & (w[s] <= 1)).all() and (w[s][:16] == 0).all() for s in "mf"),
             f"男 25–29 岁 {w['m'][27]:.2f}，女 {w['f'][27]:.2f}；男 65+ {w['m'][70]:.2f}")
    rows, imp = [], []
    for s in "mf":
        g = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].sort_values("age")
        lx, ml = g.lx.values, g.mx.values[-1]
        for x in range(0, 101):
            for r in RATES:
                rows.append(dict(sex=s, age=x, r=r, statutory=statutory_years(x),
                                 B1_lifetime=annuity(lx, ml, x, r),
                                 B2_to_retirement=annuity(lx, ml, x, r, end=RET[s]) if x < RET[s] else 0.0,
                                 B3_worklife=annuity(lx, ml, x, r, weights=w[s])))
            imp.append(dict(sex=s, age=x, statutory=statutory_years(x), e_x=g.ex.values[x],
                            implied_r_B1=implied_rate(lx, ml, x, statutory_years(x)),
                            # search B3 on [-3%, 100%]; NaN = no root there (benchmark below statute even at -3%)
                            implied_r_B3=implied_rate_w(lx, ml, x, statutory_years(x), w[s])))
    M = pd.DataFrame(rows); I = pd.DataFrame(imp)
    M.to_csv(os.path.join(TAB, "multipliers_national.csv"), index=False)
    I.to_csv(os.path.join(TAB, "implied_rates_national.csv"), index=False)

    # --- checks ---
    for b in ["B1_lifetime", "B2_to_retirement", "B3_worklife"]:
        mono = M.sort_values("r").groupby(["sex", "age"])[b].apply(lambda v: (np.diff(v.values) <= 1e-12).all()).all()
        ck.check(f"{b}：随净贴现率单调不增", mono)
    ck.check("B2、B3 均不超过 B1", ((M.B2_to_retirement <= M.B1_lifetime + 1e-9) & (M.B3_worklife <= M.B1_lifetime + 1e-9)).all())
    # independent recomputation from qx with an explicit loop to age 250 (no lx, no closed-form tail)
    rng = np.random.default_rng(2026)
    worst = 0
    for _ in range(10):
        s = rng.choice(["m", "f"]); x = int(rng.integers(0, 95)); r = float(rng.choice(RATES)); b = rng.choice(["B1", "B2", "B3"])
        g = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].sort_values("age")
        q = np.r_[g.qx.values[:-1], np.full(150, 1 - np.exp(-g.mx.values[-1]))]
        wt = np.r_[w[s], np.full(150, w[s][-1])]
        end = RET[s] if b == "B2" else len(q)
        if b == "B2" and x >= RET[s]:
            continue
        pv, surv = 0.0, 1.0
        for t in range(x, end):
            pv += surv * (1 + r) ** -(t - x) * (wt[t] if b == "B3" else 1)
            surv *= 1 - q[t]
        col = {"B1": "B1_lifetime", "B2": "B2_to_retirement", "B3": "B3_worklife"}[b]
        ours = M[(M.sex == s) & (M.age == x) & (np.isclose(M.r, r))][col].values[0]
        worst = max(worst, abs(ours - pv) / pv)
    ck.check("10 个随机抽取的数值用独立代码路径重算一致（相对差<1e-4）", worst < 1e-4, f"最大相对差 {worst:.2e}")
    # implied rate round trip
    bad = 0
    for _, rr in I.dropna(subset=["implied_r_B1"]).iterrows():
        g = LT[(LT.area == "全国") & (LT.sex == rr.sex) & (LT.version == "C1")].sort_values("age")
        bad += abs(annuity(g.lx.values, g.mx.values[-1], int(rr.age), rr.implied_r_B1) - rr.statutory) > 1e-6
    ck.check("B1 隐含净贴现率全部回代成立", bad == 0, f"{I.implied_r_B1.notna().sum()} 个年龄×性别")
    # No root in [-4%, 100%] means the statute exceeds the lifetime annuity even at r = -4% (over-compensation).
    na = I[I.implied_r_B1.isna()]
    expl = all(annuity(LT[(LT.area == "全国") & (LT.sex == r.sex) & (LT.version == "C1")].sort_values("age").lx.values,
                       LT[(LT.area == "全国") & (LT.sex == r.sex) & (LT.version == "C1")].sort_values("age").mx.values[-1],
                       int(r.age), -0.04) < r.statutory for _, r in na.iterrows())
    ck.check("B1 无解的情形全部为 91 岁以上，且均因法定 5 年 > r=-4% 时的终身年金（即赔多）",
             (na.age >= 91).all() and expl, f"无解 {len(na)} 个，年龄 {na.age.min() if len(na) else '-'}–{na.age.max() if len(na) else '-'}")
    # headline numbers
    k = M[np.isclose(M.r, 0.01)].set_index(["sex", "age"])
    for s in "mf":
        print(s, " ".join(f"{a}:{k.loc[(s, a), 'B1_lifetime']:.1f}/{k.loc[(s, a), 'B3_worklife']:.1f}" for a in [0, 20, 40, 50, 60, 75]))
    print(I[I.age.isin([0, 20, 40, 50, 60, 65, 70, 74, 75, 80, 85, 90])].round(4).to_string(index=False))
    return ck.close()
