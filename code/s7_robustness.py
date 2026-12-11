"""S7: uncertainty and robustness.
(A) Observed net rates r = (1+i)/(1+g) - 1 from year-end 10-year government bond yields i and nominal growth g of
    urban per-capita disposable income (years where both are available).
(B) Mortality variants: raw census (no correction), C1 (main), C2 (correction at ages 0 and 60+ only),
    WHO 2019 China table, and a cohort variant with 1.5%/yr future mortality improvement on C1.
(C) Payment timing: annuity-immediate (end-of-year payments) instead of annuity-due.
For each variant we re-test the four headline findings."""
import os, json
import numpy as np, pandas as pd
from scipy.optimize import brentq
from common import PROC, TAB, RAW, Checker
from rules import statutory_years
from lifetable import single_age
from actuarial import annuity

RET = {"m": 63, "f": 58}


def who_single(sex):
    d = json.load(open(os.path.join(RAW, "other", "who_gho_chn_2019.json")))
    q = {}
    for x in d["LIFE_0000000030"]:
        if x["Dim1"] != {"m": "SEX_MLE", "f": "SEX_FMLE"}[sex]:
            continue
        lab = x["Dim2"].replace("AGEGROUP_", "")
        lo = 0 if lab in ("AGELT1", "YEARSLT1") else int("".join(c for c in lab.split("-")[0] if c.isdigit()))
        q[lo] = x["NumericValue"]
    # open group 85+: constant force 1/e85 from WHO's own life expectancy at 85
    e85 = [x["NumericValue"] for x in d["LIFE_0000000035"]
           if x["Dim1"] == {"m": "SEX_MLE", "f": "SEX_FMLE"}[sex] and "85" in x["Dim2"]][0]
    starts = sorted(q)
    mu = np.zeros(101)
    for i, a in enumerate(starts):
        if i + 1 == len(starts):
            mu[a:] = 1.0 / e85
            break
        n = starts[i + 1] - a
        mu[a:a + n] = -np.log(1 - q[a]) / n
    return mu  # piecewise-constant force by single age


def lx_from_mx(mx):
    lx = np.exp(-np.r_[0, np.cumsum(mx[:-1])])
    return lx, mx[-1]


def annuity_cohort(mx_period, x, r, improve, weights=None, horizon=150):
    """Cohort annuity: mortality at age x+t is mx(x+t)*(1-improve)^t."""
    pv, surv = 0.0, 1.0
    for t in range(horizon):
        a = min(x + t, 100)
        w = 1.0 if weights is None else weights[a]
        pv += surv * (1 + r) ** -t * w
        surv *= np.exp(-mx_period[a] * (1 - improve) ** t)
    return pv


def tests(fun, wts):
    """fun(sex, age, r, weights) -> annuity value. Returns dict of headline quantities for both sexes."""
    out = {}
    for s in "mf":
        imp = {}
        for x in [20, 40, 60, 75]:
            try:
                imp[x] = brentq(lambda r: fun(s, x, r, None) - statutory_years(x), -0.04, 1.0)
            except ValueError:
                imp[x] = np.nan
        under_young = all(fun(s, x, r, None) > statutory_years(x) for x in [20, 30, 40, 50] for r in [-0.03, -0.01, 0.01])
        cross = next((x for x in range(16, 75) if statutory_years(x) > fun(s, x, 0.01, wts[s])), None)
        out[s] = dict(imp20=imp[20], imp40=imp[40], imp60=imp[60], imp75=imp[75], under_young_B1=under_young, B3_cross_age_r1=cross)
    return out


