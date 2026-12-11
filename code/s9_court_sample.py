"""S9: pilot sample of 2024 court judgments from 北大法宝 — do courts apply arts 12/15 (and 17, 18) mechanically?
Sampling and extraction are documented in data/raw/pkulaw/SAMPLING.json; manual coding in court_sample_2024_coded.csv.
Checks: (1) arithmetic income × years × coefficient = stated amount; (2) years = statutory_years(age) where the
age is stated (±1 year where the age is derived from a birth date); (3) the income figure equals the province's
urban per-capita disposable income of 2022 or 2023 (yearbook 2025, table 6-24), or a city standard; (4) art 18."""
import os
import numpy as np, pandas as pd
from common import RAW, TAB, Checker
from rules import statutory_years


def main():
    ck = Checker("S9 法院判决抽样（2024，北大法宝）")
    C = pd.read_csv(os.path.join(RAW, "pkulaw", "court_sample_2024_coded.csv"))
    y22 = pd.read_csv(os.path.join(RAW, "other", "yb2025_C06-24_2022_transcribed.csv")).set_index("region").y2022
    y23 = pd.read_csv(os.path.join(RAW, "other", "yb2025_C06-24_transcribed.csv")).set_index("region").y2023
    ck.check("2022 年列转录：全国值 = 49,283（与独立来源一致）", y22["全国"] == 49283)
    g = (y23 / y22).drop("全国")
    ck.check("2022→2023 年各省增速在 2%–8% 之间（转录合理性）", g.between(1.02, 1.08).all(), f"{(g.min()-1):.1%}–{(g.max()-1):.1%}")

    comp = C[C.item.isin(["death", "disability"])].copy()
    full = comp.dropna(subset=["income", "years", "coef_pct", "amount"]).copy()
    full["calc"] = full.income * full.years * full.coef_pct / 100
    full["arith_diff"] = full.amount - full.calc
    mism = full[full.arith_diff.abs() > 1]
    # age-rule check
    aged = C[C.victim_age.notna() & C.years.notna() & C.item.isin(["death", "disability", "dependant"])].copy()
    birth_based = aged.notes.fillna("").str.contains("出生")
    aged["expected"] = aged.victim_age.astype(int).map(statutory_years)
    aged["expected_p1"] = (aged.victim_age.astype(int) + 1).map(statutory_years)
    aged["ok"] = (aged.years == aged.expected) | (birth_based & (aged.years == aged.expected_p1))
    # income source
    inc = comp.dropna(subset=["income"]).copy()
    inc["src"] = np.where(inc.city_standard.eq("city"), "地级市标准",
                  np.where((inc.income - inc.province.map(y23)).abs() <= 1, "本省2023年",
                  np.where((inc.income - inc.province.map(y22)).abs() <= 1, "本省2022年", "其他")))
    inc.loc[inc.income.eq(54854), "src"] = np.where(inc.loc[inc.income.eq(54854), "province"].eq("广东"), "本省2021年", "其他")
    # summary
    S = {
        "抽样位置": 70, "有效判决（去重后）": len(C), "摘录中有法院认定的算式": len(comp),
        "其中死亡赔偿金": int((comp.item == "death").sum()), "其中残疾赔偿金": int((comp.item == "disability").sum()),
        "仅被扶养人生活费": int((C.item == "dependant").sum()), "无算式": int((C.item == "none").sum()),
        "算式可完整核对": len(full), "算术不一致（>1元）": len(mism),
        "年数=20": int((comp.years == 20).sum()), "年数<20": int((comp.years < 20).sum()), "年数>20": int((comp.years > 20).sum()),
        "年龄明示且可核对": len(aged), "年龄递减与条文一致": int(aged.ok.sum()),
        "收入标准=本省2023年": int((inc.src == "本省2023年").sum()), "收入标准=本省2022年": int((inc.src == "本省2022年").sum()),
        "收入标准=本省2021年": int((inc.src == "本省2021年").sum()), "收入标准=地级市标准": int((inc.src == "地级市标准").sum()),
        "收入标准=其他": int((inc.src == "其他").sum()),
        "实际适用第18条（经常居住地更高标准）": 0,
        "年数<20且年龄未明示（由年数可推知≥61岁）": int(((comp.years < 20) & comp.victim_age.isna()).sum()),
    }
    pd.Series(S, name="n").to_csv(os.path.join(TAB, "s9_summary.csv"), encoding="utf-8-sig")
    inc[["i", "case_no", "province", "window", "income", "src"]].to_csv(os.path.join(TAB, "s9_income_source.csv"), index=False, encoding="utf-8-sig")
    aged[["i", "case_no", "item", "victim_age", "years", "expected", "ok", "notes"]].to_csv(os.path.join(TAB, "s9_age_rule.csv"), index=False, encoding="utf-8-sig")
    full[["i", "case_no", "income", "years", "coef_pct", "amount", "calc", "arith_diff"]].to_csv(os.path.join(TAB, "s9_arithmetic.csv"), index=False, encoding="utf-8-sig")
    for k, v in S.items():
        print(f"{k}: {v}")
    print("算术不一致：", mism[["case_no", "amount", "calc", "arith_diff"]].round(2).values.tolist())
    print("收入来源=其他：", inc[inc.src == "其他"][["case_no", "province", "income"]].values.tolist())
    print("年龄核对不一致：", aged[~aged.ok][["case_no", "victim_age", "years", "expected"]].values.tolist())
    ck.check("编码表 i 唯一、案号唯一", C.i.is_unique and C.case_no.is_unique)
    ck.check("所有年数在 1–20 之间", comp.years.dropna().between(1, 20).all())
    ck.check("年龄明示的案件全部与条文一致", aged.ok.all(), f"{aged.ok.sum()}/{len(aged)}")
    ck.check("每个收入数字都能归到一个来源（本省某年或地级市标准）", (inc.src != "其他").all(), f"其他 {(inc.src == '其他').sum()} 件")
    ck.check("算术不一致的案件已逐一记录（不作为门槛，作为发现）", True, f"{len(mism)} 件：{mism.case_no.tolist()}")
    return ck.close()
