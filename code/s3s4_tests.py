"""S3-S4: unit tests for the statutory rules and the actuarial functions."""
import os, numpy as np, pandas as pd
from common import PROC, Checker
import rules as R
from actuarial import annuity, implied_rate, mc_annuity


def main():
    ck = Checker("S3–S4 法律规则与精算函数的单元测试")
    # --- S3 rules: literal text cases ---
    cases = {0: 20, 30: 20, 59: 20, 60: 20, 61: 19, 65: 15, 74: 6, 75: 5, 80: 5, 100: 5}
    got = {a: R.statutory_years(a) for a in cases}
    ck.check("赔偿年限：0/30/59/60/61/65/74/75/80/100 岁", got == cases, got)
    ck.check("74→75 岁衔接无跳变（6→5）", R.statutory_years(74) - R.statutory_years(75) == 1)
    ck.check("伤残系数：一级100%…十级10%", [R.disability_coefficient(g) for g in range(1, 11)] == [1.0, .9, .8, .7, .6, .5, .4, .3, .2, .1])
    ck.check("残疾赔偿金算例：八级、40岁、收入5万 = 30万", abs(R.disability_compensation(40, 8, 50000) - 300000) < 1e-6)
    ck.check("死亡赔偿金算例：65岁、收入56502 = 15年", R.death_compensation(65, 56502) == 56502 * 15)
    ck.check("被扶养人年限：10岁未成年人8年；70岁无劳动能力者10年；80岁5年",
             (R.dependant_years(10), R.dependant_years(70), R.dependant_years(80)) == (8, 10, 5))
    # two dependants (child 10 -> 8 yrs, sole supporter; parent 70 -> 10 yrs, 2 children):
    # years 0-7: c + c/2 = 1.5c capped at c  -> 8c ; years 8-9: c/2 -> 1c ; total 9c
    c = 35869
    tot = R.dependant_living_expenses([(10, 1), (70, 2)], c)
    ck.check("被扶养人生活费：年度上限生效（10岁+70岁两人，应为9年份）", abs(tot - 9 * c) < 1e-6, f"{tot:.0f} = 9 × {c}")
    ck.check("工亡补助金与国家赔偿均为 20 倍且无年龄递减",
             R.work_injury_lump_sum(56502) == 1130040 and R.state_compensation_death(100000) == 2000000)

    # --- S4 actuarial ---
    # constant force mu, very long table: annuity-due = 1/(1 - p v)
    mu, r = 0.02, 0.01
    ages = np.arange(0, 101); lx = np.exp(-mu * ages)
    a = annuity(lx, mu, 30, r); closed = 1 / (1 - np.exp(-mu) / (1 + r))
    ck.check("常数死亡力：年金现值 = 闭式解", abs(a - closed) < 1e-9, f"{a:.6f} vs {closed:.6f}")
    a_end = annuity(lx, mu, 30, r, end=63); q = np.exp(-mu) / (1 + r)
    ck.check("常数死亡力、给付至63岁：= 闭式解", abs(a_end - (1 - q ** 33) / (1 - q)) < 1e-9)
    # real table
    LT = pd.read_csv(os.path.join(PROC, "life_tables.csv"))
    worst = 0
    for s in "mf":
        g = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].sort_values("age")
        lx, mlast = g.lx.values, g.mx.values[-1]
        for x in [0, 20, 40, 60, 75, 90]:
            # r=0 annuity-due ≈ e_x + 0.5 (exact for ax = 0.5)
            a0 = annuity(lx, mlast, x, 0.0); ex = g.ex.values[x]
            ck.check(f"r=0 时年金≈e_x+0.5（{s}, {x}岁）", abs(a0 - (ex + 0.5)) < 0.05 + (0.1 if x == 0 else 0), f"{a0:.3f} vs {ex + 0.5:.3f}")
            for rr in [0.0, 0.02]:
                m, se = mc_annuity(lx, mlast, x, rr, seed=x + 7)
                an = annuity(lx, mlast, x, rr)
                worst = max(worst, abs(m - an) / an)
        # implied rate round-trip
        for x, tgt in [(20, 20), (60, 20), (75, 5)]:
            ir = implied_rate(lx, mlast, x, tgt)
            ck.check(f"隐含净贴现率回代（{s}, {x}岁）", abs(annuity(lx, mlast, x, ir) - tgt) < 1e-6, f"r={ir:.4%}")
    ck.check("蒙特卡洛与解析年金现值相对差 < 1%（24 组）", worst < 0.01, f"最大相对差 {worst:.3%}")
    return ck.close()
