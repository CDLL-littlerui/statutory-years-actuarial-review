"""S23: 初稿正文数字与结果表的一致性核对。用法：python code/s23_consistency.py manuscript.txt manuscript.xml（稿件的纯文本导出和带标签导出；稿件不在本仓库内）。"""
import sys, os, re
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import TAB, RAW, Checker
if len(sys.argv) < 3: sys.exit("usage: python " + sys.argv[0] + " manuscript.txt manuscript.xml")
T = open(sys.argv[1]).read()
ck = Checker("S23 初稿数字一致性")
def has(s, label=None): ck.check((label or s), s in T, "" if s in T else "正文未找到：" + s)
pct = lambda v, d=1: f"{v*100:.{d}f}%".replace("-", "−")

U = pd.read_csv(os.path.join(TAB, "s21_unisex_implied.csv")); M = pd.read_csv(os.path.join(TAB, "multipliers_national.csv"))
u = U[U.sex == "u"].set_index("age"); m = U[U.sex == "m"].set_index("age"); f = U[U.sex == "f"].set_index("age")
# 表 1 各行
for a in (20, 40, 60, 70, 74, 75, 80, 85, 90):
    q = lambda s, r: M[(M.sex == s) & (M.age == a) & np.isclose(M.r, r)].B1_lifetime.iloc[0]
    row = f"{q('m',-.02):.1f} / {q('f',-.02):.1f}"; has(row, f"表1 {a}岁 r=−2%")
    has(f"{q('m',0):.1f} / {q('f',0):.1f}", f"表1 {a}岁 r=0"); has(f"{q('m',.01):.1f} / {q('f',.01):.1f}", f"表1 {a}岁 r=1%"); has(f"{q('m',.02):.1f} / {q('f',.02):.1f}", f"表1 {a}岁 r=2%")
    has(f"{pct(m.r_star[a])} / {pct(f.r_star[a])}", f"表1 {a}岁 隐含率 男/女"); has(pct(u.r_star[a]), f"表1 {a}岁 隐含率 合并")
