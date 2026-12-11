"""S11b 下载收入、工资、价格、利率的原始资料（只读），登记来源与哈希。

1. 国家统计局年度统计公报 2002–2025（html 原文）
2. 中国统计年鉴 2014 的 xls 表：6-4 城乡居民人均收入、6-5 城镇居民人均收入与支出、
   4-11 城镇单位平均工资和指数、5-1 各种价格指数（均为 1978–2013 年序列）
3. 中国统计年鉴 2025 图片表：4-9 城镇非私营单位平均工资和指数、6-6 城镇居民人均收支、5-4 CPI
   （只有图片，供人工转录和核对）
4. World Bank WDI：CPI 通胀、存款利率、贷款利率、GDP 平减指数
5. FRED（IMF IFS）：中国存款利率月度序列
"""
import re, json, time, hashlib, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/macro"
UA = {"User-Agent": "Mozilla/5.0 (research; CUPL data lab)"}
NBS = "https://www.stats.gov.cn"


def get(url):
    err = None
    for _ in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception as e:  # noqa
            err = e; time.sleep(2)
    raise err


def save(sub, name, url, man):
    d = OUT / sub; d.mkdir(parents=True, exist_ok=True)
    try:
        b = get(url)
        (d / name).write_bytes(b)
        man.append(dict(file=f"{sub}/{name}", url=url, bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                        retrieved=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())))
        print("ok ", sub, name, len(b))
    except Exception as e:  # noqa
        man.append(dict(file=f"{sub}/{name}", url=url, error=repr(e))); print("ERR", name, e)
    time.sleep(0.6)


def communique_urls():
    d = {}
    pages = [NBS + "/sj/tjgb/ndtjgb/qgndtjgb/"] + [NBS + f"/sj/tjgb/ndtjgb/qgndtjgb/index_{i}.html" for i in (1, 2, 3)]
    for p in pages:
        t = get(p).decode("utf-8", "ignore")
        for m in re.finditer(r"href=.([^\"' >]+)[^>]*>(.*?)</a>", t, re.S):
            s = re.sub(r"\s+", " ", re.sub("<[^>]+>", "", m.group(2))).strip()
            mm = re.match(r"(\d{4})年$", s)
            if mm:
                h = m.group(1)
                if h.startswith("./"):
                    h = NBS + "/sj/tjgb/ndtjgb/qgndtjgb/" + h[2:]
                elif h.startswith("/"):
                    h = NBS + h
                d.setdefault(int(mm.group(1)), h)
    return d


def main():
    man = []
    cu = communique_urls()
    for y in range(2002, 2026):
        if y in cu:
            save("communique", f"nbs_communique_{y}.html", cu[y], man)
        else:
            man.append(dict(file=f"communique/nbs_communique_{y}.html", error="not listed"))
    for t in ["Z0604C", "Z0605C", "Z0411C", "Z0501C"]:
        save("yb2014", f"{t}.xls", f"{NBS}/sj/ndsj/2014/zk/html/{t}.xls", man)
    for t in ["C04-09", "C06-06", "C05-04"]:
        save("yb2025", f"{t}.jpg", f"{NBS}/sj/ndsj/2025/html/{t}.jpg", man)
    for ind in ["FP.CPI.TOTL.ZG", "FR.INR.DPST", "FR.INR.LEND", "NY.GDP.DEFL.KD.ZG", "FR.INR.RINR"]:
        save("worldbank", f"WB_{ind}.json",
             f"https://api.worldbank.org/v2/country/CHN/indicator/{ind}?format=json&per_page=100", man)
    save("fred", "FRED_INTDSRCNM193N.csv", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=INTDSRCNM193N", man)
    (OUT / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    main()
