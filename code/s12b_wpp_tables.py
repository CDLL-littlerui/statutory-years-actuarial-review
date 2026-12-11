"""S12b 用 WPP2024 中国寿命表构建时期表与队列表，并重算终身基准（B1）下的年金与隐含净贴现率。

队列表：起点年份 t、年龄 x 的人，其 a 岁（a ≥ x）的死亡概率取 WPP 在 t+(a-x) 年的 qx(a)；
2100 年以后沿用 2100 年。时期表：直接用 WPP 某一年的 lx。
"""
import pathlib, numpy as np, pandas as pd, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from actuarial import annuity, implied_rate  # noqa: E402
from rules import statutory_years  # noqa: E402

RAW = ROOT / "data/raw/wpp2024"; PROC = ROOT / "data/processed"


def load():
    fs = sorted(RAW.glob("WPP2024_Life_Table_Complete_Medium_*_CHN.csv"))
    d = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in fs], ignore_index=True)
    d = d[["Time", "Sex", "AgeGrpStart", "mx", "qx", "px", "lx", "ex", "ax"]].rename(
        columns={"Time": "year", "AgeGrpStart": "age"})
    d["sex"] = d.Sex.map({"Male": "m", "Female": "f"})
    return d.drop(columns="Sex").sort_values(["sex", "year", "age"]).reset_index(drop=True)


def period_lx(d, sex, year):
    s = d[(d.sex == sex) & (d.year == year)].set_index("age")
    return (s.lx / s.lx.iloc[0]).values, float(s.mx.loc[100]), s


def cohort_lx(d, sex, t0, x):
    q = d[d.sex == sex].pivot(index="age", columns="year", values="qx")
    m = d[d.sex == sex].pivot(index="age", columns="year", values="mx")
    ymax = q.columns.max()
    lx = np.ones(101)
    for a in range(x, 100):
        yr = min(t0 + a - x, ymax)
        lx[a + 1] = lx[a] * (1 - q.loc[a, yr])
    m_last = float(m.loc[100, min(t0 + 100 - x, ymax)])
    return lx, m_last


def build(t0=2024, rates=(0.0, 0.01, 0.02, 0.03)):
    d = load()
    d.to_csv(PROC / "wpp2024_chn_life_tables.csv", index=False)
    rows = []
    for sex in ("m", "f"):
        plx, pml, _ = period_lx(d, sex, t0)
        for x in range(0, 101):
            clx, cml = cohort_lx(d, sex, t0, x)
            st = statutory_years(x)
            r = dict(sex=sex, age=x, statute=st)
            for nm, lx, ml in (("period", plx, pml), ("cohort", clx, cml)):
                for rr in rates:
                    r[f"{nm}_ann_r{rr:.2f}"] = annuity(lx, ml, x, rr)
                r[f"{nm}_implied"] = implied_rate(lx, ml, x, st)
            rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "outputs/tables/s12_wpp_period_vs_cohort.csv", index=False)
    return d, out


if __name__ == "__main__":
    build()
