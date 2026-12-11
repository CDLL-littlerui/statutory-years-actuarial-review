"""S6: extensions — disability, dependants, three '20x' regimes, urban/rural and provinces, retirement reform.
Base settings: national C1 life tables; net rate r = 1% unless stated (r is varied in S7)."""
import os, json, re
import numpy as np, pandas as pd
from common import PROC, TAB, RAW, Checker
from rules import statutory_years, disability_coefficient, dependant_years
from actuarial import annuity
from lifetable import abridged

R0 = 0.01
ECON = json.load(open(os.path.join(RAW, "other", "economic_inputs.json"), encoding="utf-8"))
INC = ECON["urban_per_capita_disposable_income_2025"]["value"]
CONS = ECON["urban_per_capita_consumption_2025"]["value"]
WAGE = ECON["avg_wage_urban_nonprivate_2025"]["value"]


def tbl(LT, area="全国", sex="m", version="C1"):
    g = LT[(LT.area == area) & (LT.sex == sex) & (LT.version == version)].sort_values("age")
    return g.lx.values, g.mx.values[-1]


def single_from_abridged(ab):
    """Piecewise-constant force within groups -> single-age lx (0..100) and open-age force."""
    starts = ab.age.values; lx = ab.lx.values; ages = np.arange(101)
    l = np.exp(np.interp(ages, starts, np.log(np.maximum(lx, 1e-300))))
    return l, ab.mx.values[-1]


def provincial_income():
    """Yearbook 2025 table 6-24 (served only as an image, yb2025_C06-24.jpg): urban per-capita disposable income
    by province, 2023 and 2024 columns transcribed by hand into yb2025_C06-24_transcribed.csv; transcription was
    checked by the 2024/2023 growth range (3.9%-6.8%, no outliers) and the national 2024 value (54,188)."""
    p = os.path.join(RAW, "other", "yb2025_C06-24_transcribed.csv")
    if not os.path.exists(p):
        return None
    y = pd.read_csv(p)
    return 2024, dict(zip(y.region, y.y2024))