# 4.2 比例
c = pd.read_csv(os.path.join(TAB, "s21_consumption_deduction.csv"))
g = lambda s, a, r, d: c[(c.sex == s) & (c.age == a) & np.isclose(c.r, r) & np.isclose(c.deduction, d, atol=1e-3)].ratio.iloc[0]
has(f"20 岁男性精算乘数的 {g('m',20,0,0)*100:.0f}%（女性 {g('f',20,0,0)*100:.0f}%）"); has(f"40 岁为 {g('m',40,0,0)*100:.0f}%（{g('f',40,0,0)*100:.0f}%）")
has(f"60 岁为 {g('m',60,0,0)*100:.0f}%（{g('f',60,0,0)*100:.0f}%）"); has(f"20 岁的比例为 {g('m',20,.01,0)*100:.0f}%（{g('f',20,.01,0)*100:.0f}%）")
has(f"20 岁的比例从 {g('u',20,0,0)*100:.0f}% 升至 {g('u',20,0,.25)*100:.0f}%，40 岁从 {g('u',40,0,0)*100:.0f}% 升至 {g('u',40,0,.25)*100:.0f}%")
has(f"分别为 {g('u',20,0,1/3)*100:.0f}% 和 {g('u',40,0,1/3)*100:.0f}%"); has(f"从 {g('u',60,0,0)*100:.0f}% 升至 {g('u',60,0,.25)*100:.0f}% 和 {g('u',60,0,1/3)*100:.0f}%")
# 观测净贴现率
S = pd.read_csv(os.path.join(TAB, "s13_net_discount_annual.csv")); gm = lambda y0, y1: np.prod(1 + S[S.year.between(y0, y1)].net_income) ** (1 / (y1 - y0 + 1)) - 1
has(f"全期的几何平均为 {pct(gm(2006,2025))}，2014 至 2025 年为 {pct(gm(2014,2025))}，最近五年（2021 至 2025 年）为 {pct(gm(2021,2025))}")
ck.check("观测净贴现率全部为负", (S.net_income < 0).all()); has(f"2020 年的 {pct(S.set_index('year').net_income[2020])}")
o5 = S[S.year.between(2021, 2025)].net_income; has(f"在 {pct(o5.min())} 至 {pct(o5.max())} 之间", "图2 alt 观测带范围")
# 盈亏平衡增长率（10 年期 1.65%）
be = lambda s, a: (1.0165) / (1 + (m if s == 'm' else f).r_star[a]) - 1
sg = lambda v: ("+" if v > 0 else "−") + f"{abs(v)*100:.1f}%"
has(f"每年 {sg(be('m',20))}（男）和 {sg(be('f',20))}（女）"); has(f"这一数字是 {sg(be('m',75))} 和 {sg(be('f',75))}"); has(f"盈亏平衡增长率为 {sg(be('m',60))} 和 {sg(be('f',60))}")
# 未成年人
mn = pd.read_csv(os.path.join(TAB, "s21_minors.csv")); x = mn[mn.sex == "u"].set_index("age")
has(f"从 {x.life_r0[0]:.1f} 降至 {x.deferred_r0[0]:.1f}，10 岁的从 {x.life_r0[10]:.1f} 降至 {x.deferred_r0[10]:.1f}")
has(f"隐含净贴现率为 {pct(x.r_star_deferred[0])} 和 {pct(x.r_star_deferred[10])}，低于终身收入基准下的 {pct(x.r_star_life[0])} 和 {pct(x.r_star_life[10])}")
has(f"精算乘数为 {x.deferred_r1[0]:.1f} 和 {x.deferred_r1[10]:.1f}")
# 表 4
G = pd.read_csv(os.path.join(TAB, "s21_grid_step.csv")); G = G[G.sex == "u"].pivot(index="scenario", columns="age", values="ratio")
X = re.sub(r"<[^>]+>", "", open(sys.argv[2]).read()); i0 = X.find("净贴现率情景20 岁"); seg = X[i0:X.find("基准为终身收入", i0)] if i0 >= 0 else ""
cells = re.findall(r"0\.\d\d|1\.\d\d", re.sub(r"[−-]?\d(\.\d)?%", " ", re.sub(r"前 \d+ 年", " ", seg)))
exp = [f"{G.loc[s, a]:.2f}" for s in ["r=-3%", "r=-2%", "r=-1%", "r=+0%", "r=+1%", "r=+2%", "r=+3%", "前10年-2.6%，此后0%", "前10年-2.6%，此后1%", "前20年-2.6%，此后0%", "前20年-2.6%，此后1%"] for a in (20, 40, 60, 75)]
ck.check("表4 全部 44 格与结果表一致", cells == exp, f"{sum(a!=b for a,b in zip(cells,exp))} 处不同，共 {len(cells)} 格" if cells != exp else "")
# 表 D2
P = pd.read_csv(os.path.join(TAB, "s21_proposed_multipliers.csv")); P = P[P.sex == "u"]
for _, r in P.iterrows(): ck.check(f"表D2 {int(r.age)}岁", all(f">{v}<" in open(sys.argv[2]).read() for v in (f"{r['r-1']:.1f}", f"{r['r+0']:.1f}", f"{r['r+1']:.1f}")))
# 判决样本
s22 = pd.read_csv(os.path.join(TAB, "s22_sample2024c_summary.csv"), index_col=0).value
has(f"{s22['摘录含赔偿金年数']} 份的摘录包含赔偿年数，{s22['年数=20']} 份为 20 年，{s22['年数<20']} 份少于 20 年"); has(f"{s22['写明年龄且有年数']} 份同时写明了受害人的年龄，其中 {s22['年龄与年数一致']} 份")
has(f"{s22['算式可完整复核']} 份的算式可以完整复核"); has(f"，{s22['引用年龄递减条款原文']} 份引用了年龄递减条款的原文"); has(f"{s22['收入标准：本省2023年']} 份采用本省 2023 年的数值，{s22['收入标准：本省2022年']} 份采用 2022 年的数值")
a = pd.read_csv(os.path.join(TAB, "s21_art19_original_award.csv")); dec = a[a.dc_outcome.isin(["支持", "部分支持", "驳回"])]
k = lambda g: (len(dec[dec.grp == g]), int(dec[dec.grp == g].ok.sum()))
has(f"{int((a.grp!='unknown').sum())} 份记载了原赔偿的年限"); has(f"前者 {k('<20')[0]} 份中有 {k('<20')[1]} 份，后者 {k('>=20')[0]} 份中有 {k('>=20')[1]} 份")
g20 = a[a.grp == ">=20"]; has(f"{len(g20)} 份为 20 年或以上，其中 {int((g20.first_year_in_text<2004).sum())} 份")
ck.close()
