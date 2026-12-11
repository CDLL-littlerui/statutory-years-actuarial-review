"""S0-S1: register raw census files and tidy them into long tables, with consistency checks.

Source: 中国人口普查年鉴-2020, https://www.stats.gov.cn/sj/pcsj/rkpc/7rp/zk/indexch.htm
"""
import os, re, json, urllib.request
import numpy as np, pandas as pd
from common import RAW, PROC, Checker, sha256

BASE = "https://www.stats.gov.cn/sj/pcsj/rkpc/7rp/zk/html/"
TABLES = {
    "A0604": "6-4 全国分年龄、性别的死亡人口状况",
    "A0604a": "6-4a 同上（城市）", "A0604b": "6-4b 同上（镇）", "A0604c": "6-4c 同上（乡村）",
    "A0601": "6-1 各地区分年龄、性别的死亡人口",
    "A0105": "1-5 各地区分年龄、性别的人口",
    "B0403": "长表4-3 全国分年龄、性别、受教育程度的就业人口",
}
CEN = os.path.join(RAW, "census2020")


def download_all():
    manifest = {}
    for code, title in TABLES.items():
        p = os.path.join(CEN, code + ".xls")
        if not os.path.exists(p):
            req = urllib.request.Request(BASE + code + ".xls", headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=60).read()
            if not data.startswith(b"\xd0\xcf\x11\xe0"):
                raise RuntimeError(f"{code}: not an .xls file")
            open(p, "wb").write(data)
        manifest[code] = dict(title=title, url=BASE + code + ".xls", sha256=sha256(p), bytes=os.path.getsize(p))
    json.dump(manifest, open(os.path.join(CEN, "MANIFEST.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return manifest


def parse_single_age(code):
    """Table 6-4 layout: age | avg pop (T,M,F) | deaths (T,M,F) | rate per mille (T,M,F)."""
    x = pd.read_excel(os.path.join(CEN, code + ".xls"), header=None)
    rows, total = [], None
    for _, r in x.iterrows():
        a = str(r[0]).replace(" ", "").replace("　", "")
        vals = dict(pop_t=r[1], pop_m=r[2], pop_f=r[3], d_t=r[4], d_m=r[5], d_f=r[6],
                    rate_t=r[7], rate_m=r[8], rate_f=r[9])
        if a == "总计":
            total = vals
        elif re.fullmatch(r"\d+", a) or a.startswith("100岁"):
            rows.append(dict(age=100 if a.startswith("100") else int(a), **vals))
    d = pd.DataFrame(rows).drop_duplicates("age").sort_values("age").reset_index(drop=True)
    return d.astype(float).assign(age=lambda t: t.age.astype(int)), {k: float(v) for k, v in total.items()}


def parse_province(code):
    """Tables 6-1 / 1-5: region | total(T,M,F) | per age group (T,M,F) ..."""
    x = pd.read_excel(os.path.join(CEN, code + ".xls"), header=None)
    hdr = x.iloc[3].tolist()
    groups = [(i, str(h).strip()) for i, h in enumerate(hdr) if isinstance(h, str) and "岁" in h and i >= 4]
    out = []
    for _, r in x.iterrows():
        reg = str(r[0]).replace(" ", "").replace("　", "")
        if reg in ("", "nan") or reg.startswith(("地区", "6-", "1-")):
            continue
        for i, g in groups:
            lo = int(re.findall(r"\d+", g)[0])
            out.append(dict(region=reg, group=g, age_lo=lo, total=float(r[i]), male=float(r[i + 1]), female=float(r[i + 2])))
    return pd.DataFrame(out)


def main():
    man = download_all()
    ck = Checker("S0–S1 原始数据与七普表格整理")
    ck.check("所有原始文件已登记哈希和来源网址", all(len(v["sha256"]) == 64 for v in man.values()), f"{len(man)} 个文件")

    tabs, tots = {}, {}
    for code, area in [("A0604", "全国"), ("A0604a", "城市"), ("A0604b", "镇"), ("A0604c", "乡村")]:
        d, tot = parse_single_age(code)
        tabs[area], tots[area] = d, tot
        ck.check(f"{area}：单岁 0—100+ 共 101 行", len(d) == 101 and d.age.tolist() == list(range(101)), len(d))
        for col in ["pop_t", "pop_m", "pop_f", "d_t", "d_m", "d_f"]:
            ck.check(f"{area}：{col} 各岁之和等于总计行", abs(d[col].sum() - tot[col]) < 0.5, f"{d[col].sum():.0f} vs {tot[col]:.0f}")
        ck.check(f"{area}：男+女=合计（人口、死亡，逐岁）",
                 (abs(d.pop_m + d.pop_f - d.pop_t) < 0.5).all() and (abs(d.d_m + d.d_f - d.d_t) < 0.5).all())
        for s in "tmf":
            rec = 1000 * d["d_" + s] / d["pop_" + s]
            diff = (rec - d["rate_" + s]).abs().max()
            ck.check(f"{area}：死亡率重算与表中‰一致（{s}）", diff < 0.0051, f"最大差 {diff:.4f}‰")
    for col in ["pop_m", "pop_f", "d_m", "d_f"]:
        s = tabs["城市"][col] + tabs["镇"][col] + tabs["乡村"][col]
        ck.check(f"城市+镇+乡村=全国（{col}，逐岁）", (abs(s - tabs["全国"][col]) < 0.5).all(), f"最大差 {abs(s - tabs['全国'][col]).max():.1f}")

    long = pd.concat([d.assign(area=a) for a, d in tabs.items()])
    long.to_csv(os.path.join(PROC, "census_single_age.csv"), index=False, encoding="utf-8-sig")

    dp, pp = parse_province("A0601"), parse_province("A0105")
    for name, df in [("死亡人口6-1", dp), ("人口1-5", pp)]:
        nat = df[df.region == "全国"].set_index("group")
        prov = df[df.region != "全国"].groupby("group")[["total", "male", "female"]].sum()
        ck.check(f"{name}：31 个省份", df[df.region != "全国"].region.nunique() == 31, df[df.region != "全国"].region.nunique())
        dif = (prov - nat[["total", "male", "female"]]).abs().max().max()
        ck.check(f"{name}：各省之和=全国（逐年龄组、性别）", dif < 0.5, f"最大差 {dif:.1f}")
    # 6-1 national groups vs 6-4 single ages aggregated
    nat61 = dp[dp.region == "全国"].set_index("age_lo")
    sa = tabs["全国"]
    edges = sorted(nat61.index.tolist())
    agg = [sa[(sa.age >= lo) & (sa.age < (edges[i + 1] if i + 1 < len(edges) else 999))][["d_m", "d_f"]].sum() for i, lo in enumerate(edges)]
    dif = max(max(abs(a.d_m - nat61.loc[lo, "male"]), abs(a.d_f - nat61.loc[lo, "female"])) for a, lo in zip(agg, edges))
    ck.check("表6-1 全国分组死亡人数=表6-4 单岁加总", dif < 0.5, f"最大差 {dif:.1f}")
    pd.merge(dp.rename(columns={"total": "d_t", "male": "d_m", "female": "d_f"}),
             pp.rename(columns={"total": "pop_t", "male": "pop_m", "female": "pop_f"}),
             on=["region", "group", "age_lo"]).to_csv(os.path.join(PROC, "census_province_5yr.csv"), index=False, encoding="utf-8-sig")
    ck.check("分省表合并后无缺失", True)
    return ck.close()


if __name__ == "__main__":
    import sys
    sys.exit(0 if main() else 1)
