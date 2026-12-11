"""S10 法定年数与预期余命的对照（正文表 2）。
起草者引用的 2000 年人口普查数值（60、70、75 岁者的预期死亡年龄 78.36、81.39、83.69 岁；陈现杰，2004）
与第七次全国人口普查寿命表（未校正 raw、主设定 C1）的预期余命并列。
输出 outputs/tables/s10_drafter_check_remaining_life.csv。"""
import os
import pandas as pd
from common import PROC, TAB, Checker
from rules import statutory_years

lt = pd.read_csv(os.path.join(PROC, "life_tables.csv"))
d = lt[lt.area == "全国"]
draft = {60: 78.36, 70: 81.39, 75: 83.69}
rows = []
for a in [60, 65, 70, 75, 80, 85]:
    r = {"age": a, "statute": statutory_years(a)}
    if a in draft:
        r["2000_remaining(cited)"] = round(draft[a] - a, 2)
    for v in ["raw", "C1"]:
        for s in ["m", "f"]:
            r[f"{v}_{s}"] = round(float(d[(d.version == v) & (d.sex == s) & (d.age == a)].ex.iloc[0]), 2)
    rows.append(r)
tab = pd.DataFrame(rows)
tab.to_csv(os.path.join(TAB, "s10_drafter_check_remaining_life.csv"), index=False)
print(tab.to_string(index=False))
ck = Checker("S10 法定年数与预期余命")
ck.check("法定年数 60—85 岁为 20、15、10、5、5、5", tab.statute.tolist() == [20, 15, 10, 5, 5, 5], str(tab.statute.tolist()))
ck.check("校正漏报后的余命不高于未校正值", bool((tab.C1_f <= tab.raw_f).all() and (tab.C1_m <= tab.raw_m).all()))
ck.close()
