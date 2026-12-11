"""S21b 续赔文书的原赔偿年限：把逐份记录的原赔偿年限（data/raw/pkulaw/art19_original_award.csv）
与最终编码表合并，得到 outputs/tables/s21_art19_original_award.csv（正文 6.2 “原赔偿的年限”一段的依据）。
grp：原赔偿年限 <20 年、>=20 年或文书未记载（unknown）；ok：续赔请求得到全部或部分支持。"""
import os
import numpy as np, pandas as pd
from common import RAW, TAB, Checker

P = os.path.join(RAW, "pkulaw")
d = pd.read_csv(os.path.join(P, "art19_coded_final.csv"), dtype=str, keep_default_na=False)
d["idx"] = d.idx.astype(int)
u = d[(d.duplicate_of == "") & (d.art19_claim == "1")]
o = pd.read_csv(os.path.join(P, "art19_original_award.csv"))
a = o.merge(u[["idx", "dc_outcome", "cluster"]], on="idx", how="inner")
a["grp"] = np.where(a.orig_years.isna(), "unknown", np.where(a.orig_years < 20, "<20", ">=20"))
a["ok"] = a.dc_outcome.isin(["支持", "部分支持"])
a.to_csv(os.path.join(TAB, "s21_art19_original_award.csv"), index=False)

ck = Checker("S21b 续赔文书的原赔偿年限")
ck.check("续赔文书 153 份全部有记录", len(a) == len(u) == 153, f"{len(a)} / {len(u)}")
g20 = a[a.grp == ">=20"]
ck.check("记载原赔偿年限的文书数", int((a.grp != "unknown").sum()) == 93, str(int((a.grp != "unknown").sum())))
ck.check("20 年或以上的文书中最早年份在 2004 年以前的份数", int((g20.first_year_in_text < 2004).sum()) == 52, f"{int((g20.first_year_in_text < 2004).sum())} / {len(g20)}")
print(a.groupby("grp").ok.agg(["size", "sum"]))
ck.close()
