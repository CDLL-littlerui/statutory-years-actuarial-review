"""S21 补充计算。

1. 被乘数敏感性：扣除死者个人消费（1/4、1/3）后的"法定额 ÷ 精算值"；工资口径与居民收入口径之比。
2. 两性合并寿命表（普查两性合计死亡率，标定到官方两性 e0 = 77.93）下的隐含净贴现率。
3. 未成年受害人：收入自 18 岁起算的终身基准（延期年金）下的乘数与隐含净贴现率。
4. 净贴现率网格（−3%…+3%）下的比值；"先负后正"阶梯情景。
5. 建议乘数表（两性合并，r = −1%、0、1%）。
"""
import pathlib
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import actuarial as A  # noqa: E402
import lifetable as L  # noqa: E402
import rules as R  # noqa: E402
from common import Checker  # noqa: E402

PROC, TAB = ROOT / "data/processed", ROOT / "outputs/tables"
ck = Checker("S21 补充计算")
lt = pd.read_csv(PROC / "life_tables.csv")


def table(sex):
    t = lt[(lt.area == "全国") & (lt.version == "C1") & (lt.sex == sex)].sort_values("age")
    return t.lx.values, float(t.mx.values[-1])


# ---- 两性合并表 ----
c = pd.read_csv(PROC / "census_single_age.csv")
c = c[c.area == "全国"].sort_values("age")
mx_t = (c.d_t / c.pop_t).values
k = L.scale_to_e0(mx_t, "m", 77.93)  # a0 公式取男性参数，对 e0 影响 < 0.01 岁
tu = L.single_age(k * mx_t, "m")
ck.check("两性合并表 e0 = 77.93", abs(tu.ex[0] - 77.93) < 0.01, f"{tu.ex[0]:.3f}, k={k:.4f}")
TABLES = {"m": table("m"), "f": table("f"), "u": (tu.lx.values, float(k * mx_t[-1]))}
e_m = lt[(lt.area == "全国") & (lt.version == "C1") & (lt.sex == "m")].sort_values("age").ex.values
e_f = lt[(lt.area == "全国") & (lt.version == "C1") & (lt.sex == "f")].sort_values("age").ex.values
ck.check("合并表 60 岁余命介于男女之间", e_m[60] < tu.ex[60] < e_f[60], f"{e_m[60]:.2f} < {tu.ex[60]:.2f} < {e_f[60]:.2f}")

# ---- 1. 被乘数敏感性 ----
rows = []
for sex in "mfu":
    lx, ml = TABLES[sex]
    for age in (20, 40, 60):
        for r in (0.0, 0.01):
            a = A.annuity(lx, ml, age, r)
            for ded in (0.0, 0.25, 1 / 3):
                rows.append(dict(sex=sex, age=age, r=r, deduction=round(ded, 4), statute=R.statutory_years(age),
                                 actuarial=a * (1 - ded), ratio=R.statutory_years(age) / (a * (1 - ded))))
d1 = pd.DataFrame(rows); d1.to_csv(TAB / "s21_consumption_deduction.csv", index=False)
WAGE, INC = 129441.0, 56502.0  # 国家赔偿所用职工年平均工资（s6_three_regimes：2,588,820 / 20）；2025 年城镇居民人均可支配收入
ck.check("工资/居民收入之比", abs(WAGE / INC - 2.29) < 0.01, f"{WAGE / INC:.3f}")

# ---- 2. 两性合并的隐含净贴现率 ----
rows = []
for sex in "mfu":
    lx, ml = TABLES[sex]
    for age in list(range(0, 96)):
        S = R.statutory_years(age)
        rows.append(dict(sex=sex, age=age, statute=S, a_r0=A.annuity(lx, ml, age, 0.0),
                         r_star=A.implied_rate(lx, ml, age, S, lo=-0.1, hi=1.0)))
d2 = pd.DataFrame(rows); d2.to_csv(TAB / "s21_unisex_implied.csv", index=False)
u = d2[d2.sex == "u"].set_index("age")
m_, f_ = d2[d2.sex == "m"].set_index("age"), d2[d2.sex == "f"].set_index("age")
ck.check("合并表隐含率介于男女之间（20、60、75 岁）",
         all(min(m_.r_star[a], f_.r_star[a]) - 1e-9 <= u.r_star[a] <= max(m_.r_star[a], f_.r_star[a]) + 1e-9 for a in (20, 60, 75)))
