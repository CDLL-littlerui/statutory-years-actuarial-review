"""S19 用已发表的分年龄组漏报率校正七普死亡率，对照本文 C1/C2 校正。

来源：李婷、郑叶昕、闫誉腾《第七次人口普查数据死亡水平估计》，《中国人口科学》第 5 期（用户提供 PDF）。
该文按多种模型生命表方法的中位数，给出分性别、分年龄组的死亡漏报率 u：
  婴儿（0 岁）      男 75.30%  女 76.61%
  1—4 岁            男 20.85%  女 25.92%
  成年 15—59 岁     男 23.21%  女 41.75%
  中低龄 60—79 岁   男 26.79%  女 29.27%
  高龄 80—99 岁     男  4.16%  女  5.13%
真实死亡 = 登记死亡 / (1 − u)，即死亡率放大系数 1/(1 − u)。
处理：
  - 系数乘在七普原始单岁 m_x 上（该文的漏报率是按组死亡概率定义的，乘在 m_x 上是近似）。
  - 5—14 岁该文未给数值，取 1—4 岁与 15—59 岁系数的均值（该段死亡率极低，对年金几乎无影响）。
  - 100 岁及以上沿用 80—99 岁系数。
变体 LTc：保留该文的分年龄组漏报结构，再乘一个统一系数 k，使 e0 等于官方值（与 C1 的标定方式一致）。
变体 LT25c（2026-12-06 加入）：李婷、闫誉腾、支雅婷《五普以来中国及其分地区死亡漏报模式变迁》，《人口学刊》2025 年第 1 期
  （对数二项模型；全国、不分性别）：婴儿 75.67%，5 岁以下 66.21%（用于 1—4 岁），成年 26.18%，60—79 岁 22.64%，
  80—99 岁 4.84%，其中 90—94 岁 17.29%、95—99 岁 21.34%。处理：80—89 岁取 4.84%，90—94 岁 17.29%，95 岁及以上 21.34%，
  5—14 岁取 1—4 岁与成年系数的均值；两性用同一组漏报率，再分别标定到官方 e0。
产出：LT 表的 e0（与该文中位数 74.73/80.17、官方 75.37/80.88 对照）；60—90 岁隐含净贴现率与 C1 对照。
"""
import pathlib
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
U = {"m": dict(inf=0.7530, c14=0.2085, a1559=0.2321, o6079=0.2679, o8099=0.0416),
     "f": dict(inf=0.7661, c14=0.2592, a1559=0.4175, o6079=0.2927, o8099=0.0513)}
PUB_E0 = {"m": 74.73, "f": 80.17}
OFF_E0 = {"m": 75.37, "f": 80.88}


def factors(sex):
    u = U[sex]
    f = np.empty(101)
    f[0] = 1 / (1 - u["inf"])
    f[1:5] = 1 / (1 - u["c14"])
    f[5:15] = 0.5 * (1 / (1 - u["c14"]) + 1 / (1 - u["a1559"]))
    f[15:60] = 1 / (1 - u["a1559"])
    f[60:80] = 1 / (1 - u["o6079"])
    f[80:] = 1 / (1 - u["o8099"])
    return f


U25 = dict(inf=0.7567, c14=0.6621, a1559=0.2618, o6079=0.2264, o8089=0.0484, o9094=0.1729, o95p=0.2134)


def factors25():
    u = U25
    f = np.empty(101)
    f[0] = 1 / (1 - u["inf"])
    f[1:5] = 1 / (1 - u["c14"])
    f[5:15] = 0.5 * (1 / (1 - u["c14"]) + 1 / (1 - u["a1559"]))
    f[15:60] = 1 / (1 - u["a1559"])
    f[60:80] = 1 / (1 - u["o6079"])
    f[80:90] = 1 / (1 - u["o8089"])
    f[90:95] = 1 / (1 - u["o9094"])
    f[95:] = 1 / (1 - u["o95p"])
    return f


def census(sex, version):
    t = pd.read_csv(PROC / "life_tables.csv")
    return t[(t.area == "全国") & (t.version == version) & (t.sex == sex)].sort_values("age").reset_index(drop=True)


