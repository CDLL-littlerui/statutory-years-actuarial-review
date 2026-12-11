"""S22: 2024 年全年等概率样本（北大法宝，全文含“残疾赔偿金”，112,496 份中抽 100 份）。
抽样：data/raw/pkulaw/frame_2024c_period_counts.json（74 个 5 天时段的计数）、sample_2024c_plan.json（种子 20261208）、
sample_2024c_drawn.txt（抽中的文书）、sample_2024c_coding.txt（人工编码）。
检查：(1) 算式 收入×年数×系数=金额；(2) 写明年龄的，年数与条文一致；(3) 收入标准与本省 2022/2023/2024 年数值比对；(4) 第 18 条。"""
import json, os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import RAW, TAB, Checker
from rules import statutory_years

ck = Checker("S22 2024 年全年等概率判决样本")
P = os.path.join(RAW, "pkulaw")
frame = json.load(open(os.path.join(P, "frame_2024c_period_counts.json")))
plan = json.load(open(os.path.join(P, "sample_2024c_plan.json")))
ck.check("抽样框合计 = 112,496（与年份筛选总数一致）", sum(c[2] for c in frame) == 112496)
ck.check("抽样计划 100 个序号且均小于所在时段计数", len(plan) == 100 and all(r < t for _, _, r, t in plan))
D = pd.read_csv(os.path.join(P, "sample_2024c_drawn.txt"), sep="|", header=None, names=["key", "unit_n", "k", "meta"])
D[["procedure", "court", "caseno", "date"]] = D.meta.str.split(" / ", expand=True).iloc[:, :4]
D["key"] = D.key.str[5:]
C = pd.read_csv(os.path.join(P, "sample_2024c_coding.txt"), sep="|", skiprows=1, header=None, dtype={"key": str},
                names=["key", "item", "income", "years", "coef_pct", "amount", "age", "age_basis", "clause", "art18", "note"])
ck.check("编码 100 行且与抽中文书一一对应", len(C) == 100 and set(C.key) == set(D.key))
ck.check("抽中序号与计划一致", set(D.key) == {f"{s[5:]}#{r}" for s, _, r, _ in plan})
S = D.merge(C, on="key")
PROV = ["北京","天津","上海","重庆","河北","山西","内蒙古","辽宁","吉林","黑龙江","江苏","浙江","安徽","福建","江西","山东","河南","湖北","湖南","广东","广西","海南","四川","贵州","云南","西藏","陕西","甘肃","青海","宁夏","新疆"]
S["province"] = S.court.map(lambda c: next((p for p in PROV if c.startswith(p)), ""))
ck.check("全部文书可识别省份", (S.province != "").all())
y = pd.read_csv(os.path.join(RAW, "other", "yb2025_C06-24_transcribed.csv"), encoding="utf-8-sig").set_index("region")
y22 = pd.read_csv(os.path.join(RAW, "other", "yb2025_C06-24_2022_transcribed.csv"), encoding="utf-8-sig").set_index("region").y2022

comp = S[S.item.isin(["disability", "death"])].copy()
full = comp.dropna(subset=["income", "years", "coef_pct", "amount"]).copy()
full["calc"] = full.income * full.years * full.coef_pct / 100
adj = full.note.fillna("").str.contains("责任比例")
full.loc[adj & full.key.eq("03.26#1674"), "calc"] = full.income * full.years * full.coef_pct / 100  # 金额列为乘责任比例前
full.loc[full.key.eq("07.29#1683"), "calc"] *= 0.75
full["diff"] = (full.amount - full.calc).abs()
mism = full[full["diff"] > 1]
aged = comp[comp.age.notna() & comp.years.notna()].copy()
aged["exp"] = aged.age.astype(int).map(statutory_years)
aged["exp1"] = (aged.age.astype(int) + 1).map(statutory_years)
aged["ok"] = (aged.years == aged.exp) | ((aged.years == aged.exp1) & aged.age_basis.fillna("").str.contains("事故时|推算"))
inc = comp.dropna(subset=["income"]).copy()
def src(r):
    p = r.province
    for lab, v in (("本省2023年", y.y2023.get(p)), ("本省2022年", y22.get(p)), ("本省2024年", y.y2024.get(p))):
        if v is not None and abs(r.income - v) <= 1: return lab
    if r.art18 == 1: return "经常居住地标准（第18条）"
    if "市标准" in str(r.note): return "地级市标准"
    if "农村" in str(r.note): return "农村居民标准"
    return "其他"
inc["src"] = inc.apply(src, axis=1)
yrs = comp.years.dropna()
summ = {
    "抽中文书": len(S), "判决书": int(S.procedure.str.contains("判决书").sum()), "民事判决书": int(S.procedure.str.contains("民事判决书").sum()),
    "省份数": int(S.province.nunique()),
    "摘录含赔偿金年数": int(len(yrs)), "年数=20": int((yrs == 20).sum()), "年数<20": int((yrs < 20).sum()), "年数>20": int((yrs > 20).sum()),
    "写明年龄且有年数": int(len(aged)), "年龄与年数一致": int(aged.ok.sum()),
    "算式可完整复核": int(len(full)), "算式不符": int(len(mism)),
    "引用年龄递减条款原文": int(S.clause.sum()), "按经常居住地标准（第18条）": int(S.art18.sum()),
    "按实际生存期间计算（受害人已死亡）": int(S.note.fillna("").str.contains("已死亡").sum()),
}
for k, v in inc.src.value_counts().items(): summ["收入标准：" + k] = int(v)
print(pd.Series(summ).to_string())
print("\n年龄不一致：\n", aged[~aged.ok][["key", "court", "years", "age", "age_basis", "note"]].to_string())
print("\n算式不符：\n", mism[["key", "income", "years", "coef_pct", "amount", "calc"]].to_string())
print("\n其他收入标准：\n", inc[inc.src == "其他"][["key", "province", "income", "note"]].to_string())
print("\n按月分布：", S.date.str[5:7].value_counts().sort_index().to_dict())
print("按省分布：", S.province.value_counts().to_dict())
ck.check("没有年数超过 20 年", (yrs <= 20).all())
ck.check("年龄可核对的不少于 20 份", len(aged) >= 20, str(len(aged)))
S.drop(columns=["meta"]).to_csv(os.path.join(P, "court_sample_2024c_coded.csv"), index=False)
pd.Series(summ).to_csv(os.path.join(TAB, "s22_sample2024c_summary.csv"), header=["value"])
ck.close()
