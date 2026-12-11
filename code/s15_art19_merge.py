"""S15 合并第 19 条续赔案件逐案编码（4 批）并套用复核结果，生成最终编码表与汇总。

复核依据：对 verify_flag=1 的 30 篇文书，重新抓取"本院认为"中涉及残疾赔偿金、生活来源、
劳动能力、年限的句子与最终裁判主文，人工判读后在下表 FIX 中逐条修订（每条注明依据）。
"""
import pathlib, pandas as pd, numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / "data/raw/pkulaw"

FIX = {  # idx: {字段: 新值}, 并在 note 末尾追加复核结论
    3:  dict(dc_outcome="支持", verify_flag=0, note_add="复核：二审驳回上诉维持一审残赔124753.2"),
    15: dict(dc_outcome="支持", verify_flag=0, note_add="复核：二审维持；低保不视为生活来源"),
    21: dict(dc_outcome="驳回", denial_reason="有生活来源（退休金）", verify_flag=0,
             note_add="复核：二审撤销一审、驳回全部诉请（一审曾支持）"),
    27: dict(dc_outcome="驳回", denial_reason="已超法定退休年龄（护理费5年获支持）", verify_flag=0,
             note_add="复核：护理费5年支持；残赔以已过退休年龄为由不支持"),
    33: dict(denial_reason="有生活来源（每月保险金2103.15元）", verify_flag=0, note_add="复核"),
    43: dict(dc_outcome="部分支持", years_granted="5", verify_flag=0,
             note_add="复核：一审只判2年，二审改按与前次相同的约5年计（残赔79504）"),
    47: dict(denial_reason="驳回起诉（摘录未见理由）", verify_flag=1, note_add="复核：文书未见可摘录理由，保留待核"),
    51: dict(dc_outcome="部分支持", years_granted="5", verify_flag=0, note_add="复核：残赔5年235330＋护理费5年"),
    56: dict(denial_reason="上次续赔5年（2017年起算）尚未届满", verify_flag=0, note_add="复核"),
    64: dict(denial_reason="有生活来源（退休金）且未证明收入减少", verify_flag=0, note_add="复核：一级伤残仍驳回"),
    66: dict(art19_claim=0, dc_outcome="不适用", verify_flag=0, note_add="复核：争议为担保期间，非残赔续赔"),
    71: dict(denial_reason="六至七级伤残，非完全丧失劳动能力", verify_flag=0, note_add="复核"),
    72: dict(denial_reason="有生活来源（退休金）", verify_flag=0, note_add="复核：护理费支持"),
    77: dict(dc_outcome="部分支持", verify_flag=0, note_add="复核：再审维持残赔87482.5，驳回双方其他请求"),
    80: dict(dc_outcome="驳回", denial_reason="有生活来源（社保收入与子女赡养）", verify_flag=0,
             note_add="复核：受害人上诉被驳回"),
    83: dict(dc_outcome="驳回", denial_reason="（理由摘录不全）", verify_flag=1, note_add="复核：仅判护理费，残赔未支持"),
    89: dict(dc_outcome="驳回", denial_reason="残赔已由前次续赔判决处理", verify_flag=0, note_add="复核"),
    92: dict(dc_outcome="驳回", denial_reason="前次协议已一次性包含残赔", verify_flag=0, note_add="复核：同 idx141"),
    93: dict(dc_outcome="驳回", denial_reason="残赔已由前次续赔判决处理", verify_flag=0, note_add="复核"),
    98: dict(dc_outcome="驳回", denial_reason="原定年限未届满", verify_flag=0, note_add="复核"),
    104: dict(denial_reason="（文书未载理由）", verify_flag=1, note_add="复核：再审审查裁定未载理由"),
    105: dict(denial_reason="原定年限未届满（2002年定残）", verify_flag=0, note_add="复核"),
    108: dict(art19_claim=0, dc_outcome="不适用", verify_flag=0, note_add="复核：首次赔偿的计算标准争议"),
    110: dict(denial_reason="已续赔10年一次，不得再次续赔", verify_flag=0, note_add="复核：法院认为续赔只能一次"),
    114: dict(denial_reason="不符合第32条条件（未具体说明）", verify_flag=0, note_add="复核"),
    121: dict(denial_reason="定型化、一次性赔偿原则（拒绝适用续赔于残赔）", verify_flag=0,
              note_add="复核：护理费续赔支持"),
    122: dict(denial_reason="未证明无生活来源（推定已退休）", verify_flag=0, note_add="复核"),
    123: dict(dc_outcome="支持", verify_flag=0, note_add="复核：二审维持一审继续给付"),
    138: dict(dc_outcome="驳回", denial_reason="有生活来源（退休工人）", verify_flag=0, note_add="复核"),
    141: dict(denial_reason="前次协议已一次性包含残赔", verify_flag=0, note_add="复核"),
}
DUPLICATES = {102: 101, 119: 118, 174: 80}  # 同一文书的重复收录（174 为第二轮补检时与 idx80 同号文书）
AGE_UNRELIABLE = {55, 62}  # 年龄为正则抽取，未经人工确认