def main():
    c = Checker("S19 李婷等（七普死亡漏报）分年龄组校正对照")
    rows, cmp = [], []
    for sex in ("m", "f"):
        raw = census(sex, "raw")
        c1 = census(sex, "C1")
        k1 = float((c1.mx / raw.mx).median())
        lt = single_age(raw.mx.values * factors(sex), sex)
        e0 = float(lt.ex.iloc[0])
        c.check(f"LT 表 e0 接近该文中位数（{sex}）", abs(e0 - PUB_E0[sex]) < 1.0,
                f"{e0:.2f} vs 文献 {PUB_E0[sex]}，官方 {OFF_E0[sex]}")
        from scipy.optimize import brentq
        k = brentq(lambda k: float(single_age(raw.mx.values * factors(sex) * k, sex).ex.iloc[0]) - OFF_E0[sex], 0.5, 2.0)
        ltc = single_age(raw.mx.values * factors(sex) * k, sex)
        lxK, mlK = ltc.lx.values, float(ltc.mx.values[-1])
        k25 = brentq(lambda k: float(single_age(raw.mx.values * factors25() * k, sex).ex.iloc[0]) - OFF_E0[sex], 0.5, 2.0)
        lt25 = single_age(raw.mx.values * factors25() * k25, sex)
        lx25, ml25 = lt25.lx.values, float(lt25.mx.values[-1])
        lxL, mlL = lt.lx.values, float(lt.mx.values[-1])
        lxC, mlC = c1.lx.values, float(c1.mx.values[-1])
        for x in range(55, 96):
            S = R.statutory_years(x)
            rows.append(dict(sex=sex, age=x, statute=S,
                             ex_LT=float(lt.ex.iloc[x]), ex_C1=float(c1.ex.iloc[x]),
                             ex_LTc=float(ltc.ex.iloc[x]),
                             r_LT=A.implied_rate(lxL, mlL, x, S, lo=-0.1, hi=1.0),
                             r_LTc=A.implied_rate(lxK, mlK, x, S, lo=-0.1, hi=1.0),
                             r_LT25c=A.implied_rate(lx25, ml25, x, S, lo=-0.1, hi=1.0),
                             ratio_r0_LT25c=S / A.annuity(lx25, ml25, x, 0.0),
                             r_C1=A.implied_rate(lxC, mlC, x, S, lo=-0.1, hi=1.0),
                             ratio_r0_LT=S / A.annuity(lxL, mlL, x, 0.0),
                             ratio_r0_LTc=S / A.annuity(lxK, mlK, x, 0.0),
                             ratio_r0_C1=S / A.annuity(lxC, mlC, x, 0.0)))
        fac = factors(sex)
        cmp.append(dict(sex=sex, e0_LT=e0, e0_pub=PUB_E0[sex], e0_official=OFF_E0[sex],
                        e0_C1=float(c1.ex.iloc[0]), C1_factor=k1, LTc_scale=k, LT25c_scale=k25,
                        LT_factor_15_59=fac[30], LT_factor_60_79=fac[70], LT_factor_80p=fac[85]))
    d = pd.DataFrame(rows)
    d.to_csv(TAB / "s19_liting_vs_C1_long.csv", index=False)
    s = pd.DataFrame(cmp)
    s.to_csv(TAB / "s19_liting_vs_C1_summary.csv", index=False)

    piv = d.set_index(["sex", "age"])
    for sex in ("m", "f"):
        g = piv.loc[sex]
        peak = int(g.loc[60:90, "r_LT"].idxmax())
        c.check(f"LT 表下 60—90 岁 r* 峰值仍在 75 岁（{sex}）", peak == 75, f"峰值年龄 {peak}")
        peakc = int(g.loc[60:90, "r_LTc"].idxmax())
        c.check(f"LTc 表（标定到官方 e0）下 r* 峰值仍在 75 岁（{sex}）", peakc == 75, f"峰值年龄 {peakc}")
        p25 = int(g.loc[60:90, "r_LT25c"].idxmax())
        c.check(f"LT25c 表（2025 年漏报结构）下 r* 峰值仍在 75 岁（{sex}）", p25 == 75, f"峰值年龄 {p25}")
        c.check(f"LT 表 75 岁 r* 不低于 C1（{sex}；高龄漏报较轻 → 余命更长）",
                g.r_LT[75] >= g.r_C1[75], f"LT {g.r_LT[75]:.2%} vs C1 {g.r_C1[75]:.2%}")
    c.close()
    pd.set_option("display.width", 200)
    print(s.round(3).to_string(index=False))
    show = d[d.age.isin([60, 65, 70, 74, 75, 80, 85, 90])].copy()
    for col in ("r_LT", "r_LTc", "r_LT25c", "r_C1"):
        show[col] = show[col].map(lambda v: "—" if pd.isna(v) else f"{v:.2%}")
    print(show.round(3).to_string(index=False))
    return d, s


if __name__ == "__main__":
    main()