ck.check("合并表峰值年龄 = 75", int(u.loc[60:90].r_star.idxmax()) == 75)

# ---- 3. 未成年人：收入自 18 岁起 ----
def deferred(lx, ml, x, r, start=18):
    if x >= start:
        return A.annuity(lx, ml, x, r)
    return A.annuity(lx, ml, start, r) * lx[start] / lx[x] * (1 + r) ** -(start - x)

rows = []
for sex in "mfu":
    lx, ml = TABLES[sex]
    for age in (0, 5, 10, 15, 17, 18, 20):
        f = lambda r: deferred(lx, ml, age, r) - 20
        rs = brentq(f, -0.05, 1.0)
        rows.append(dict(sex=sex, age=age, statute=20, life_r0=A.annuity(lx, ml, age, 0.0),
                         deferred_r0=deferred(lx, ml, age, 0.0), deferred_r1=deferred(lx, ml, age, 0.01),
                         r_star_life=A.implied_rate(lx, ml, age, 20, lo=-0.1), r_star_deferred=rs))
d3 = pd.DataFrame(rows); d3.to_csv(TAB / "s21_minors.csv", index=False)
x = d3[d3.sex == "u"].set_index("age")
ck.check("延期基准在 18 岁与终身基准相同", abs(x.deferred_r0[18] - x.life_r0[18]) < 1e-9)
ck.check("延期基准隐含率随年龄上升（0→18）", x.r_star_deferred[0] < x.r_star_deferred[10] < x.r_star_deferred[18])

# ---- 4. 网格与阶梯情景 ----
def step_annuity(lx, ml, x, r1, n1, r2):
    """前 n1 年净贴现率 r1，此后 r2。"""
    lx = np.asarray(lx, float); top = len(lx) - 1
    pv, disc = 0.0, 1.0
    for kk in range(0, 400):
        age = x + kk
        s = lx[age] / lx[x] if age <= top else lx[top] / lx[x] * np.exp(-ml * (age - top))
        pv += s * disc
        disc /= (1 + (r1 if kk < n1 else r2))
        if s < 1e-10:
            break
    return pv

rows = []
for sex in "mfu":
    lx, ml = TABLES[sex]
    for age in (20, 40, 60, 75):
        S = R.statutory_years(age)
        for r in (-0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03):
            rows.append(dict(sex=sex, age=age, scenario=f"r={r:+.0%}", ratio=S / A.annuity(lx, ml, age, r)))
        for n1 in (10, 20):
            for r2 in (0.0, 0.01):
                rows.append(dict(sex=sex, age=age, scenario=f"前{n1}年-2.6%，此后{r2:.0%}",
                                 ratio=S / step_annuity(lx, ml, age, -0.026, n1, r2)))
d4 = pd.DataFrame(rows); d4.to_csv(TAB / "s21_grid_step.csv", index=False)
lx, ml = TABLES["m"]
ck.check("阶梯函数在 r1=r2 时等于普通年金", abs(step_annuity(lx, ml, 30, 0.01, 10, 0.01) - A.annuity(lx, ml, 30, 0.01)) < 1e-6)

# ---- 5. 建议乘数表 ----
rows = []
for sex in "umf":
    lx, ml = TABLES[sex]
    for age in list(range(0, 91, 5)):
        rows.append(dict(sex=sex, age=age, statute=R.statutory_years(age),
                         **{f"r{int(r*100):+d}": round(A.annuity(lx, ml, age, r), 1) for r in (-0.01, 0.0, 0.01)}))
d5 = pd.DataFrame(rows); d5.to_csv(TAB / "s21_proposed_multipliers.csv", index=False)
ck.check("乘数随年龄单调下降", all(d5[d5.sex == s]["r+0"].is_monotonic_decreasing for s in "umf"))

pd.set_option("display.width", 250)
print(d1[(d1.r == 0)].pivot_table(index=["sex", "age"], columns="deduction", values="ratio").round(3))
print(d1[(d1.r == 0.01)].pivot_table(index=["sex", "age"], columns="deduction", values="ratio").round(3))
print(u.loc[[0, 10, 20, 40, 60, 70, 74, 75, 80, 85, 90], ["statute", "a_r0", "r_star"]].round(4))
print(d3.round(4).to_string())
print(d4[d4.sex.isin(["u"])].pivot_table(index="scenario", columns="age", values="ratio").round(3))
print(d5[d5.sex == "u"].to_string())
ck.close()
