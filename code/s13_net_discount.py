"""S13 观测净贴现率序列（2006–2025），检验起草者命题 H1（工资物价上涨抵消利息，净贴现率≈0）。

名义利率 i：中债国债收益率曲线 10 年期（年内各月末均值；年末值、20/30 年期作稳健性）。
增长率 g：城镇居民人均可支配收入名义增长率（统计公报口径；2013→2014 用公报公布的可比增长率，
          以跨过 2013 年住户调查改革的口径断点）。另以城镇非私营单位平均工资增长率作稳健性。
净贴现率：n = (1+i)/(1+g) − 1。
  · 逐年同期值（ex ante 近似）
  · 全期几何平均（2006–2025）
  · 滚动 10 年几何平均（已实现）
"""
import pathlib, sys, json, numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
RAW = ROOT / "data/raw"; PROC = ROOT / "data/processed"; TAB = ROOT / "outputs/tables"


def income_growth(com):
    """名义增长率：公报给出则用公报，否则用同口径水平值计算（2002–2013 旧口径内部）。"""
    c = com.set_index("year").sort_index()
    g = c.urban_income_nominal_g_pct / 100
    calc = c.urban_income.pct_change()
    src = pd.Series(np.where(g.notna(), "公报公布", "水平值计算"), index=c.index)
    g = g.fillna(calc)
    return g, calc, src


def wage_growth():
    a = pd.read_csv(RAW / "macro/yb2014/Z0411C.csv", header=None, skiprows=7, usecols=[0, 1], names=["year", "w"])
    a = a[pd.to_numeric(a.year, errors="coerce").between(1995, 2013)].astype(float)
    m = pd.read_csv(RAW / "macro/yb2016/0411CH_transcribed.csv")[["year", "avg_wage_urban_unit"]].rename(
        columns={"avg_wage_urban_unit": "w"})  # 补齐 2011—2015
    b = pd.read_csv(RAW / "macro/yb2025/C04-09_transcribed.csv")[["year", "avg_wage_urban_nonprivate"]].rename(
        columns={"avg_wage_urban_nonprivate": "w"})
    w = pd.concat([a, m, b]).drop_duplicates("year", keep="last").set_index("year").w.sort_index()
    w.index = w.index.astype(int)
    full = w.reindex(range(int(w.index.min()), int(w.index.max()) + 1))
    return full, full.pct_change()  # 缺 2011–2014 时相应增长率为 NaN（2014 年值缺失，不插补）


def build():
    import runpy
    s11 = runpy.run_path(str(ROOT / "code/s11d_build_series.py"), run_name="lib")
    mon, ann = s11["build"]()
    com = pd.DataFrame([s11["communique"](y) for y in range(2002, 2026)])
    g, gcalc, gsrc = income_growth(com)
    wl, wg = wage_growth()
    a = ann.set_index("year")
    df = pd.DataFrame(index=range(2006, 2026))
    df["i10_avg"] = a.cgb10_avg / 100
    df["i10_end"] = a.cgb10_yearend / 100
    df["i20_avg"] = a.cgb20_avg / 100
    df["i30_avg"] = a.cgb30_avg / 100
    df["n_months"] = a.n_months
    df["g_income"] = g; df["g_income_src"] = gsrc
    df["g_wage"] = wg
    df["cpi"] = com.set_index("year").cpi_pct / 100
    df["net_income"] = (1 + df.i10_avg) / (1 + df.g_income) - 1
    df["net_income_end"] = (1 + df.i10_end) / (1 + df.g_income) - 1
    df["net_wage"] = (1 + df.i10_avg) / (1 + df.g_wage) - 1
    df["real_yield"] = (1 + df.i10_avg) / (1 + df.cpi) - 1
    df.index.name = "year"
    # 全期与滚动几何平均（2006 年只有 3–12 月，作为整年近似，敏感性中剔除）
    def gm(s):
        s = s.dropna()
        return float(np.prod(1 + s) ** (1 / len(s)) - 1) if len(s) else np.nan
    summ = {}
    for lab, yrs in {"2006–2025": range(2006, 2026), "2007–2025": range(2007, 2026),
                     "2014–2025": range(2014, 2026), "2016–2025": range(2016, 2026), "2021–2025": range(2021, 2026)}.items():
        sub = df.loc[list(yrs)]
        summ[lab] = dict(i10=gm(sub.i10_avg), g_income=gm(sub.g_income), net_income=gm(sub.net_income),
                         net_wage=gm(sub.net_wage.dropna()), n_years_wage=int(sub.net_wage.notna().sum()),
                         real_yield=gm(sub.real_yield))
    roll = pd.DataFrame({"end_year": range(2015, 2026)})
    roll["net_income_10y"] = [gm(df.loc[y - 9:y, "net_income"]) for y in roll.end_year]
    df.to_csv(TAB / "s13_net_discount_annual.csv")
    pd.DataFrame(summ).T.to_csv(TAB / "s13_net_discount_summary.csv")
    roll.to_csv(TAB / "s13_net_discount_rolling10.csv", index=False)
    return mon, ann, com, df, summ, roll, wl


if __name__ == "__main__":
    build()