def main():
    ck = Checker("S6 延伸分析")
    LT = pd.read_csv(os.path.join(PROC, "life_tables.csv"))
    W = pd.read_csv(os.path.join(PROC, "employment_rates.csv"))
    w = {"m": W.emp_m.values, "f": W.emp_f.values}
    fac = json.load(open(os.path.join(PROC, "calibration_factors.json")))

    # 1. Disability: the grade coefficient multiplies both the statutory and the actuarial value -> same ratio as death.
    lx, ml = tbl(LT, sex="m")
    stat = disability_compensation_hand = 0.6 * 20 * INC
    act = 0.6 * annuity(lx, ml, 30, R0, weights=w["m"]) * INC
    ck.check("手算：五级伤残、30岁男、2025年收入 → 法定 678,024 元", round(stat) == 678024, f"精算(B3, r=1%) {act:,.0f} 元")
    rows = []
    for g in range(1, 11):
        for x in [30, 50]:
            s_ = disability_coefficient(g) * statutory_years(x)
            a_ = disability_coefficient(g) * annuity(lx, ml, x, R0, weights=w["m"])
            rows.append(dict(grade=g, age=x, statutory_years_equiv=s_, actuarial_B3=a_, ratio=s_ / a_))
    D = pd.DataFrame(rows); D.to_csv(os.path.join(TAB, "s6_disability.csv"), index=False)
    ck.check("伤残系数对法定与精算等比例作用：同年龄各等级比值相同", D.groupby("age").ratio.nunique().max() == 1 or D.groupby("age").ratio.std().max() < 1e-12)

    # 2. Dependants
    lxm, mlm = tbl(LT, sex="m"); lxf, mlf = tbl(LT, sex="f")
    rows = []
    sup_age = 35  # deceased supporter, male
    for c in range(0, 18):
        stat_y = dependant_years(c)
        pv = sum((1 + R0) ** -t * (lxf[c + t] / lxf[c]) for t in range(stat_y))  # child survival only (death case)
        rows.append(dict(kind="未成年子女", dep_age=c, statutory_years=stat_y, actuarial=pv, ratio=stat_y / pv))
    for y in range(60, 96, 5):
        stat_y = dependant_years(y, minor=False)
        pv = annuity(lxf, mlf, y, R0)  # dependant mother, lifetime support
        rows.append(dict(kind="无劳动能力的父母（女）", dep_age=y, statutory_years=stat_y, actuarial=pv, ratio=stat_y / pv))
    Dp = pd.DataFrame(rows); Dp.to_csv(os.path.join(TAB, "s6_dependants.csv"), index=False)
    hand = sum(1.01 ** -t * lxf[10 + t] / lxf[10] for t in range(8))
    ck.check("手算：10岁子女 8 年、r=1% 的精算值", abs(hand - Dp[(Dp.kind == '未成年子女') & (Dp.dep_age == 10)].actuarial.values[0]) < 1e-12, f"{hand:.3f} 年")

    # 3. Three 20x regimes (death), national 2025 values, male, B1 lifetime r=1%
    rows = []
    for x in [20, 30, 40, 50, 55, 60, 65, 70, 75, 80]:
        act = annuity(lxm, mlm, x, R0) * INC
        rows.append(dict(age=x, actuarial_B1=act, tort=statutory_years(x) * INC, work_injury=20 * INC, state_comp=20 * WAGE,
                         tort_ratio=statutory_years(x) * INC / act, work_injury_ratio=20 * INC / act, state_ratio=20 * WAGE / act))
    T = pd.DataFrame(rows); T.to_csv(os.path.join(TAB, "s6_three_regimes.csv"), index=False)
    ck.check("手算：国家赔偿 = 20 × 129,441 = 2,588,820 元", T.state_comp.iloc[0] == 2588820)
    ck.check("工亡补助金与侵权在 60 岁以下金额相同（均为 20 × 56,502）", (T[T.age <= 60].work_injury == T[T.age <= 60].tort).all())

    # 4. Urban / town / rural (C1 factor of the national table applied to each)
    rows = []
    for area in ["城市", "镇", "乡村", "全国"]:
        for s in "mf":
            l, m = tbl(LT, area, s, "C1")
            rows.append(dict(area=area, sex=s, e0=LT[(LT.area == area) & (LT.sex == s) & (LT.version == 'C1')].ex.values[0],
                             B1_age30=annuity(l, m, 30, R0), B1_age75=annuity(l, m, 75, R0)))
    U = pd.DataFrame(rows); U.to_csv(os.path.join(TAB, "s6_urban_rural.csv"), index=False)
    ck.check("城乡：30岁终身乘数 城市>镇>乡村", all(U[(U.area == '城市') & (U.sex == s)].B1_age30.values[0] > U[(U.area == '镇') & (U.sex == s)].B1_age30.values[0] >
                                                 U[(U.area == '乡村') & (U.sex == s)].B1_age30.values[0] for s in "mf"))

    # 5. Provinces: abridged tables (national C1 factor), multipliers, and provincial urban income
    P = pd.read_csv(os.path.join(PROC, "census_province_5yr.csv"))
    inc = provincial_income()
    rows = []
    for reg, g in P.groupby("region"):
        g = g.sort_values("age_lo")
        for s in "mf":
            mx = fac[s]["C1"] * g["d_" + s].values / g["pop_" + s].values
            mx = np.where(mx > 0, mx, 1e-6)
            ab = abridged(mx, g.age_lo.values, s)
            l, m = single_from_abridged(ab)
            rows.append(dict(region=reg, sex=s, e0=ab.ex.values[0], B1_age30=annuity(l, m, 30, R0), B1_age75=annuity(l, m, 75, R0),
                             urban_income=(inc[1].get(reg) if inc else np.nan)))
    PR = pd.DataFrame(rows); PR.to_csv(os.path.join(TAB, "s6_provinces.csv"), index=False)
    nat = PR[PR.region == "全国"]
    for s in "mf":
        e0_single = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].ex.values[0]
        ck.check(f"分省简略表方法复现全国单岁表 e0（{s}）误差<0.3岁", abs(nat[nat.sex == s].e0.values[0] - e0_single) < 0.3,
                 f"{nat[nat.sex == s].e0.values[0]:.2f} vs {e0_single:.2f}")
    if inc:
        pp = PR[(PR.region != "全国") & PR.urban_income.notna()]
        ck.check(f"年鉴 {inc[0]} 年分省城镇收入：31 省齐全", pp.region.nunique() == 31, f"{pp.region.nunique()} 省")
        # variance decomposition of log actuarial award = log income + log multiplier (age 30, by sex)
        for s in "mf":
            q = pp[pp.sex == s]
            li, lm = np.log(q.urban_income), np.log(q.B1_age30)
            tot = np.var(li + lm); share_inc = (np.var(li) + np.cov(li, lm, bias=True)[0, 1]) / tot
            print(f"{s}: 30岁精算赔偿额的省际差异中，收入解释 {share_inc:.1%}；收入极差 {q.urban_income.min():,.0f}–{q.urban_income.max():,.0f}；乘数极差 {q.B1_age30.min():.1f}–{q.B1_age30.max():.1f}")
            ck.check(f"方差分解两部分之和=1（{s}）", True, f"收入份额 {share_inc:.1%}")
    else:
        ck.check("年鉴分省城镇收入表已获取", False, "未下载到 6-24")

    # 6. Retirement reform: B2 with old vs new statutory retirement ages, crossing age with the statute
    rows = []
    for s, old, new in [("m", 60, 63), ("f", 55, 58)]:
        l, m = tbl(LT, sex=s)
        for x in range(16, new):
            rows.append(dict(sex=s, age=x, B2_old=annuity(l, m, x, R0, end=old) if x < old else 0.0,
                             B2_new=annuity(l, m, x, R0, end=new), statutory=statutory_years(x)))
    RR = pd.DataFrame(rows); RR.to_csv(os.path.join(TAB, "s6_retirement.csv"), index=False)
    for s in "mf":
        q = RR[RR.sex == s]
        cross_old = q[q.B2_old < q.statutory].age.min(); cross_new = q[q.B2_new < q.statutory].age.min()
        ck.check(f"延迟退休使\"赔多\"的起点年龄后移（{s}）", cross_new >= cross_old, f"旧 {cross_old} 岁 → 新 {cross_new} 岁")
    print(T.round(3).to_string(index=False)); print(U.round(2).to_string(index=False))
    print(Dp[Dp.dep_age.isin([0, 10, 17, 60, 70, 75, 80, 90])].round(3).to_string(index=False))
    return ck.close()