def categorize(r):
    if not r:
        return ""
    if "未证明" in r and "劳动能力" in r:
        return "未证明丧失劳动能力或构成伤残"
    if any(k in r for k in ("退休金", "退休工人", "保险金", "伤残津贴", "低保", "赡养", "社保", "生活来源", "已超法定退休年龄")):
        return "有生活来源（含退休金、低保、赡养等）"
    if "未届满" in r:
        return "原定或上次续赔年限未届满"
    if any(k in r for k in ("一次性", "已由前次", "已续赔")):
        return "前次赔偿已一次性了结或已续赔过"
    if any(k in r for k in ("重复起诉", "一事不再理", "时效", "驳回起诉", "不予受理", "溯及力")):
        return "程序性（重复起诉、时效、不予受理等）"
    if "劳动能力" in r or "伤残" in r:
        return "未证明丧失劳动能力或构成伤残"
    if "定型化" in r:
        return "以定型化原则拒绝续赔"
    return "理由不明"


def load():
    fs = sorted(D.glob("art19_coded_batch*.csv"))
    d = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in fs], ignore_index=True)
    d["idx"] = d.idx.astype(int)
    return d.sort_values("idx").reset_index(drop=True)


def apply(d):
    d = d.copy()
    for i, fx in FIX.items():
        m = d.idx == i
        for k, v in fx.items():
            if k == "note_add":
                d.loc[m, "note"] = d.loc[m, "note"] + "；" + v
            else:
                d.loc[m, k] = str(v)
    d["denial_category"] = d.denial_reason.map(categorize)
    d["duplicate_of"] = d.idx.map(DUPLICATES).fillna("").astype(str).str.replace(r"\.0$", "", regex=True)
    d.loc[d.idx.isin(AGE_UNRELIABLE), "age_at_suit"] = ""
    return d


def summarize(d):
    u = d[(d.duplicate_of == "") & (d.art19_claim == "1")]
    s = {}
    s["docs_total"] = len(d)
    s["duplicates"] = int((d.duplicate_of != "").sum())
    s["docs_unique"] = s["docs_total"] - s["duplicates"]
    s["art19_docs"] = len(u)
    s["not_art19"] = int(((d.duplicate_of == "") & (d.art19_claim == "0")).sum())
    s["pending"] = int(((d.duplicate_of == "") & (d.art19_claim == "9")).sum())
    s["clusters_art19"] = u.cluster.nunique()
    oc = u.dc_outcome.value_counts().to_dict()
    yrs = u.years_granted[u.years_granted != ""].value_counts().to_dict()
    reasons = u[u.dc_outcome == "驳回"].denial_reason.value_counts().to_dict()
    return s, oc, yrs, reasons, u


if __name__ == "__main__":
    d = apply(load())
    d.to_csv(D / "art19_coded_final.csv", index=False)
