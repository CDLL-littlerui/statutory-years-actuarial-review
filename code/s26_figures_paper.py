"""S26 正文图 2（法定年数与精算乘数）和图 3（隐含净贴现率）。运行：python code/s26_figures_paper.py。
输入 outputs/tables 下的 multipliers_national.csv、implied_rates_national.csv、s21_unisex_implied.csv、s7_robustness.csv、
s13_net_discount_annual.csv；输出 outputs/figures/fig1_statutory_vs_actuarial_v2.png 和 fig2_implied_rate_v2.png
（文件名沿用早期编号，对应正文图 2 和图 3）。需要字体 Noto Sans CJK SC。"""
import os
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import TAB, FIG

plt.rcParams.update({"font.family": ["Noto Sans CJK SC"], "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 8, "legend.frameon": False, "axes.spines.top": False, "axes.spines.right": False,
                     "xtick.direction": "out", "ytick.direction": "out", "axes.titleweight": "regular", "axes.titlelocation": "left",
                     "savefig.dpi": 400, "savefig.bbox": "tight", "axes.unicode_minus": False})
RED, BLUE, LBLUE, GREY, ORANGE, BLACK = "#b5372b", "#2f5d91", "#b9cde6", "#666666", "#c98a2b", "#222222"

# Methods: fig1_statutory_vs_actuarial_v2.png
# 1. 第七次全国人口普查（2019年11月至2020年10月）全国分单岁死亡率，按性别统一乘以一个系数，使出生时预期寿命等于官方2020年数值。
# 2. 终身收入基准：每年年初给付1、给付至死亡的生存年金现值；实线为净贴现率0，阴影为净贴现率−2%至+2%。
# 3. 就业概率加权基准：每年给付乘以普查的分年龄、分性别就业率，净贴现率0。
# 4. 法定年数按司法解释：60岁及以下20年，61至74岁为80减年龄，75岁及以上5年。
M = pd.read_csv(os.path.join(TAB, "multipliers_national.csv"))
fig1, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True, gridspec_kw=dict(wspace=0.07))
for ax, s, name in zip(axes, "mf", ["男性", "女性"]):
    q = M[M.sex == s]
    lo = q[np.isclose(q.r, 0.02)].sort_values("age"); hi = q[np.isclose(q.r, -0.02)].sort_values("age"); mid = q[np.isclose(q.r, 0.0)].sort_values("age")
    ax.fill_between(lo.age, lo.B1_lifetime, hi.B1_lifetime, color=LBLUE, alpha=0.7, lw=0)
    ax.plot(mid.age, mid.B1_lifetime, color=BLUE, lw=1.4)
    ax.plot(mid.age, mid.B3_worklife, color=GREY, lw=1.2, ls=(0, (4, 2)))
    ax.step(mid.age, mid.statutory, where="post", color=RED, lw=2.0)
    ax.set_xlim(0, 100); ax.set_ylim(0, 125); ax.set_xticks(range(0, 101, 20)); ax.set_xlabel("受害人年龄（岁）")
    ax.set_title(name, loc="left")
axes[0].set_ylabel("年数（年收入的倍数）")
a = axes[0]
a.annotate("终身收入基准\n实线：净贴现率 0\n阴影：−2% 至 +2%", xy=(22, 54.5), xytext=(40, 88), color=BLUE, fontsize=8, arrowprops=dict(arrowstyle="-", color=BLUE, lw=0.6), va="center")
a.annotate("就业概率加权，净贴现率 0", xy=(40, 15.5), xytext=(47, 44), color=GREY, fontsize=8, arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6))
a.text(2, 23.5, "法定年数", color=RED, fontsize=8)
for a_, l_, dx in [(axes[0], "a", -0.18), (axes[1], "b", -0.06)]: a_.text(dx, 1.02, l_, transform=a_.transAxes, fontsize=10, fontweight="bold", va="bottom", ha="left")
fig1.savefig(os.path.join(FIG, "fig1_statutory_vs_actuarial_v2.png"))

# Methods: fig2_implied_rate_v2.png
# 1. 对每个年龄求使终身年金现值恰好等于法定年数的净贴现率；寿命表为主设定（分性别）和两性合并表。
# 2. 竖条为六种稳健性设定（五种死亡率设定和年末给付）在20、40、60、75岁的最小值到最大值，分性别。
# 3. 水平带为2021至2025年各年观测净贴现率的范围：10年期国债年平均收益率与当年城镇居民人均可支配收入名义增长率之比减1。
I = pd.read_csv(os.path.join(TAB, "implied_rates_national.csv")); U = pd.read_csv(os.path.join(TAB, "s21_unisex_implied.csv")); R = pd.read_csv(os.path.join(TAB, "s7_robustness.csv"))
O = pd.read_csv(os.path.join(TAB, "s13_net_discount_annual.csv")); O = O[O.year.between(2021, 2025)]
print("observed 2021-25:", O[["year", "net_income"]].round(4).values.tolist())
fig2, ax = plt.subplots(figsize=(3.5, 2.9))
ax.axhspan(O.net_income.min() * 100, O.net_income.max() * 100, color=ORANGE, alpha=0.25, lw=0)
ax.axhline(0, color="#aaaaaa", lw=0.7, zorder=0)
for s, c in [("m", BLUE), ("f", RED)]:
    q = I[(I.sex == s) & (I.age.between(0, 90))]
    ax.plot(q.age, q.implied_r_B1 * 100, color=c, lw=1.2)
    for age, col in [(20, "imp20"), (40, "imp40"), (60, "imp60"), (75, "imp75")]:
        v = R[R.sex == s][col] * 100
        ax.plot([age + (1.0 if s == "f" else -1.0)] * 2, [v.min(), v.max()], color=c, lw=2.6, alpha=0.35, solid_capstyle="butt")
u = U[(U.sex == "u") & (U.age <= 90)]
ax.plot(u.age, u.r_star * 100, color=BLACK, lw=1.0, ls=(0, (3, 1.5)))
ax.set_xlim(0, 92); ax.set_ylim(-6, 21); ax.set_xticks(range(0, 91, 15)); ax.set_xlabel("受害人年龄（岁）"); ax.set_ylabel("隐含净贴现率（%）")
ax.text(78.5, 17.5, "女", color=RED, fontsize=8); ax.text(68.5, 13.5, "男", color=BLUE, fontsize=8)
ax.annotate("两性合并", xy=(45, 3.5), xytext=(30, 9.5), color=BLACK, fontsize=8, arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6))
ax.text(2, -3.4, "观测净贴现率，2021—2025 年", color="#8a5a12", fontsize=7)
fig2.savefig(os.path.join(FIG, "fig2_implied_rate_v2.png"))
plt.close(fig1); plt.close(fig2)
print("saved fig1_statutory_vs_actuarial_v2.png, fig2_implied_rate_v2.png")
