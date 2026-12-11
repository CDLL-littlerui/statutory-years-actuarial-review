"""S11c 从中债收益率曲线官网（yield.chinabond.com.cn）取 2006-03 至 2025-12 每月最后一个交易日的
中债国债收益率曲线（到期）标准期限收益率。

接口即网页"曲线详情"所用的 ycDetail（只读查询，无需登录）。曲线 ID 2c9081e50a2f9606010a3068cae70001
为"中债国债收益率曲线(到期)"。月末若无数据（非交易日），逐日向前回退，最多 10 天。
原始响应逐条写入 data/raw/chinabond/ycdetail_raw.jsonl（含日期、URL、原文、哈希）。
"""
import re, json, time, hashlib, datetime as dt, urllib.request, pathlib, calendar

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/chinabond"; OUT.mkdir(parents=True, exist_ok=True)
CURVE = "2c9081e50a2f9606010a3068cae70001"
URL = ("https://yield.chinabond.com.cn/cbweb-mn/yc/ycDetail?ycDefIds={c}&&zblx=txy&&workTime={d}"
       "&&dxbj=0&&qxlx=0&&yqqxN=N&&yqqxK=K&&wrjxCBFlag=0&locale=zh_CN")
UA = {"User-Agent": "Mozilla/5.0 (research; CUPL data lab)"}


def query(d):
    url = URL.format(c=CURVE, d=d.isoformat())
    for _ in range(3):
        try:
            req = urllib.request.Request(url, data=b"", headers=UA, method="POST")
            t = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "ignore")
            break
        except Exception as e:  # noqa
            err = e; time.sleep(2)
    else:
        raise err
    txt = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", t))
    pts = dict((float(a), float(b)) for a, b in re.findall(r"(\d+(?:\.\d+)?)y (\d+\.\d+)", txt))
    return url, t, pts


def main(start=(2006, 3), end=(2025, 12)):
    raw = open(OUT / "ycdetail_raw.jsonl", "a", encoding="utf-8")
    rows = []
    y, m = start
    while (y, m) <= end:
        d = dt.date(y, m, calendar.monthrange(y, m)[1])
        for back in range(11):
            dd = d - dt.timedelta(days=back)
            url, t, pts = query(dd)
            if 10.0 in pts:
                raw.write(json.dumps(dict(date=dd.isoformat(), url=url, sha256=hashlib.sha256(t.encode()).hexdigest(),
                                          text=t), ensure_ascii=False) + "\n")
                rows.append(dict(month=f"{y}-{m:02d}", date=dd.isoformat(), **{f"y{k:g}": v for k, v in pts.items()}))
                break
            time.sleep(0.3)
        else:
            rows.append(dict(month=f"{y}-{m:02d}", date=None))
        time.sleep(0.3)
        m += 1
        if m == 13:
            y, m = y + 1, 1
    raw.close()
    return rows


if __name__ == "__main__":
    import pandas as pd
    pd.DataFrame(main()).to_csv(OUT / "chinabond_cgb_monthend.csv", index=False)
