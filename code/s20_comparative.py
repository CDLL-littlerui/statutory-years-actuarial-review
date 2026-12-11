"""S20 比较法参照：马来西亚法定乘数（Civil Law Act 1956 s.28A(2)(d)）的隐含净贴现率。

马来西亚对未来收入损失用法定乘数：30 岁及以下 16；31 岁以上 (R − 年龄)/2，R 为退休年龄。
1984 年修订文本 R = 55（Mahdzir 引述）；此后文本以 60 为准（本项目检索到的法条文本）。两种都算。
基准：从受伤年龄 x 到退休年龄 R 的生存加权期初年金（工作期收入，不是终身），用七普 C1 寿命表。
注意：这里借用中国寿命表只为把两种“固定年限”规则放在同一把尺子上比较，不是对马来西亚的精算评估；
马来西亚本土结果见 Awang et al. 2017（马来西亚寿命表、4% 时 Ogden 乘数多数年龄高于法定乘数）。
另外复算：Mao 2018 中国参数（存款利率 5.9%、工资增长 13.5%）隐含的净贴现率；全部抵消法 r = 0 下中国法定年限 / 终身年金。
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

PROC = ROOT / "data/processed"
TAB = ROOT / "outputs/tables"


def c1(sex):
    t = pd.read_csv(PROC / "life_tables.csv")
    t = t[(t.area == "全国") & (t.version == "C1") & (t.sex == sex)].sort_values("age")
    return t.lx.values, float(t.mx.values[-1])


def my_multiplier(age, ret):
    if age <= 30:
        return 16.0
    return max((ret - age) / 2.0, 0.5)


ck = Checker("S20")
rows = []
for sex in ("m", "f"):
    lx, ml = c1(sex)
    for ret in (55, 60):
        for age in range(18, ret):
            m = my_multiplier(age, ret)
            work_pv0 = A.annuity(lx, ml, age, 0.0, end=ret)  # 生存加权剩余工作年数
            r_star = A.implied_rate(lx, ml, age, m, end=ret, lo=-0.1, hi=1.0)
            life_pv0 = A.annuity(lx, ml, age, 0.0)
            s_cn = R.statutory_years(age)
            r_cn = A.implied_rate(lx, ml, age, s_cn, lo=-0.1, hi=1.0)
            rows.append(dict(sex=sex, retire=ret, age=age, my_mult=m, work_years_r0=work_pv0,
                             my_ratio_r0=m / work_pv0, my_implied_r=r_star,
                             cn_years=s_cn, life_years_r0=life_pv0, cn_implied_r_lifetime=r_cn))
df = pd.DataFrame(rows)
df.to_csv(TAB / "s20_malaysia_multiplier.csv", index=False)

# 门槛
lx, ml = c1("m")
ck.check("年金在 r=0、end=x+1 时等于 1", abs(A.annuity(lx, ml, 30, 0.0, end=31) - 1) < 1e-12)
ck.check("乘数公式：30 岁 16、40 岁(R=60) 10、40 岁(R=55) 7.5",
         my_multiplier(30, 60) == 16 and my_multiplier(40, 60) == 10 and my_multiplier(40, 55) == 7.5)
sub = df.dropna(subset=["my_implied_r"])
back = [abs(A.annuity(*c1(s), a, r, end=rt) - m) < 1e-6
        for s, rt, a, r, m in sub[["sex", "retire", "age", "my_implied_r", "my_mult"]].itertuples(index=False)]
ck.check("隐含率回代复原乘数", all(back), f"n={len(back)}")
ck.check("无缺失隐含率", df.my_implied_r.notna().all(), f"缺失 {df.my_implied_r.isna().sum()}")

# 汇总
summ = (df[df.age.isin([18, 25, 30, 35, 40, 45, 50])]
        .pivot_table(index=["retire", "age"], columns="sex", values=["my_implied_r", "cn_implied_r_lifetime"])
        .round(4))
summ.to_csv(TAB / "s20_malaysia_summary.csv")
print(summ)

# Mao 2018 参数
mao = 1.059 / 1.135 - 1
ck.check("Mao 2018 隐含净率为负", mao < 0, f"{mao:.4f}")
# 全部抵消法（r=0）下中国规则 / 终身年金（20、40、60 岁）
rat = {}
for sex in ("m", "f"):
    lx, ml = c1(sex)
    for a in (20, 40, 60):
        rat[(sex, a)] = R.statutory_years(a) / A.annuity(lx, ml, a, 0.0)
pd.DataFrame([dict(sex=k[0], age=k[1], ratio_r0=v) for k, v in rat.items()]).to_csv(
    TAB / "s20_total_offset_ratio.csv", index=False)
print("Mao net rate", round(mao, 4), rat)
ck.close()
