"""S18 高龄死亡率稳健性：75 岁断点是否依赖寿命表的选择。

对 10 种设定（8 张寿命表加 2 个压力情景）分别计算 55—95 岁的隐含净贴现率（B1 终身基准，使年金 = 法定年限），
以及在 r = 0 与 r = 2025 年观测净贴现率下法定年限 ÷ 终身年金。
  七普：未校正（raw）、C1（全年龄同比例校正）、C2（只校正 0 岁与 60 岁以上）、城市 C1、乡村 C1
  联合国 WPP2024：2020 年期间表、2024 年期间表、2024 年起的队列表
  压力测试：C1 的 70 岁以上死亡率 ×1.25（高龄漏报更严重）与 ×0.8（高龄死亡率被高估）
断点指标：jump75 = r*(75) − r*(74)；peak_age = 60—90 岁中 r* 最大的年龄。
"""
import pathlib
import runpy
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import actuarial as A  # noqa: E402
import rules as R  # noqa: E402
from common import Checker  # noqa: E402
from lifetable import single_age  # noqa: E402

PROC = ROOT / "data/processed"
TAB = ROOT / "outputs/tables"
AGES = range(55, 96)


def census(area, version, sex):
    t = pd.read_csv(PROC / "life_tables.csv")
    t = t[(t.area == area) & (t.version == version) & (t.sex == sex)].sort_values("age")
    return t.lx.values, float(t.mx.values[-1]), t.mx.values


def stressed(sex, k):
    _, _, mx = census("全国", "C1", sex)
    mx2 = mx.copy()
    mx2[70:] *= k
    t = single_age(mx2, sex)
    return t.lx.values, float(mx2[-1])


def tables():
    w = pd.read_csv(PROC / "wpp2024_chn_life_tables.csv")
    s12 = runpy.run_path(str(ROOT / "code/s12b_wpp_tables.py"), run_name="lib")
    out = {}
    for sex in ("m", "f"):
        for lab, (a, v) in {"七普 未校正": ("全国", "raw"), "七普 C1": ("全国", "C1"), "七普 C2": ("全国", "C2"),
                            "城市 C1": ("城市", "C1"), "乡村 C1": ("乡村", "C1")}.items():
            lx, ml, _ = census(a, v, sex)
            out[(lab, sex)] = lambda x, lx=lx, ml=ml: (lx, ml)
        for yr in (2020, 2024):
            lx, ml, _ = s12["period_lx"](w, sex, yr)
            out[(f"WPP {yr} 期间表", sex)] = lambda x, lx=lx, ml=ml: (lx, ml)
        out[("WPP 2024 队列表", sex)] = lambda x, sex=sex: s12["cohort_lx"](w, sex, 2024, x)
        for k in (1.25, 0.8):
            lx, ml = stressed(sex, k)
            out[(f"C1 70岁以上死亡率×{k}", sex)] = lambda x, lx=lx, ml=ml: (lx, ml)
    return out


def main():
    c = Checker("S18 高龄死亡率稳健性（75 岁断点）")
    n_obs = float(pd.read_csv(TAB / "s13_net_discount_annual.csv").sort_values("year").net_income.values[-1])
    rows = []
    for (lab, sex), get in tables().items():
        for x in AGES:
            lx, ml = get(x)
            S = R.statutory_years(x)
            rows.append(dict(table=lab, sex=sex, age=x, statute=S,
                             e_x_r0=A.annuity(lx, ml, x, 0.0),
                             r_implied=A.implied_rate(lx, ml, x, S, lo=-0.1, hi=1.0),
                             ratio_r0=S / A.annuity(lx, ml, x, 0.0),
                             ratio_obs=S / A.annuity(lx, ml, x, n_obs)))
    d = pd.DataFrame(rows)
    d.to_csv(TAB / "s18_oldage_robustness_long.csv", index=False)

    summ = []
    for (lab, sex), g in d.groupby(["table", "sex"], sort=False):
        g = g.set_index("age")
        sub = g.loc[60:90, "r_implied"]
        summ.append(dict(table=lab, sex=sex,
                         r60=g.r_implied[60], r70=g.r_implied[70], r74=g.r_implied[74], r75=g.r_implied[75],
                         r80=g.r_implied[80], r85=g.r_implied[85], r90=g.r_implied[90],
                         jump75=g.r_implied[75] - g.r_implied[74], peak_age=int(sub.idxmax()),
                         ratio75_r0=g.ratio_r0[75], ratio75_obs=g.ratio_obs[75],
                         first_age_statute_ge_life_r0=int(g.index[(g.ratio_r0 >= 1) & (g.index >= 76)].min())
                         if ((g.ratio_r0 >= 1) & (g.index >= 76)).any() else None))
    s = pd.DataFrame(summ)
    s.to_csv(TAB / "s18_oldage_robustness_summary.csv", index=False)

    # 核验
    base = s[(s.table == "七普 C1") & (s.sex == "m")].iloc[0]
    c.check("基准表复现既有结果（m 75 岁 r* = 15.6577%）", abs(base.r75 - 0.156577) < 5e-6, f"{base.r75:.4%}")
    wb = pd.read_csv(TAB / "s12_wpp_period_vs_cohort.csv").set_index(["sex", "age"])
    ours = s[(s.table == "WPP 2024 队列表") & (s.sex == "f")].r75.item()
    c.check("WPP 队列表复现 S12（f 75 岁）", abs(ours - wb.loc[("f", 75), "cohort_implied"]) < 1e-6,
            f"{ours:.4%} vs {wb.loc[('f', 75), 'cohort_implied']:.4%}")
    c.check("所有表、两性：75 岁隐含净贴现率跳升 ≥ 5 个百分点", bool((s.jump75 >= 0.05).all()),
            f"最小跳升 {s.jump75.min():.2%}（{s.loc[s.jump75.idxmin(), 'table']} {s.loc[s.jump75.idxmin(), 'sex']}）")
    c.check("所有表、两性：60—90 岁中 r* 峰值落在 75 岁", bool((s.peak_age == 75).all()),
            str(s[s.peak_age != 75][["table", "sex", "peak_age"]].values.tolist()))
    c.check("所有表、两性：75 岁 r=0 下法定 ÷ 终身 < 0.7", bool((s.ratio75_r0 < 0.7).all()),
            f"最大 {s.ratio75_r0.max():.3f}")
    c.check("压力测试方向正确：70+ 死亡率越高，75 岁 r* 越低",
            bool((s[s.table.str.contains("×1.25")].r75.values < s[s.table == "七普 C1"].r75.values).all()
                 and (s[s.table.str.contains("×0.8")].r75.values > s[s.table == "七普 C1"].r75.values).all()))
    c.close()
    pd.set_option("display.width", 200)
    show = s.copy()
    for col in ["r60", "r70", "r74", "r75", "r80", "r85", "r90", "jump75"]:
        show[col] = show[col].map(lambda v: f"{v:.1%}")
    for col in ["ratio75_r0", "ratio75_obs"]:
        show[col] = show[col].round(3)
    print(f"观测净贴现率 n(2025) = {n_obs:.4%}")
    print(show.to_string(index=False))
    return d, s


if __name__ == "__main__":
    main()
