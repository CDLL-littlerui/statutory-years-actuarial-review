"""S25 研究设计图（图 1；示意图，不含数据点）。运行：python code/s25_fig_design.py，输出 outputs/figures/fig0_research_design_zh.png。
标签集中在 LAB，换成英文标签即可生成英文版。需要字体 Noto Sans CJK SC。"""
import numpy as np, matplotlib as mpl, matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Circle, Ellipse, FancyArrowPatch, Rectangle, Arc

NAVY, BLUE, ORANGE, RED, GREY, INK = "#1f2f4f", "#2f6db5", "#d9661f", "#c0392b", "#7a7f87", "#222222"
PANEL, YEL, LBLUE, PINK, SKIN, GREEN, RULE = "#f4f3ee", "#fbe7a1", "#c9d9ef", "#e3a9cf", "#f6d7b0", "#3a9a5c", "#c9ccd1"
CJK = "Noto Sans CJK SC"
TEAL, PURPLE = "#1f8a8a", "#7b4fa3"
HC = [BLUE, TEAL, ORANGE, PURPLE]   # H1—H4 的颜色，全图一致
LAB = dict(
    a="规则", b="起草者的四个假设", c="检验量", d="产出", e="寿命表", f="净贴现率", g="判决",
    income="收入标准", years="法定年数", y20="20 年", y5="5 年", age="岁",
    H=["零净贴现", "总量相当", "可以续赔", "跟随余命"], mult="精算乘数", same="各年龄一致",
    test="逐项检验", robust="稳健性", robust2="寿命表 × 净贴现率", table="乘数表", census="人口普查", correct="校正漏报", lt="寿命表及对照表",
    growth="收入增长", bond="国债收益率", period="2006—2025", s=["全年样本", "条款样本", "续赔文书"])


