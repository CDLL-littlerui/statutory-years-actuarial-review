"""S24: 初稿数字一致性的补充核对（s23 未覆盖的部分）。用法：python code/s24_consistency_extra.py manuscript.txt manuscript.xml（稿件不在本仓库内）。"""
import sys, os, re, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import TAB, RAW, Checker
if len(sys.argv) < 3: sys.exit("usage: python " + sys.argv[0] + " manuscript.txt manuscript.xml")
T = open(sys.argv[1]).read()
X = open(sys.argv[2]).read()
ck = Checker("S24 初稿数字一致性（补充）")
def has(s, label=None): ck.check((label or s), s in T, "" if s in T else "正文未找到：" + s)
rd = lambda f, **k: pd.read_csv(os.path.join(TAB, f), **k)
pct = lambda v, d=1: f"{v*100:.{d}f}%".replace("-", "−")
def tables():
    out = []
    for tm in re.finditer(r"<table.*?</table>", X, re.S):
        out.append([[re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<cell.*?</cell>", r, re.S)] for r in re.findall(r"<row.*?</row>", tm.group(0), re.S)])
    return out
TB = tables()
find_tab = lambda head: next(t for t in TB if head in "|".join(t[0]))

# ---- 表 2：法定年数与余命
s10 = rd("s10_drafter_check_remaining_life.csv").set_index("age"); t2 = find_tab("2000 年余命")
for r in t2[1:]:
    a = int(r[0]); exp = [str(int(s10.statute[a])), ("—" if np.isnan(s10["2000_remaining(cited)"][a]) else f"{s10['2000_remaining(cited)'][a]:.2f}"), f"{s10.C1_m[a]:.2f}", f"{s10.C1_f[a]:.2f}"]
    ck.check(f"表2 {a}岁", r[1:] == exp, f"{r[1:]} vs {exp}")
has(f"75 岁的差距扩大到 {s10.C1_m[75]-5:.1f} 年（男）和 {s10.C1_f[75]-5:.1f} 年（女）")
ck.check("起草者引用值：78.36−60、81.39−70、83.69−75", np.allclose([78.36-60, 81.39-70, 83.69-75], [s10['2000_remaining(cited)'][a] for a in (60, 70, 75)]))

# ---- 4.1 / 4.3 文字
U = rd("s21_unisex_implied.csv"); m, f, u = (U[U.sex == s].set_index("age").r_star for s in "mfu")
has(f"从 20 岁的约 {pct(m[20])}（男）和 {pct(f[20])}（女）")
has(f"在 75 岁达到 {pct(m[75])} 和 {pct(f[75])}"); has(f"（20 岁 {pct(u[20])}，60 岁 {pct(u[60])}，75 岁 {pct(u[75])}）")
has(f"上升约 {(m[75]-m[74])*100:.1f} 个百分点（男）和 {(f[75]-f[74])*100:.1f} 个百分点（女）")
ck.check("90 岁隐含率为负（男、女、合并）", m[90] < 0 and f[90] < 0 and u[90] < 0)
ck.check("摘要：75 岁 16%—18%", round(m[75]*100) == 16 and round(f[75]*100) == 18, f"{m[75]:.3f} {f[75]:.3f}")
I = rd("implied_rates_national.csv"); _i = I[I.sex == "m"].set_index("age").implied_r_B1; _c = m.index.intersection(_i.dropna().index); ck.check("implied_rates_national 与 s21_unisex 的男性隐含率一致", np.allclose(_i[_c], m[_c], atol=1e-6), f"{len(_c)} 个年龄")

# ---- 4.2 观测率下的比例、工资倍数
M = rd("multipliers_national.csv"); S = rd("s13_net_discount_annual.csv")
r5 = np.prod(1 + S[S.year.between(2021, 2025)].net_income) ** (1/5) - 1
sys.path.insert(0, os.path.dirname(__file__))
c = rd("s21_consumption_deduction.csv")
import actuarial as A
_lt = pd.read_csv(os.path.join(os.path.dirname(TAB.rstrip("/")) if False else os.path.join(os.path.dirname(__file__), "..", "data", "processed"), "life_tables.csv"))
def _ratio(sx, age, r):
    t = _lt[(_lt.area == "全国") & (_lt.version == "C1") & (_lt.sex == sx)].sort_values("age"); return 20 / A.annuity(t.lx.values, float(t.mx.values[-1]), age, r)
has(f"取最近五年的平均值 −2.6% 时为 {_ratio('m',20,r5)*100:.0f}%（{_ratio('f',20,r5)*100:.0f}%）", "4.2 r=−2.6% 时 20 岁比例（由寿命表重算）")
W = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "data", "processed", "who_comparison.csv")); wd = -W[W.age >= 20]["diff"]
has(f"预期余命低 {wd.min():.1f} 至 {wd.max():.1f} 岁", "3.1 与 WHO 2019、2021 年表的差")
ck.check("工资 / 收入 = 2.3 倍", abs(129441/56502 - 2.3) < 0.05, f"{129441/56502:.3f}"); has("56,502 元"); has("129,441 元")
ck.check("Mao：1.0592/1.1354 − 1 ≈ −6.7%", abs((1.0592/1.1354 - 1) + 0.067) < 0.0006)

# ---- 4.4 基准
g = lambda s, a, r, col: M[(M.sex == s) & (M.age == a) & np.isclose(M.r, r)][col].iloc[0]
has(f"20 岁男性的精算乘数为 {g('m',20,.01,'B3_worklife'):.1f}（女性 {g('f',20,.01,'B3_worklife'):.1f}）")
has(f"75 岁男性的精算乘数只有 {g('m',75,.01,'B3_worklife'):.1f} 年，60 岁也只有 {g('m',60,.01,'B3_worklife'):.1f} 年")
def cross(s, col, D=None):
    d = (M[(M.sex == s) & np.isclose(M.r, .01)] if D is None else D[D.sex == s]).sort_values("age"); d = d[d.age >= 16]
    return int(d[d["statutory"] > d[col]].age.min())
has(f"男性从 {cross('m','B3_worklife')} 岁起、女性从 {cross('f','B3_worklife')} 岁起")
R = rd("s6_retirement.csv")
has(f"这一转折点是男性 {cross('m','B2_new',R)} 岁、女性 {cross('f','B2_new',R)} 岁"); has(f"是 {cross('m','B2_old',R)} 岁和 {cross('f','B2_old',R)} 岁")
d1 = find_tab("B3 就业概率加权")
fmt = lambda v: "0" if v < 0.05 else f"{v:.1f}"
for r in d1[1:]:
    a = int(r[0]); exp = [f"{g('m',a,.01,k):.1f} / {g('f',a,.01,k):.1f}" if k == "B1_lifetime" else f"{fmt(g('m',a,.01,k))} / {fmt(g('f',a,.01,k))}" for k in ("B1_lifetime", "B2_to_retirement", "B3_worklife")]
    ck.check(f"表D1 {a}岁", r[2:] == exp, f"{r[2:]} vs {exp}")

# ---- 5.1 稳健性
R7 = rd("s7_robustness.csv")
has(f"20 岁的隐含净贴现率为 {pct(R7[R7.sex=='m'].imp20.min())} 至 {pct(R7[R7.sex=='m'].imp20.max())}（男）和 {pct(R7[R7.sex=='f'].imp20.min())} 至 {pct(R7[R7.sex=='f'].imp20.max())}（女）")
has(f"男性 {R7[R7.sex=='m'].B3_cross_age_r1.min()} 至 {R7[R7.sex=='m'].B3_cross_age_r1.max()} 岁、女性 {R7[R7.sex=='f'].B3_cross_age_r1.min()} 至 {R7[R7.sex=='f'].B3_cross_age_r1.max()} 岁")
ck.check("六种设定下 20 岁隐含率都不低于 4.4%", R7.imp20.min() >= 0.044, f"{R7.imp20.min():.4f}；设定数 {R7.variant.nunique()}"); ck.check("5.1 设定数为六", R7.variant.nunique() == 6, str(sorted(R7.variant.unique())))
R18 = rd("s18_oldage_robustness_summary.csv")
ck.check("S18：十种设定 × 两性 = 20 组，峰值全部在 75 岁", len(R18) == 20 and (R18.peak_age == 75).all(), f"{len(R18)} 组")
mm, ff = R18[R18.sex == "m"], R18[R18.sex == "f"]
has(f"75 岁的隐含净贴现率为男性 {pct(mm.r75.min())} 至 {pct(mm.r75.max())}，女性 {pct(ff.r75.min())} 至 {pct(ff.r75.max())}")
has(f"跳升为 {R18.jump75.min()*100:.1f} 至 {R18.jump75.max()*100:.1f} 个百分点")
has(f"相当于精算乘数的 {mm.ratio75_r0.min()*100:.0f}% 至 {mm.ratio75_r0.max()*100:.0f}%（男）和 {ff.ratio75_r0.min()*100:.0f}% 至 {ff.ratio75_r0.max()*100:.0f}%（女）")

# ---- 表 3：三种漏报校正
L = rd("s19_liting_vs_C1_long.csv"); t3 = find_tab("李婷等（2022）结构")
sg = lambda v: ("+" if v > 0 else "−") + f"{abs(v)*100:.1f}%"
def row(a, signed=False):
    fm = sg if signed else pct
    return [f"{fm(L[(L.sex=='m')&(L.age==a)][k].iloc[0])} / {fm(L[(L.sex=='f')&(L.age==a)][k].iloc[0])}" for k in ("r_C1", "r_LTc", "r_LT25c")]
ck.check("表3 75岁", t3[1][1:] == row(75), f"{t3[1][1:]} vs {row(75)}"); ck.check("表3 85岁", t3[2][1:] == row(85), f"{t3[2][1:]} vs {row(85)}")
e90 = row(90, True); e90[0] = e90[0].replace("+", ""); ck.check("表3 90岁", [x.replace("+", "") for x in t3[3][1:]] == [x.replace("+", "") for x in e90], f"{t3[3][1:]} vs {e90}")
def first_ge(s, k): d = L[(L.sex == s) & (L.age >= 76)].sort_values("age"); return int(d[d[k] >= 1].age.min())
exp = [f"{first_ge('m',k)} / {first_ge('f',k)}" for k in ("ratio_r0_C1", "ratio_r0_LTc", "ratio_r0_LT25c")]
ck.check("表3 法定5年超过余命的年龄", t3[4][1:] == exp, f"{t3[4][1:]} vs {exp}")
ages = [int(x) for e in exp for x in e.split(" / ")]; ck.check("“88 岁至 93 岁”区间", min(ages) == 88 and max(ages) == 93, str(ages))
s19 = rd("s19_liting_vs_C1_summary.csv").set_index("sex")
has(f"（男 {s19.e0_LT['m']:.2f} 岁，女 {s19.e0_LT['f']:.2f} 岁）"); has("（74.73 岁和 80.17 岁）"); has(f"（男 {s19.C1_factor['m']:.3f}，女 {s19.C1_factor['f']:.3f}）")
has("男 79.23 岁、女 84.23 岁"); has("（男 75.37 岁，女 80.88 岁）"); has("77.96 岁"); has("77.93 岁")

# ---- 6.1 条款样本
s9 = rd("s9_summary.csv", index_col=0).n
has(f"{s9['摘录中有法院认定的算式']} 份的摘录包含法院认定的计算式（死亡赔偿金 {s9['其中死亡赔偿金']} 份，残疾赔偿金 {s9['其中残疾赔偿金']} 份）")
ck.check("条款样本：无一超过 20 年", s9["年数>20"] == 0); has(f"{s9['年龄明示且可核对']} 份判决写明了受害人或被扶养人的年龄"); ck.check("年龄全部与条文一致", s9["年龄明示且可核对"] == s9["年龄递减与条文一致"])
has(f"另有 {s9['年数<20且年龄未明示（由年数可推知≥61岁）']} 份的年数少于 20 年但未写明年龄")
has(f"{s9['收入标准=本省2023年']} 份采用本省 2023 年的数值，{s9['收入标准=本省2022年']} 份采用 2022 年的数值，{s9['收入标准=本省2021年']} 份采用 2021 年的数值，{s9['收入标准=地级市标准']} 份采用高于全省数值的地级市标准")
ck.check("第 18 条适用数为 0", s9["实际适用第18条（经常居住地更高标准）"] == 0); has(f"{s9['算式可完整核对']} 份的计算式可以完整复核，其中 {s9['算术不一致（>1元）']} 份有 40 元的出入")
ar = rd("s9_arithmetic.csv"); bad = ar[ar.arith_diff.abs() > 1]; ck.check("算式出入为 40 元", len(bad) == 1 and abs(abs(bad.arith_diff.iloc[0]) - 40) < 0.5, str(bad.arith_diff.tolist()))
cnt = json.load(open(os.path.join(RAW, "pkulaw", "COUNTS_2026-12-05.json")))["counts"]
ck.check("引言：条款原文判决超过 40 万份", cnt["七十五周岁以上的，按五年计算"] == 409471); ck.check("续赔文书 175 份", cnt["继续给付残疾赔偿金"] == 175)
has("17,249 份"); has("112,496 份")

# ---- 6.2 续赔
a = rd("s16_art19_summary.csv", index_col=0).value
ck.check("175 = 3 重复 + 19 无关 + 153", a.docs_total == 175 and a.duplicates == 3 and a.not_art19 == 19 and a.art19_docs == 153)
has(f"归并为 {int(a.clusters_art19)} 个案件"); has(f"{a.doc_grant_rate*100:.1f}% 的续赔请求得到全部或部分支持"); ck.check("按案件的支持率同为 68.9%", round(a.case_grant_rate*100, 1) == round(a.doc_grant_rate*100, 1), f"{a.case_grant_rate}")
tr = rd("s16_art19_trend.csv").set_index("period")["支持率"]; has(f"从 2014 至 2016 年的 {tr['2014–16']*100:.0f}% 升至 2023 至 2026 年的 {tr['2023–26']*100:.0f}%")
dn = rd("s16_art19_denial_categories.csv"); o = rd("s16_art19_outcomes.csv").set_index("dc_outcome")
has(f"在驳回的 {o['文书数']['驳回']} 份文书中"); ck.check("驳回理由合计等于驳回文书数", dn["文书数"].sum() == o["文书数"]["驳回"], f"{dn['文书数'].sum()}")
has(f"（{dn['文书数'][0]} 份）；其次是前次赔偿已一次性了结或已经续赔过一次（{dn['文书数'][1]} 份），以及原定年限尚未届满（{dn['文书数'][2]} 份）")
yg = rd("s16_art19_years_granted.csv").set_index("years_granted")["案件数"]
has(f"在能够确定年数的 {yg.sum()} 个案件中，{yg[5]} 个判给 5 年，{yg[10]} 个判给 10 年；另有 {yg[yg.index<5].sum()} 个案件")
ag = rd("s16_art19_age.csv", index_col=0).value
ck.check("受害人年龄：38 是文书数（案件数为 34）", f"在写明年龄的 {int(ag.n_docs)} 份文书中，年龄中位数为 {int(ag['median'])} 岁" in T, f"n_docs={ag.n_docs}, n_cases={ag.n_cases}, median={ag['median']}, share≥75={ag.share_ge75}")
cd = pd.read_csv(os.path.join(RAW, "pkulaw", "art19_coded_final.csv")).set_index("idx"); flips = [21, 31, 47, 67, 74, 149, 165]  # 二审文书记载一审结论相反（见 note 列）
ck.check("至少 7 份二审改变结论（逐份核对 note）", all(cd.level[i] == "二审" and any(k in str(cd.note[i]) for k in ("改判", "撤销")) for i in flips), str({i: cd.dc_outcome[i] for i in flips}))
ps = rd("s16_art19_province_split.csv"); ck.check("10 个省份内驳回与支持并存", len(ps) == 10 and (ps.iloc[:, 1:] > 0).all().all(), f"{len(ps)}")

# ---- 7.2 其他项目
dp = rd("s6_dependants.csv"); k0 = dp[(dp.kind == "未成年子女") & (dp.dep_age == 0)].ratio.iloc[0]; has(f"两者之比为 {k0:.2f}")
par = dp[(dp.kind != "未成年子女") & (dp.dep_age == 75)]; ck.check("75 岁母亲：精算乘数 10.9、46%", any(abs(r.actuarial - 10.9) < 0.05 and round(r.ratio*100) == 46 for r in par.itertuples()), par.to_string())
t3r = rd("s6_three_regimes.csv").set_index("age")
has(f"只相当于精算值的 {t3r.work_injury_ratio[20]*100:.0f}%，对 75 岁死者则是精算值的 {t3r.work_injury_ratio[75]:.1f} 倍；国家赔偿对 80 岁死者是精算值的 {t3r.state_ratio[80]:.1f} 倍")
ck.check("4.2 与 7.2 的 47% 一致（男性，r=1%）", round(t3r.tort_ratio[20]*100) == round(20/g('m', 20, .01, 'B1_lifetime')*100))

# ---- 跨节一致
ck.check("r=0 时年初给付乘数 = 余命 + 约 0.5（表1 与表2 口径）", abs(g('m', 60, 0, 'B1_lifetime') - s10.C1_m[60] - 0.5) < 0.06, f"{g('m',60,0,'B1_lifetime'):.2f} vs {s10.C1_m[60]:.2f}")
P = rd("s21_proposed_multipliers.csv"); P = P[P.sex == "u"].set_index("age"); G = rd("s21_grid_step.csv"); G = G[G.sex == "u"]
for a in (20, 40, 60, 75):
    st = 20 if a <= 60 else 5; v = G[(G.scenario == "r=+0%") & (G.age == a)].ratio.iloc[0]
    ck.check(f"表4 与表D2 互相一致（r=0，{a}岁）", abs(st / P['r+0'][a] - v) < 0.006, f"{st/P['r+0'][a]:.3f} vs {v:.3f}")
ck.close()
