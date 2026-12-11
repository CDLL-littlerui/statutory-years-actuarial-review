"""S2: life tables from census 2020 (raw), calibrated to official 2020 e0, plus WHO comparison tables.

Calibration: census deaths are under-reported (raw e0 far above official values).
  C1 = proportional scaling of all mx by sex so that e0 equals the official value
       (official 2020: male 75.37, female 80.88; both sexes 77.93).
  C2 = scaling applied only to ages 0 and 60+ (where under-reporting is usually concentrated),
       used in S7 as a robustness check.
Urban/town/rural tables reuse the national C1 factor (assumption, flagged in the report).
"""
import os, json, urllib.request
import numpy as np, pandas as pd
from common import PROC, RAW, Checker
from lifetable import single_age, scale_to_e0

OFFICIAL = {"m": 75.37, "f": 80.88, "t": 77.93}
WHO_URL = "https://ghoapi.azureedge.net/api/{}?$filter=SpatialDim%20eq%20'CHN'%20and%20TimeDim%20eq%20{}"


def who_table(year):
    p = os.path.join(RAW, "other", f"who_gho_chn_{year}.json")
    if not os.path.exists(p):
        out = {}
        for code in ["LIFE_0000000030", "LIFE_0000000035"]:  # nqx, ex
            req = urllib.request.Request(WHO_URL.format(code, year), headers={"User-Agent": "Mozilla/5.0"})
            out[code] = json.load(urllib.request.urlopen(req, timeout=60))["value"]
        json.dump(out, open(p, "w"), ensure_ascii=False)
    d = json.load(open(p))
    rows = []
    for x in d["LIFE_0000000035"]:
        age = int("".join(c for c in x["Dim2"].split("YEARS")[-1].split("-")[0].split("PLUS")[0] if c.isdigit()) or 0)
        rows.append(dict(sex={"SEX_MLE": "m", "SEX_FMLE": "f", "SEX_BTSX": "t"}[x["Dim1"]], age=age, ex=x["NumericValue"]))
    return pd.DataFrame(rows).groupby(["sex", "age"]).ex.first().reset_index()


def k_partial(mx, sex, target):
    """C2: scale only ages 0 and >=60."""
    mask = np.zeros(len(mx), bool); mask[0] = True; mask[60:] = True
    lo, hi = 0.5, 4.0
    for _ in range(100):
        k = (lo + hi) / 2
        m2 = np.where(mask, k * mx, mx)
        lo, hi = (k, hi) if single_age(m2, sex).ex[0] > target else (lo, k)
    return (lo + hi) / 2, mask


def main():
    ck = Checker("S2 寿命表编制与漏报校正")
    cs = pd.read_csv(os.path.join(PROC, "census_single_age.csv"))
    tabs, factors = [], {}
    nat = cs[cs.area == "全国"].sort_values("age")
    for s in "mf":
        mx = (nat["d_" + s] / nat["pop_" + s]).values
        k1 = scale_to_e0(mx, s, OFFICIAL[s]); k2, mask = k_partial(mx, s, OFFICIAL[s])
        factors[s] = dict(C1=k1, C2=k2)
        for name, m in [("raw", mx), ("C1", k1 * mx), ("C2", np.where(mask, k2 * mx, mx))]:
            tabs.append(single_age(m, s).assign(area="全国", sex=s, version=name))
    for area in ["城市", "镇", "乡村"]:
        a = cs[cs.area == area].sort_values("age")
        for s in "mf":
            mx = (a["d_" + s] / a["pop_" + s]).values
            tabs.append(single_age(mx, s).assign(area=area, sex=s, version="raw"))
            tabs.append(single_age(factors[s]["C1"] * mx, s).assign(area=area, sex=s, version="C1"))
    LT = pd.concat(tabs, ignore_index=True)
    LT.to_csv(os.path.join(PROC, "life_tables.csv"), index=False, encoding="utf-8-sig")
    json.dump(factors, open(os.path.join(PROC, "calibration_factors.json"), "w"), indent=1)

    # --- checks ---
    for (area, s, v), g in LT.groupby(["area", "sex", "version"]):
        ok = (np.diff(g.lx.values) <= 0).all() and ((g.qx > 0) & (g.qx <= 1)).all() and (g.ex > 0).all()
        if not ok:
            ck.check(f"{area}{s}{v}：lx 单调、0<qx≤1", False)
    ck.check("所有表：lx 单调递减、0<qx≤1、ex>0", True, f"{LT.groupby(['area','sex','version']).ngroups} 张表")
    # independent e0 for the raw national table: trapezoid person-years from lx, compared with Lx-based value
    for s in "mf":
        g = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "raw")]
        trap = (g.lx.values[:-1] + g.lx.values[1:]).sum() / 2 + g.Lx.values[-1]
        ck.check(f"全国原始表 e0（{s}）两种算法一致", abs(trap - g.ex.values[0]) < 0.1, f"{g.ex.values[0]:.2f} vs 梯形法 {trap:.2f}")
    for s in "mf":
        e0 = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1")].ex.values[0]
        ck.check(f"C1 校正后 e0（{s}）= 官方值", abs(e0 - OFFICIAL[s]) < 0.01, f"{e0:.3f} vs {OFFICIAL[s]}；系数 {factors[s]['C1']:.3f}")
        e0 = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C2")].ex.values[0]
        ck.check(f"C2 校正后 e0（{s}）= 官方值", abs(e0 - OFFICIAL[s]) < 0.01, f"{e0:.3f}；系数 {factors[s]['C2']:.3f}")
    # out-of-sample check: combine sex-calibrated deaths -> both-sex e0 vs official 77.93
    mt = (factors["m"]["C1"] * nat.d_m.values + factors["f"]["C1"] * nat.d_f.values) / nat.pop_t.values
    e0t = single_age(mt, "m").ex[0] * 0.5 + single_age(mt, "f").ex[0] * 0.5
    ck.check("样本外检验：分性别校正合成的两性 e0 接近官方 77.93", abs(e0t - OFFICIAL["t"]) < 0.3, f"{e0t:.2f}")
    # raw tables: urban > town > rural ordering expected
    e = LT[(LT.version == "raw") & (LT.age == 0)].set_index(["area", "sex"]).ex
    ck.check("原始表 e0：城市 > 镇 > 乡村（两性）", all(e[("城市", s)] > e[("镇", s)] > e[("乡村", s)] for s in "mf"),
             "; ".join(f"{a}{s} {e[(a, s)]:.1f}" for a in ["城市", "镇", "乡村"] for s in "mf"))
    # WHO comparison
    rows = []
    for yr in [2019, 2021]:
        w = who_table(yr)
        for s in "mf":
            for age in [0, 20, 40, 60, 80]:
                ours = LT[(LT.area == "全国") & (LT.sex == s) & (LT.version == "C1") & (LT.age == age)].ex.values[0]
                theirs = w[(w.sex == s) & (w.age == age)].ex.values[0]
                rows.append(dict(who_year=yr, sex=s, age=age, ours_C1=round(ours, 2), who=round(theirs, 2), diff=round(ours - theirs, 2)))
    W = pd.DataFrame(rows)
    W.to_csv(os.path.join(PROC, "who_comparison.csv"), index=False)
    print(W.to_string(index=False))
    ck.check("与 WHO 寿命表的预期余命差（0/20/40/60/80 岁）均在 ±2 岁内", (W["diff"].abs() < 2).all(), f"最大绝对差 {W['diff'].abs().max():.2f} 岁")
    return ck.close()
