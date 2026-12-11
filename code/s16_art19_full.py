"""S16 第19条续赔案件：175 篇全样本合并、核验与全面分析。

输入：data/raw/pkulaw/frame_art19_continued_payment.csv（idx 0–142，第一轮）
      data/raw/pkulaw/frame_art19_supplement_32.csv（idx 143–174，第二轮按年份补检）
      data/raw/pkulaw/art19_coded_batch1–5.csv
输出：data/raw/pkulaw/art19_coded_final.csv
      outputs/tables/s16_*.csv
      logs/verification.md 追加 S16 各阶段核验
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from common import Checker  # noqa: E402
import s15_art19_merge as m  # noqa: E402

D = ROOT / "data/raw/pkulaw"
T = ROOT / "outputs/tables"
T.mkdir(parents=True, exist_ok=True)

LEVEL_RANK = {"一审": 1, "二审": 2, "再审审查": 3, "再审": 4, "执行": 0, "典型案例": 0}
GRANT = {"支持", "部分支持"}
# 法宝列表页缺日期的文书：2026-12-05 打开全文页读取"审结日期"与落款日期补齐（只读访问）
DATE_FILL = {33: ("2024.08.01", "(2024)冀0209民初2863号"),
             42: ("2023.11.10", "(2023)宁03民终1398号"),
             139: ("2019.04.08", "")}
UNDATED_OK = {0}  # 南通中院发布的典型案例，原文无裁判日期，不进入年份趋势


def load_frame():
    f1 = pd.read_csv(D / "frame_art19_continued_payment.csv", sep="|", dtype=str, keep_default_na=False)
    f1.insert(0, "idx", range(len(f1)))
    f2 = pd.read_csv(D / "frame_art19_supplement_32.csv", dtype=str, keep_default_na=False)
    if "gid" not in f2.columns:  # 兼容竖线分隔
        f2 = pd.read_csv(D / "frame_art19_supplement_32.csv", sep="|", dtype=str, keep_default_na=False)
    f2["idx"] = f2.idx.astype(int)
    return pd.concat([f1, f2[f1.columns]], ignore_index=True)


PROV = ["北京", "天津", "上海", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江", "江苏", "浙江", "安徽",
        "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "海南", "四川", "贵州", "云南", "陕西",
        "甘肃", "青海", "内蒙古", "广西", "西藏", "宁夏", "新疆"]


CITY2PROV = {"长春": "吉林"}  # 法院名不以省名开头的（开发区法院等）


def province(court):
    for k, v in CITY2PROV.items():
        if court.startswith(k):
            return v
    for p in PROV:
        if court.startswith(p):
            return p
    return "未识别"


def year_of(row):
    m_ = re.match(r"(\d{4})", row["date"] or "")
    if m_:
        return int(m_.group(1))
    m_ = re.match(r"[（(](\d{4})[）)]", row["caseno"] or "")
    return int(m_.group(1)) if m_ else None


def rate(sub):
    g = sub.dc_outcome.isin(GRANT).sum()
    r = (sub.dc_outcome == "驳回").sum()
    return g, r, (g / (g + r) if g + r else float("nan"))


def main():
    frame = load_frame()
    d = m.apply(m.load())
    for i, (dt, cn) in DATE_FILL.items():
        d.loc[d.idx == i, "date"] = dt
        if cn and d.loc[d.idx == i, "caseno"].item() == "":
            d.loc[d.idx == i, "caseno"] = cn

    # ---------- S16a 合并核验 ----------
    c = Checker("S16a 第19条续赔编码合并（175 篇全样本）")
    c.check("抽样框 175 篇 = 法宝全文检索命中数 175", len(frame) == 175, f"{len(frame)} 行")
    c.check("抽样框 gid 无重复", frame.gid.is_unique)
    c.check("编码 idx 0—174 无缺无重", sorted(d.idx) == list(range(175)), f"{len(d)} 行")
    j = d.merge(frame[["idx", "gid"]], on="idx", suffixes=("", "_f"))
    bad = j[j.gid != j.gid_f].idx.tolist()
    c.check("每行 gid 与抽样框同位置 gid 一致", not bad, str(bad))
    ok_claim = set(d.art19_claim) <= {"0", "1", "9"}
    ok_out = set(d.dc_outcome) <= {"支持", "部分支持", "驳回", "不适用", "程序性", "待核"}
    c.check("编码取值合法", ok_claim and ok_out, str(sorted(set(d.dc_outcome))))
    c.check("无关案件结果均为\"不适用\"", (d[d.art19_claim == "0"].dc_outcome == "不适用").all())
    rej = d[(d.dc_outcome == "驳回") & (d.duplicate_of == "")]
    c.check("驳回案件均填写驳回理由", (rej.denial_reason != "").all(), str(rej[rej.denial_reason == ""].idx.tolist()))
    vf = d[d.verify_flag == "1"].idx.tolist()
    c.check("复核待定（verify_flag=1）比例 ≤5%", len(vf) <= 0.05 * len(d), f"{len(vf)} 篇：{vf}")
    dup_ok = all(d.loc[d.idx == a, "caseno"].item() == d.loc[d.idx == b, "caseno"].item()
                 for a, b in m.DUPLICATES.items())
    c.check("重复收录对的案号完全相同", dup_ok, str(m.DUPLICATES))
    # 补检文书的案号与抽样框一致
    jj = d.merge(frame[["idx", "caseno"]], on="idx", suffixes=("", "_f"))
    cn_bad = jj[(jj.caseno_f != "") & (jj.caseno != jj.caseno_f)].idx.tolist()
    c.check("编码案号与抽样框案号一致（框内有案号者）", not cn_bad, str(cn_bad))
    c.close()

    d.to_csv(D / "art19_coded_final.csv", index=False)

    # ---------- 分析 ----------
    s, oc, yrs, reasons, u = m.summarize(d)
    u = u.copy()
    u["year"] = u.apply(year_of, axis=1)
    u["province"] = u.court.map(province)
    u["lvl"] = u.level.map(LEVEL_RANK).fillna(0)

    # 案件（cluster）层面：取最后一份文书（年份最晚，同年取审级最高）
    last = (u.sort_values(["cluster", "year", "lvl"], na_position="first")
              .groupby("cluster").tail(1).set_index("cluster"))
    cl = last[["idx", "caseno", "court", "province", "year", "level", "dc_outcome", "denial_reason",
               "denial_category", "years_granted"]]
    cl.to_csv(T / "s16_art19_case_level.csv")

    g_d, r_d, p_d = rate(u)
    g_c, r_c, p_c = rate(cl)
    summ = dict(s)
    summ.update(dict(doc_grant=int(g_d), doc_deny=int(r_d), doc_grant_rate=round(p_d, 4),
                     case_n=len(cl), case_grant=int(g_c), case_deny=int(r_c), case_grant_rate=round(p_c, 4)))
    pd.Series(summ).to_csv(T / "s16_art19_summary.csv", header=["value"])

    out_doc = u.dc_outcome.value_counts().rename("文书数")
    out_case = cl.dc_outcome.value_counts().rename("案件数")
    pd.concat([out_doc, out_case], axis=1).fillna(0).astype(int).to_csv(T / "s16_art19_outcomes.csv")

    den = pd.concat([u[u.dc_outcome == "驳回"].denial_category.value_counts().rename("文书数"),
                     cl[cl.dc_outcome == "驳回"].denial_category.value_counts().rename("案件数")], axis=1)
    den.fillna(0).astype(int).to_csv(T / "s16_art19_denial_categories.csv")

    yg = u[(u.years_granted != "") & u.dc_outcome.isin(GRANT)]
    yg_c = cl[(cl.years_granted != "") & cl.dc_outcome.isin(GRANT)]
    ytab = pd.concat([yg.years_granted.astype(int).value_counts().rename("文书数"),
                      yg_c.years_granted.astype(int).value_counts().rename("案件数")], axis=1)
    ytab.fillna(0).astype(int).sort_index().to_csv(T / "s16_art19_years_granted.csv")

    # 年龄含"约88""80以上"等写法：取其中数字（"以上"按下限计），并单列近似值个数
    num = lambda x: pd.to_numeric(x.str.extract(r"(\d+)")[0], errors="coerce")
    ages = num(u.age_at_suit).dropna()
    n_approx = int(u.age_at_suit.str.contains("约|以上").sum())
    ages_c = u.assign(a=num(u.age_at_suit)).dropna(subset=["a"]).groupby("cluster").a.last()
    age_s = pd.Series(dict(n_docs=len(ages), median=ages.median(), min=ages.min(), max=ages.max(),
                           share_ge75=round((ages >= 75).mean(), 4), n_approx=n_approx, n_cases=len(ages_c),
                           median_cases=ages_c.median()))
    age_s.to_csv(T / "s16_art19_age.csv", header=["value"])

    # 年份趋势（文书层面）
    u["period"] = pd.cut(u.year, [1990, 2013, 2016, 2019, 2022, 2026], labels=["≤2013", "2014–16", "2017–19", "2020–22", "2023–26"])
    tr = u.pivot_table(index="period", columns="dc_outcome", values="idx", aggfunc="count", fill_value=0, observed=False)
    tr["支持率"] = (tr.get("支持", 0) + tr.get("部分支持", 0)) / (tr.get("支持", 0) + tr.get("部分支持", 0) + tr.get("驳回", 0))
    tr.to_csv(T / "s16_art19_trend.csv")

    # 省份（案件层面）
    pv = cl.groupby("province").dc_outcome.agg(
        n="count", grant=lambda x: x.isin(GRANT).sum(), deny=lambda x: (x == "驳回").sum())
    pv["grant_rate"] = pv.grant / (pv.grant + pv.deny)
    pv = pv.sort_values("n", ascending=False)
    pv.to_csv(T / "s16_art19_province.csv")

    # 审级（文书层面）
    lv = u.groupby("level").dc_outcome.agg(n="count", grant=lambda x: x.isin(GRANT).sum(),
                                           deny=lambda x: (x == "驳回").sum())
    lv.to_csv(T / "s16_art19_level.csv")

    # 同省内对"有生活来源"的分歧：同省既有以生活来源驳回，又有支持的案件
    src = cl[cl.denial_category.str.startswith("有生活来源")].province.value_counts()
    split = {p: dict(denied_life_source=int(src[p]), granted=int(pv.loc[p, "grant"])) for p in src.index
             if pv.loc[p, "grant"] > 0}
    pd.DataFrame(split).T.to_csv(T / "s16_art19_province_split.csv")

    # 二审改判：同一案件内，一审与其后 0—2 年内的二审配对（避免把不同轮次续赔误配）
    flips = []
    for k, grp in u.groupby("cluster"):
        f1 = grp[grp.level.str.startswith("一审")]
        f2 = grp[grp.level == "二审"]
        for _, a in f1.iterrows():
            cand = f2[(f2.year >= a.year) & (f2.year <= a.year + 2)]
            if len(cand):
                b = cand.sort_values("year").iloc[0]
                flips.append(dict(cluster=k, idx_first=a.idx, idx_appeal=b.idx, first=a.dc_outcome,
                                  appeal=b.dc_outcome, changed=(a.dc_outcome in GRANT) != (b.dc_outcome in GRANT)))
    fl = pd.DataFrame(flips)
    fl.to_csv(T / "s16_art19_appeal_pairs.csv", index=False)

    # ---------- S16b 分析核验 ----------
    c = Checker("S16b 第19条续赔全样本分析")
    c.check("文书层面结果合计 = 续赔文书数", int(out_doc.sum()) == s["art19_docs"], f"{out_doc.sum()} vs {s['art19_docs']}")
    c.check("案件层面合计 = 案件数（cluster 数）", int(out_case.sum()) == s["clusters_art19"], f"{out_case.sum()} vs {s['clusters_art19']}")
    c.check("续赔文书 + 无关 + 待定 = 去重后文书数",
            s["art19_docs"] + s["not_art19"] + s["pending"] == s["docs_unique"],
            f"{s['art19_docs']}+{s['not_art19']}+{s['pending']} vs {s['docs_unique']}")
    c.check("省份全部识别", (u.province != "未识别").all(), str(u[u.province == "未识别"].court.unique().tolist()))
    c.check("裁判年份全部可得（典型案例 idx0 除外）", u[~u.idx.isin(UNDATED_OK)].year.notna().all(),
            str(u[u.year.isna()].idx.tolist()))
    c.check("驳回理由全部归类（除理由不明）", (u[u.dc_outcome == "驳回"].denial_category != "").all())
    c.check("给付年限均为 1—20 的整数", yg.years_granted.astype(int).between(1, 20).all())
    c.check("省份案件数合计 = 案件数", int(pv.n.sum()) == len(cl))
    raw_age = int(((u.age_at_suit != "")).sum())
    c.check("有年龄记载的续赔文书全部解析为数字", len(ages) == raw_age, f"{len(ages)} vs {raw_age}")
    c.close()

    print(pd.Series(summ).to_string())
    print("\n结果（文书/案件）\n", pd.concat([out_doc, out_case], axis=1).fillna(0).astype(int))
    print("\n驳回理由\n", den.fillna(0).astype(int))
    print("\n给付年限\n", ytab.fillna(0).astype(int).sort_index())
    print("\n年龄\n", age_s.to_string())
    print("\n趋势\n", tr.round(3))
    print("\n省份（前12）\n", pv.head(12).round(3))
    print("\n审级\n", lv)
    print("\n同省分歧\n", split)
    print("\n一审/二审配对\n", fl.changed.value_counts().to_dict(), len(fl))
    return d, u, cl


if __name__ == "__main__":
    main()
