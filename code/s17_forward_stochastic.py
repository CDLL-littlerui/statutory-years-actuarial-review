"""S17 前瞻性净贴现率与随机利率模型（回应"历史净贴现率不能代表未来"的质疑）。

一、盈亏平衡收入增速 g*：在当前国债收益率 i 下，要让法定年限恰好等于终身年金（B1），
    未来收入名义增速须为 g* = (1+i)/(1+r*) − 1，r* 为该年龄的隐含净贴现率。
    i 取人民银行统计表最新月末 10 年期与 30 年期收益率（2026-10）。
二、前瞻情景：i 同上，未来收入名义增速 g ∈ {2%, 3%, 4%, 5%}，n = (1+i)/(1+g) − 1，
    计算法定年限 ÷ 终身年金。
三、随机模型：年度净贴现率服从离散 Vasicek 过程
        n_{t+1} = n_t + a(θ − n_t) + σ ε_t,  ε ~ N(0,1)
    a、σ 由 2006—2025 年观测年度净贴现率（10 年期均值收益率 / 城镇居民收入增速）OLS 估计；
    起点 n_0 = 2025 年观测值；长期水平 θ 取三种：历史估计值、前瞻中心情景（30 年期收益率配 4% 收入增速）、
    起草者假设 0。死亡率按七普 C1 校正表（确定性）。每种设定 20,000 条路径。
寿命表：全国 C1 校正表。基准：B1 终身收入。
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
AGES = [20, 30, 40, 50, 60, 65, 70, 75, 80, 85, 90]
G_SCEN = [0.02, 0.03, 0.04, 0.05]
N_PATHS, HORIZON, SEED = 20_000, 121, 20261205


def table(sex, version="C1"):
    t = pd.read_csv(PROC / "life_tables.csv")
    t = t[(t.area == "全国") & (t.sex == sex) & (t.version == version)].sort_values("age")
    return t.lx.values, float(t.mx.values[-1])


def current_yields():
    m = pd.read_csv(PROC / "cgb_monthly.csv")
    m = m[m.pbc_10y.notna() & m.pbc_30y.notna()].sort_values("month")
    last = m.iloc[-1]
    return last.month, last.pbc_10y / 100, last.pbc_30y / 100


def surv_vector(lx, mx_last, x, n):
    """k p_x for k = 0..n-1, with constant-force tail beyond the open age."""
    top = len(lx) - 1
    out = np.empty(n)
    for k in range(n):
        a = x + k
        out[k] = lx[a] / lx[x] if a <= top else lx[top] / lx[x] * np.exp(-mx_last * (a - top))
    return out


def vasicek_fit(n):
    y = np.diff(n)
    X = np.column_stack([np.ones(len(n) - 1), n[:-1]])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    a = -b[1]
    theta = b[0] / a
    resid = y - X @ b
    sigma = resid.std(ddof=2)
    return a, theta, sigma


def simulate(n0, a, theta, sigma, rng, paths=N_PATHS, T=HORIZON):
    n = np.empty((paths, T))
    n[:, 0] = n0
    eps = rng.standard_normal((paths, T - 1))
    for t in range(T - 1):
        n[:, t + 1] = n[:, t] + a * (theta - n[:, t]) + sigma * eps[:, t]
    # discount factor for payment at start of year k: prod_{j<k} 1/(1+n_j)
    disc = np.ones((paths, T))
    disc[:, 1:] = np.cumprod(1 / (1 + n[:, :-1]), axis=1)
    return n, disc


def main():
    c = Checker("S17 前瞻性净贴现率与随机利率模型")
    month, i10, i30 = current_yields()
    ann = pd.read_csv(TAB / "s13_net_discount_annual.csv")
    nser = ann.sort_values("year").net_income.values
    n0 = float(ann.sort_values("year").net_income.values[-1])

    # ---------- 一、盈亏平衡 g* ----------
    rows = []
    for sex in ("m", "f"):
        lx, ml = table(sex)
        for x in AGES:
            S = R.statutory_years(x)
            r_star = A.implied_rate(lx, ml, x, S, lo=-0.2, hi=1.0)
            rows.append(dict(sex=sex, age=x, statute=S, r_implied=r_star,
                             g_breakeven_10y=(1 + i10) / (1 + r_star) - 1,
                             g_breakeven_30y=(1 + i30) / (1 + r_star) - 1))
    be = pd.DataFrame(rows)
    be.to_csv(TAB / "s17_breakeven_growth.csv", index=False)
    # 回代：在 g* 下年金恰等于法定年限
    lx, ml = table("m")
    r20 = be[(be.sex == "m") & (be.age == 20)].r_implied.item()
    c.check("盈亏平衡回代：20 岁男性年金(r*) = 20", abs(A.annuity(lx, ml, 20, r20) - 20) < 1e-6,
            f"{A.annuity(lx, ml, 20, r20):.6f}")
    c.check("与既有隐含净贴现率一致（m 20 岁 4.7533%）", abs(r20 - 0.047533) < 5e-6, f"{r20:.6%}")

    # ---------- 二、前瞻情景 ----------
    rows = []
    for sex in ("m", "f"):
        lx, ml = table(sex)
        for x in AGES:
            S = R.statutory_years(x)
            for lab, i in (("10y", i10), ("30y", i30)):
                for g in G_SCEN:
                    n = (1 + i) / (1 + g) - 1
                    pv = A.annuity(lx, ml, x, n)
                    rows.append(dict(sex=sex, age=x, yield_tenor=lab, i=i, g=g, n=n, annuity=pv,
                                     statute=S, ratio=S / pv))
    sc = pd.DataFrame(rows)
    sc.to_csv(TAB / "s17_forward_scenarios.csv", index=False)
    piv = sc[sc.yield_tenor == "30y"].pivot_table(index=["sex", "age"], columns="g", values="ratio")
    c.check("前瞻情景：收入增速越高，比值越低（逐年龄单调）",
            bool((np.diff(piv.values, axis=1) < 0).all()))

    # ---------- 三、随机模型 ----------
    a, th_hist, sig = vasicek_fit(nser)
    th_fwd = (1 + i30) / 1.04 - 1
    thetas = {"历史估计": th_hist, "前瞻中心(30年期/4%)": th_fwd, "起草者假设(0)": 0.0}
    c.check("Vasicek 回归速度 0<a<2（平稳且不过冲）", 0 < a < 2, f"a={a:.3f}, θ={th_hist:.4f}, σ={sig:.4f}")

    rows = []
    for k, (lab, th) in enumerate(thetas.items()):
        rng = np.random.default_rng(SEED + k)
        _, disc = simulate(n0, a, th, sig, rng)
        for sex in ("m", "f"):
            lx, ml = table(sex)
            for x in AGES:
                S = R.statutory_years(x)
                sv = surv_vector(lx, ml, x, HORIZON)
                pv = disc @ sv
                ratio = S / pv
                rows.append(dict(theta_label=lab, theta=th, a=a, sigma=sig, n0=n0, sex=sex, age=x, statute=S,
                                 pv_median=np.median(pv), pv_p05=np.percentile(pv, 5),
                                 pv_p95=np.percentile(pv, 95), ratio_median=np.median(ratio),
                                 ratio_p05=np.percentile(ratio, 5), ratio_p95=np.percentile(ratio, 95),
                                 p_statute_ge_pv=float((S >= pv).mean())))
    st = pd.DataFrame(rows)
    st.to_csv(TAB / "s17_stochastic.csv", index=False)

    # 核验：σ=0、θ=n0 时，模拟结果 = 确定性年金
    rng = np.random.default_rng(1)
    _, disc0 = simulate(n0, a, n0, 0.0, rng, paths=2)
    lx, ml = table("f")
    det = A.annuity(lx, ml, 40, n0)
    sim = float(disc0[0] @ surv_vector(lx, ml, 40, HORIZON))
    c.check("σ=0 退化检验：模拟年金 = 解析年金（f 40 岁，截断 121 年）", abs(sim - det) / det < 1e-3,
            f"{sim:.4f} vs {det:.4f}")
    # 核验：换种子，中位数相对差 < 1%
    rng2 = np.random.default_rng(999)
    _, disc2 = simulate(n0, a, th_fwd, sig, rng2)
    lx, ml = table("m")
    sv = surv_vector(lx, ml, 20, HORIZON)
    m2 = np.median(disc2 @ sv)
    m1 = st[(st.theta_label.str.startswith("前瞻")) & (st.sex == "m") & (st.age == 20)].pv_median.item()
    c.check("蒙特卡洛稳定性：换种子后 m 20 岁年金中位数相对差 < 1%", abs(m2 - m1) / m1 < 0.01,
            f"{m1:.3f} vs {m2:.3f}")
    c.close()

    print(f"当前收益率（{month}）：10 年期 {i10:.4%}，30 年期 {i30:.4%}；2025 观测净贴现率 n0 = {n0:.4%}")
    print(f"Vasicek：a = {a:.4f}，θ_hist = {th_hist:.4%}，σ = {sig:.4%}；θ_fwd = {th_fwd:.4%}")
    print("\n盈亏平衡收入增速 g*（30 年期收益率）\n",
          be.pivot_table(index="age", columns="sex", values="g_breakeven_30y").map(lambda v: f"{v:.2%}"))
    print("\n前瞻情景：法定 ÷ 终身年金（30 年期收益率）\n", piv.round(3))
    print("\n随机模型：比值中位数 [5%, 95%]，P(法定 ≥ 精算)\n")
    for lab in thetas:
        s = st[st.theta_label == lab]
        s = s.assign(txt=s.apply(lambda r: f"{r.ratio_median:.2f} [{r.ratio_p05:.2f}, {r.ratio_p95:.2f}] P={r.p_statute_ge_pv:.2f}", axis=1))
        print(lab, f"θ={thetas[lab]:.2%}")
        print(s.pivot_table(index="age", columns="sex", values="txt", aggfunc="first"))
    return be, sc, st


if __name__ == "__main__":
    main()