def main():
    ck = Checker("S7 不确定性与稳健性")
    # (A) observed net rates
    M = pd.read_csv(os.path.join(RAW, "other", "market_rates.csv"))
    M["g"] = M.urban_income_yuan / M.urban_income_yuan.shift(1) - 1
    M["net_r"] = (1 + M.cgb10y_yearend_pct / 100) / (1 + M.g) - 1
    M.to_csv(os.path.join(TAB, "s7_observed_net_rates.csv"), index=False)
    obs = M.dropna(subset=["net_r"])
    print(obs[["year", "cgb10y_yearend_pct", "g", "net_r"]].round(4).to_string(index=False))
    ck.check("可配对年份的观测净贴现率", len(obs) >= 4, f"{len(obs)} 年；范围 {obs.net_r.min():.2%} ~ {obs.net_r.max():.2%}")
    hand = (1 + 0.0185) / (1 + 56502 / 54188 - 1) - 1
    ck.check("手算：2025 年净贴现率 = 1.0185/1.0427 − 1", abs(hand - obs[obs.year == 2025].net_r.values[0]) < 1e-12, f"{hand:.4%}")

    # (B) mortality variants + (C) timing
    LT = pd.read_csv(os.path.join(PROC, "life_tables.csv"))
    W = pd.read_csv(os.path.join(PROC, "employment_rates.csv")); wts = {"m": W.emp_m.values, "f": W.emp_f.values}
    tab = {}
    for v in ["raw", "C1", "C2"]:
        tab[v] = {s: (LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == v)].sort_values("age").lx.values,
                      LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == v)].sort_values("age").mx.values[-1]) for s in "mf"}
    tab["WHO2019"] = {s: lx_from_mx(who_single(s)) for s in "mf"}
    mxC1 = {s: LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].sort_values("age").mx.values for s in "mf"}
    variants = {}
    for v, t in tab.items():
        variants[v] = lambda s, x, r, w, t=t: annuity(t[s][0], t[s][1], x, r, weights=w)
    variants["C1_队列改善1.5%"] = lambda s, x, r, w: annuity_cohort(mxC1[s], x, r, 0.015, weights=w)
    variants["C1_期末给付"] = lambda s, x, r, w: annuity(tab["C1"][s][0], tab["C1"][s][1], x, r, weights=w) - (1 if w is None else w[x])
    rows = []
    for name, f in variants.items():
        res = tests(f, wts)
        for s, d in res.items():
            rows.append(dict(variant=name, sex=s, **d))
    R = pd.DataFrame(rows); R.to_csv(os.path.join(TAB, "s7_robustness.csv"), index=False)
    print(R.round(4).to_string(index=False))
    # WHO e0 sanity of our single-age reconstruction
    for s in "mf":
        lx, ml = tab["WHO2019"][s]
        ck.check(f"WHO 2019 单岁重建 e0≈WHO 公布值（{s}）", abs(annuity(lx, ml, 0, 0.0) - 0.5 - {"m": 75.56, "f": 81.58}[s]) < 0.6,
                 f"{annuity(lx, ml, 0, 0.0) - 0.5:.2f}")
    # cohort variant: zero improvement must reproduce C1
    z = annuity_cohort(mxC1["m"], 30, 0.01, 0.0); c = annuity(tab["C1"]["m"][0], tab["C1"]["m"][1], 30, 0.01)
    ck.check("队列函数在改善率=0 时复现期间表结果（30岁男）", abs(z - c) / c < 0.01, f"{z:.3f} vs {c:.3f}")
    # headline findings across variants
    ck.check("结论1 稳健：20岁隐含净贴现率在所有设定下 ≥3%，高于全部观测净贴现率",
             (R.imp20 >= 0.03).all() and R.imp20.min() > obs.net_r.max(), f"最小 {R.imp20.min():.2%}；观测最大 {obs.net_r.max():.2%}")
    ck.check("结论2 稳健：隐含贴现率非单调（60岁低于20岁，75岁比60岁高≥5个百分点）",
             ((R.imp60 < R.imp20) & (R.imp75 - R.imp60 >= 0.05)).all(), f"75岁−60岁 最小差 {(R.imp75 - R.imp60).min():.2%}")
    ck.check("结论3 稳健：B1 下 20–50 岁在 r∈{-3%,-1%,1%} 时法定均低于精算值", R.under_young_B1.all())
    spread = R.groupby("sex").B3_cross_age_r1.agg(lambda v: v.max() - v.min())
    ck.check("结论4 稳健：B3（就业加权）下\"赔多\"起点在所有设定下都存在，且同性别跨设定差异 ≤3 岁",
             R.B3_cross_age_r1.notna().all() and (spread <= 3).all(),
             "; ".join(f"{s}: {R[R.sex == s].B3_cross_age_r1.min()}–{R[R.sex == s].B3_cross_age_r1.max()} 岁" for s in "mf"))
    return ck.close()
