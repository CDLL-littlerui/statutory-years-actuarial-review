"""S11d 由原始文件整理年度序列：国债收益率、城镇居民人均可支配收入、CPI、平均工资、存款利率。

输入（均为 S11a–c 下载的原始文件）：
  data/raw/chinabond/chinabond_cgb_monthend.csv       中债官网月末曲线 2006-03—2025-12
  data/raw/pbc_yields/pbc_cgb_yield_YYYY.htm           人民银行统计表 2014—2026（月末）
  data/raw/macro/communique/nbs_communique_YYYY.html   统计公报 2002—2025
  data/raw/macro/yb2014/*.xls                          统计年鉴 2014（1978—2013 序列）
  data/raw/macro/worldbank/*.json, fred/*.csv
输出：data/processed/macro_annual.csv、data/processed/cgb_monthly.csv
"""
import re, json, pathlib
import pandas as pd, numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"; PROC = ROOT / "data/processed"


def text(p):
    t = p.read_text(encoding="utf-8", errors="ignore")
    return re.sub(r"\s+", "", re.sub("<[^>]+>", "", t)).replace("&nbsp;", "")


# ---------- 国债收益率 ----------
def pbc_monthly():
    rows = []
    # 不依赖 lxml/html5lib：逐个 <tr> 取单元格文本。表列为 1天、1年、3年、5年、7年、10年、30年
    for p in sorted((RAW / "pbc_yields").glob("pbc_cgb_yield_*.htm")):
        raw = p.read_bytes()
        t = raw.decode("utf-8", "ignore")
        if "收益" not in t:
            t = raw.decode("gbk", "ignore")
        for tr in re.findall(r"<tr.*?</tr>", t, re.S | re.I):
            cells = [re.sub(r"\s+|&nbsp;", "", re.sub("<[^>]+>", "", c))
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
            cells = [c for c in cells if c != ""]
            if not cells:
                continue
            m = re.match(r"^(20\d\d)\.(\d{1,2})$", cells[0])
            if not m or len(cells) < 7:
                continue
            vals = pd.to_numeric(pd.Series(cells[1:8]), errors="coerce").values
            if len(vals) < 6 or np.isnan(vals[5]):
                continue
            rows.append(dict(month=f"{m.group(1)}-{int(m.group(2)):02d}", pbc_1y=vals[1], pbc_10y=vals[5],
                             pbc_30y=vals[6] if len(vals) > 6 else np.nan, pbc_file=p.name))
    return pd.DataFrame(rows).drop_duplicates("month", keep="last")


def chinabond_monthly():
    d = pd.read_csv(RAW / "chinabond/chinabond_cgb_monthend.csv")
    return d.rename(columns={"y10": "cb_10y", "y1": "cb_1y", "y20": "cb_20y", "y30": "cb_30y", "date": "cb_date"})[
        ["month", "cb_date", "cb_1y", "cb_10y", "cb_20y", "cb_30y"]]


# ---------- 统计公报 ----------
def num(s):
    return float(s.replace(",", ""))


def communique(y):
    s = text(RAW / f"macro/communique/nbs_communique_{y}.html")
    r = dict(year=y)
    # 城镇居民人均可支配收入：取第一次出现的"…收入N元"
    m = re.search(r"城镇居民人均可支配收入(?:\[\d+\])?(?:为)?(\d[\d,]*(?:\.\d+)?)元(.{0,60})", s)
    if m:
        r["urban_income"] = num(m.group(1))
        tail = m.group(2)
        g = re.search(r"比上年(?:名义)?增长(-?\d+(?:\.\d+)?)%", tail)
        rg = re.search(r"实际增长(-?\d+(?:\.\d+)?)%", tail)
        r["urban_income_nominal_g_pct"] = float(g.group(1)) if g else np.nan
        r["urban_income_real_g_pct"] = float(rg.group(1)) if rg else np.nan
    m = re.search(r"居民消费价格(?:总水平)?(?:[^。]{0,60}全年平均)?比上年(上涨|下降)(\d+(?:\.\d+)?)%", s)
    if m:
        r["cpi_pct"] = float(m.group(2)) * (1 if m.group(1) == "上涨" else -1)
    elif re.search(r"全年居民消费价格与上年持平", s):
        r["cpi_pct"] = 0.0
    # 统计公报表 2 第一行"居民消费价格 全国 城市 农村"作为交叉核对
    m = re.search(r"居民消费价格比上年涨跌幅度单位：%指标全国城市农村居民消费价格(-?\d+\.\d)", s)
    r["cpi_table_pct"] = float(m.group(1)) if m else np.nan
    m = re.search(r"城镇居民人均消费(?:性)?支出(\d[\d,]*)元", s)
    if m:
        r["urban_consumption"] = num(m.group(1))
    return r


# ---------- 年鉴 2014 xls ----------
def yb2014_series(fname, label_pat):
    t = pd.read_excel(RAW / f"macro/yb2014/{fname}", header=None)
    out = {}
    hdr = None
    for i, row in t.iterrows():
        cells = [str(c) for c in row.values]
        if hdr is None and any(re.fullmatch(r"(19|20)\d\d", c.split(".")[0]) for c in cells):
            pass
        lab = str(row.iloc[0]).strip()
        m = re.match(r"^((?:19|20)\d\d)", lab)
        if m:
            out[int(m.group(1))] = list(row.values[1:])
    return t, out


def wb(ind):
    j = json.loads((RAW / f"macro/worldbank/WB_{ind}.json").read_text())
    return {int(x["date"]): x["value"] for x in j[1] if x["value"] is not None}


def build():
    PROC.mkdir(exist_ok=True)
    pm = pbc_monthly(); cm = chinabond_monthly()
    mon = cm.merge(pm, on="month", how="outer").sort_values("month")
    mon.to_csv(PROC / "cgb_monthly.csv", index=False)
    mon["year"] = mon.month.str[:4].astype(int)
    yr = mon.groupby("year").agg(cgb10_avg=("cb_10y", "mean"), n_months=("cb_10y", "count"),
                                 cgb20_avg=("cb_20y", "mean"), cgb30_avg=("cb_30y", "mean")).reset_index()
    dec = mon[mon.month.str.endswith("-12")][["year", "cb_10y", "pbc_10y", "cb_20y", "cb_30y", "cb_date"]].rename(
        columns={"cb_10y": "cgb10_yearend", "pbc_10y": "pbc10_yearend", "cb_20y": "cgb20_yearend",
                 "cb_30y": "cgb30_yearend", "cb_date": "yearend_date"})
    com = pd.DataFrame([communique(y) for y in range(2002, 2026)
                        if (RAW / f"macro/communique/nbs_communique_{y}.html").exists()])
    cpi_wb = wb("FP.CPI.TOTL.ZG"); dep = wb("FR.INR.DPST"); lend = wb("FR.INR.LEND")
    a = com.merge(yr, on="year", how="outer").merge(dec, on="year", how="outer").sort_values("year")
    a["cpi_wb_pct"] = a.year.map(cpi_wb); a["deposit_1y_wb_pct"] = a.year.map(dep); a["lending_wb_pct"] = a.year.map(lend)
    a.to_csv(PROC / "macro_annual.csv", index=False)
    return mon, a


if __name__ == "__main__":
    build()