def draw(lab=LAB, font=CJK):
    H = 88
    fig = plt.figure(figsize=(7.2, 7.2*H/144)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 144); ax.set_ylim(0, H); ax.axis("off")
    def T(x, y, s, size=8, color=INK, w="bold", ha="left", va="center", z=8, **k): return ax.text(x, y, s, fontsize=size, color=color, fontweight=w, ha=ha, va=va, fontfamily=font, zorder=z, **k)
    P = lambda patch: ax.add_patch(patch)
    L = lambda xs, ys, color=INK, lw=1.3, z=5, **k: ax.plot(xs, ys, color=color, lw=lw, zorder=z, solid_capstyle="round", **k)
    def panel(x0, x1, y0, y1): P(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=2.6", fc=PANEL, ec="none", zorder=0))
    def tile(x0, y0, w, h, ec, fc="white", lw=1.5): P(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=fc, ec=ec, lw=lw, zorder=2))
    def head(x, y, letter, title):
        P(FancyBboxPatch((x, y - 2.3), 4.6, 4.6, boxstyle="round,pad=0,rounding_size=1.0", fc=NAVY, ec=NAVY, lw=1.0, zorder=3)); T(x + 2.3, y + 0.15, letter, 9, "white", ha="center"); T(x + 6.4, y, title, 9, INK)
    def badge(x, y, s): P(Circle((x, y), 2.1, fc=NAVY, ec=NAVY, zorder=7)); T(x, y + 0.05, s, 10, "white", ha="center", z=9)
    def tri(x, y, c=GREY, s=1.0, d="right"):
        pts = [(-0.9, 1.25), (-0.9, -1.25), (0.9, 0)] if d == "right" else [(-1.25, 0.9), (1.25, 0.9), (0, -0.9)]
        P(Polygon([(x + a*s, y + b*s) for a, b in pts], closed=True, fc=c, ec=c, lw=1.0, zorder=6))
    def doc(x, y, w=7, h=9, n=3, lc=GREY, fc="white", stack=0):
        for k in range(stack, -1, -1):
            P(Polygon([(x + k*.9, y - k*.9), (x + w + k*.9, y - k*.9), (x + w + k*.9, y + h - 1.8 - k*.9), (x + w - 1.8 + k*.9, y + h - k*.9), (x + k*.9, y + h - k*.9)], closed=True, fc=fc, ec=INK, lw=1.3, zorder=3))
        for i in range(n): L([x + 1.2, x + w - 1.6 - (1.6 if i == n - 1 else 0)], [y + h - 2.6 - i*2.0]*2, lc, 1.7, 4)
    def person(x, y, s=1.0, body=LBLUE, hair="#5a3b22"):
        th = np.linspace(0, np.pi, 24); P(Polygon(np.c_[x + 2.3*s*np.cos(th), y + 2.4*s*np.sin(th)], closed=True, fc=body, ec=INK, lw=1.2, zorder=4))
        P(Circle((x, y + 3.5*s), 1.35*s, fc=SKIN, ec=INK, lw=1.2, zorder=5))
        th2 = np.linspace(0.12*np.pi, 0.88*np.pi, 12); P(Polygon(np.c_[x + 1.35*s*np.cos(th2), y + 3.5*s + 1.35*s*np.sin(th2)], closed=True, fc=hair, ec=INK, lw=0.8, zorder=6))
    def coins(x, y):
        for k in range(3): P(Ellipse((x, y + k*1.4), 5.6, 2.2, fc=YEL, ec=INK, lw=1.2, zorder=4 + k))
        T(x, y + 2.85, "¥", 7, "#8a6a12", ha="center")
    def scale(x, y, s=0.64, c=INK):
        L([x, x], [y - 2.9*s, y + 3.0*s], c, 1.5); L([x - 3.4*s, x + 3.4*s], [y + 2.6*s]*2, c, 1.5); L([x - 1.7*s, x + 1.7*s], [y - 2.9*s]*2, c, 1.9)
        for d in (-1, 1):
            cx = x + d*3.4*s; L([cx - 1.5*s, cx, cx + 1.5*s], [y - 0.4*s, y + 2.6*s, y - 0.4*s], c, 1.0)
            th = np.linspace(np.pi, 2*np.pi, 14); P(Polygon(np.c_[cx + 1.6*s*np.cos(th), y - 0.4*s + 1.2*s*np.sin(th)], closed=True, fc=YEL, ec=c, lw=1.1, zorder=6))
    def nodiscount(x, y):
        P(Circle((x, y), 2.6, fc=YEL, ec=INK, lw=1.3, zorder=4)); T(x, y - 0.1, "%", 9, "#8a6a12", ha="center"); ax.plot([x - 2.5, x + 2.5], [y - 2.5, y + 2.5], color=RED, lw=2.2, zorder=9, solid_capstyle="round")
    def renew(x, y):
        P(Arc((x, y), 5.0, 5.0, theta1=40, theta2=330, ec=ORANGE, lw=2.0, zorder=5)); P(Polygon([(x + 1.1, y - 1.0), (x + 3.3, y - 1.5), (x + 2.5, y + 0.6)], closed=True, fc=ORANGE, ec=ORANGE, zorder=6)); T(x, y - 0.1, "+", 10, ORANGE, ha="center")
    def hourglass(x, y):
        P(Polygon([(x - 2.1, y + 2.6), (x + 2.1, y + 2.6), (x, y)], closed=True, fc="white", ec=INK, lw=1.3, zorder=4)); P(Polygon([(x - 2.1, y - 2.6), (x + 2.1, y - 2.6), (x, y)], closed=True, fc=YEL, ec=INK, lw=1.3, zorder=4))
        P(Polygon([(x - 1.0, y + 1.3), (x + 1.0, y + 1.3), (x, y + 0.1)], closed=True, fc=YEL, ec="none", zorder=5)); L([x - 2.6, x + 2.6], [y + 2.6]*2, INK, 2.0); L([x - 2.6, x + 2.6], [y - 2.6]*2, INK, 2.0)
    def magnifier(x, y, r=4.0):
        L([x - r*0.7, x - r*1.65], [y - r*0.7, y - r*1.65], NAVY, 4.2, 6); P(Circle((x, y), r, fc="white", ec=NAVY, lw=2.3, zorder=7)); T(x, y, "r*", 10, NAVY, ha="center", z=9)
    def funnel(x, y):
        P(Polygon([(x - 3.4, y + 2.6), (x + 3.4, y + 2.6), (x + 0.8, y - 0.4), (x + 0.8, y - 2.8), (x - 0.8, y - 2.1), (x - 0.8, y - 0.4)], closed=True, fc=YEL, ec=INK, lw=1.3, zorder=4))
    def clipboard(x, y, w=8, h=10):
        P(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.7", fc="white", ec=INK, lw=1.3, zorder=3)); P(FancyBboxPatch((x + w/2 - 1.7, y + h - 0.8), 3.4, 1.6, boxstyle="round,pad=0,rounding_size=0.4", fc="#c9a26a", ec=INK, lw=1.1, zorder=5))
        for i in range(3):
            yy = y + h - 3.0 - i*2.6; L([x + 1.1, x + 1.8, x + 2.9], [yy + 0.1, yy - 0.7, yy + 0.8], GREEN, 1.6, 6); L([x + 3.9, x + w - 1.2], [yy]*2, LBLUE, 1.8, 4)
    def grid(x, y, w=8, h=8.4):
        P(Rectangle((x, y), w, h, fc="white", ec=INK, lw=1.3, zorder=3)); P(Rectangle((x, y + h*0.75), w, h*0.25, fc=NAVY, ec=INK, lw=1.3, zorder=4)); P(Rectangle((x, y), w*0.3, h*0.75, fc=LBLUE, ec="none", zorder=3.5))
        for k in (0.25, 0.5): L([x, x + w], [y + h*k]*2, INK, 0.9, 5)
        for k in (0.3, 0.65): L([x + w*k]*2, [y, y + h], INK, 0.9, 5)
        L([x, x + w], [y + h*0.75]*2, INK, 1.1, 5)

    # ================= 四列栅格：a b c 在上，e f g 在下，d（产出）贯通右列 =================
    X = [(1, 34.5), (38.5, 78), (82, 115.5), (119.5, 143)]; XB = (36.5, 80, 117.5)
    Y0, Y1, yh = 50, 81, 84.8; B0, B1, bh = 3, 40.5, 44.6
    for (x0, x1), l in zip(X[:3], "abc"): panel(x0, x1, Y0, Y1); head(x0, yh, l, lab[l])
    for (x0, x1), l in zip(X[:3], "efg"): panel(x0, x1, B0, B1); head(x0, bh, l, lab[l])
    panel(X[3][0], X[3][1], B0, Y1); head(X[3][0], yh, "d", lab["d"])
    for xb in XB: badge(xb, (Y0 + Y1)/2, "→")
    badge(XB[0], (B0 + B1)/2, "+"); badge(XB[1], (B0 + B1)/2, "+"); badge(XB[2], (B0 + B1)/2, "→")
    def pill(x, y, i): ax.text(x, y, f"H{i}", fontsize=7, color="white", fontweight="bold", ha="center", va="center", fontfamily=font, zorder=8, bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.8", fc=HC[i-1], ec=HC[i-1], lw=1.0))
    # a 规则
    coins(6.2, Y0 + 24.2); T(10.6, Y0 + 25.7, lab["income"]); T(21.4, Y0 + 25.7, "×", 10, GREY, ha="center"); T(23.4, Y0 + 25.7, lab["years"], color=RED)
    ox, oy, sx, sy = 4.6, Y0 + 5.6, 0.27, 0.64
    L([ox, ox + 100*sx], [oy, oy], GREY, 1.1, 3); L([ox, ox], [oy, oy + 23*sy], GREY, 1.1, 3)
    P(Polygon(np.c_[ox + np.array([0, 60, 75, 100, 100, 0])*sx, oy + np.array([20, 20, 5, 5, 0, 0])*sy], closed=True, fc="#f7dcd8", ec="none", zorder=2))
    L(ox + np.array([0, 60, 75, 100])*sx, oy + np.array([20, 20, 5, 5])*sy, RED, 2.6, 5)
    for a in (60, 75): L([ox + a*sx]*2, [oy, oy - 0.9], GREY, 1.1, 3); T(ox + a*sx, oy - 2.8, f"{a}", 8, GREY, "regular", ha="center")
    T(ox + 100*sx + 0.6, oy - 2.8, lab["age"], 8, GREY, "regular", ha="right")
    T(ox + 30*sx, oy + 10*sy, lab["y20"], 12, RED, ha="center"); T(ox + 88*sx, oy + 5*sy + 2.6, lab["y5"], 9, RED, ha="center")
    # b 四个假设（四种颜色贯穿全图）
    for i, (t1, icon) in enumerate(zip(lab["H"], (nodiscount, scale, renew, hourglass))):
        c = HC[i]; bx, by = 39.7 + (i % 2)*19.1, Y0 + 16.4 - (i // 2)*14.4; tile(bx, by, 18.0, 13.2, c)
        icon(bx + 4.1, by + 6.6); T(bx + 8.0, by + 9.3, f"H{i+1}", 10, c); T(bx + 8.0, by + 4.0, t1, 8)
    # c 检验量
    tile(83.8, Y0 + 23.2, 13.2, 6.2, NAVY); T(90.4, Y0 + 26.2, lab["mult"], color=NAVY, ha="center"); T(98.75, Y0 + 26.2, "=", 10, GREY, ha="center"); tile(100.5, Y0 + 23.2, 13.2, 6.2, RED); T(107.1, Y0 + 26.2, lab["years"], color=RED, ha="center")
    cx0, cy0 = 85.2, Y0 + 5.4; L([cx0, cx0 + 28.4], [cy0, cy0], GREY, 1.1, 3); L([cx0, cx0], [cy0, cy0 + 13.6], GREY, 1.1, 3)
    L([cx0 + 1.2, cx0 + 16], [cy0 + 8.4]*2, BLUE, 2.4, 5, ls=(0, (4, 2.2))); T(cx0 + 1.2, cy0 + 11.3, lab["same"], 8, BLUE)
    xx = np.linspace(cx0 + 1.2, cx0 + 13, 60); L(xx, cy0 + 3.6 + 1.6*np.sin((xx - cx0)/2.0 + 0.6), ORANGE, 2.6, 5, ls=(0, (1, 1.7))); T(cx0 + 15.6, cy0 + 3.6, "?", 12, ORANGE, ha="center")
    magnifier(108.8, Y0 + 13.6)
    T(cx0 + 28.4 + 0.6, cy0 - 2.8, lab["age"], 8, GREY, "regular", ha="right")
    # d 产出（右列贯通）
    gx = (X[3][0] + X[3][1])/2; d1, d2 = 52.6, 27.4
    T(gx, 77.2, lab["test"], ha="center"); tile(gx - 9.6, 56.4, 19.2, 17.8, RULE, lw=1.2)                    # 四个假设各占一行，结论待填
    for i in range(4):
        yy = 71.6 - i*4.2; pill(gx - 6.4, yy, i + 1); L([gx - 2.8, gx + 4.2], [yy]*2, LBLUE, 1.8, 4); P(Rectangle((gx + 5.6, yy - 1.1), 2.2, 2.2, fc="white", ec=INK, lw=1.1, zorder=4))
    L([X[3][0] + 2.5, X[3][1] - 2.5], [d1]*2, RULE, 0.9, 1)
    T(gx, 48.4, lab["robust"], ha="center")                                                                  # 稳健性：寿命表 × 净贴现率的组合
    for r_ in range(3):
        for c_ in range(4): P(FancyBboxPatch((gx - 7.2 + c_*3.8, 34.6 + r_*3.8), 3.0, 3.0, boxstyle="round,pad=0,rounding_size=0.5", fc=LBLUE if (r_ + c_) % 2 else "#e3ecf7", ec=BLUE, lw=0.9, zorder=3))
    T(gx, 30.8, lab["robust2"], 8, GREY, "regular", ha="center")
    L([X[3][0] + 2.5, X[3][1] - 2.5], [d2]*2, RULE, 0.9, 1)
    grid(gx - 6.5, 11.8, w=13, h=11.4); T(gx, 7.2, lab["table"], 10, NAVY, ha="center")
    # e 寿命表：普查 → 校正 → 寿命表
    pill(X[0][1] - 13.6, bh, 1); pill(X[0][1] - 8.4, bh, 2); pill(X[0][1] - 3.2, bh, 4)
    doc(4.4, 28.0, w=6.4, h=8.2, stack=2); T(15.0, 32.2, lab["census"]); person(27.6, 28.4, 0.72, LBLUE); person(30.9, 28.4, 0.72, PINK)
    tri(7.8, 23.9, d="down"); funnel(7.8, 19.2); T(15.0, 19.4, lab["correct"], color=ORANGE); tri(7.8, 14.3, d="down")
    sx0, sy0 = 4.4, 5.4; L([sx0, sx0 + 8.8], [sy0, sy0], GREY, 1.1, 3); L([sx0, sx0], [sy0, sy0 + 6.8], GREY, 1.1, 3)
    a = np.linspace(0, 1, 40); f1 = 1/(1 + np.exp((a - 0.78)*14)); f2 = 1/(1 + np.exp((a - 0.68)*13))
    L(sx0 + a*8.6, sy0 + f2/f2[0]*5.8, LBLUE, 1.8, 4); L(sx0 + a*8.6, sy0 + f1/f1[0]*5.8, BLUE, 2.2, 5); T(15.0, 8.6, lab["lt"])
    # f 净贴现率
    pill(X[1][1] - 8.4, bh, 1); pill(X[1][1] - 3.2, bh, 2)
    ex, ey, ew, eh = 42.6, 12.6, 31.6, 23.0; L([ex, ex + ew], [ey, ey], GREY, 1.1, 3); L([ex, ex], [ey, ey + eh], GREY, 1.1, 3)
    t = np.linspace(0, 1, 50); xs = ex + 0.6 + t*(ew - 1.2); yi = ey + 18.0 - 8.0*t + 0.9*np.sin(9*t); yb = ey + 6.4 - 2.6*t + 0.6*np.sin(7*t + 1)
    ax.fill_between(xs, yb, yi, color="#fbe9d8", zorder=2, lw=0); L(xs, yi, ORANGE, 2.4, 5); L(xs, yb, BLUE, 2.4, 5)
    T(ex + ew, ey + 20.4, lab["growth"], color=ORANGE, ha="right"); T(ex + 2.0, ey + 2.0, lab["bond"], color=BLUE)
    k = 20; P(FancyArrowPatch((xs[k], yb[k] + 0.7), (xs[k], yi[k] - 0.7), arrowstyle="<->", mutation_scale=8, lw=1.4, color=NAVY, zorder=6)); T(xs[k] + 1.6, (yb[k] + yi[k])/2, "r", 12, NAVY)
    T(ex + ew/2, 7.2, lab["period"], 9, INK, ha="center")
    # g 判决
    pill(X[2][1] - 3.2, bh, 3)
    for k, (n, t1, c) in enumerate(zip(("100", "70", "153"), lab["s"], (NAVY, NAVY, HC[2]))):
        yy = 32.4 - k*11.2; doc(85.6, yy - 3.6, w=6.0, h=7.4, n=2, stack=1); T(101.4, yy, n, 12, c, ha="right"); T(103.8, yy, t1)
    return fig



if __name__ == "__main__":
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "outputs", "figures", "fig0_research_design_zh.png")
    mpl.rcParams.update({"font.size": 9, "savefig.dpi": 400})
    with plt.xkcd(scale=0.6, length=90, randomness=2):
        mpl.rcParams["font.family"] = [CJK]; mpl.rcParams["path.effects"] = []
        fig = draw(); fig.savefig(out, dpi=400, bbox_inches="tight"); plt.close(fig)
    print("saved", out)
