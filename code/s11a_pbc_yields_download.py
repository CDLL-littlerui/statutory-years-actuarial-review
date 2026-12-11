"""S11a 下载人民银行"统计数据"各年度的国债收益率统计表（原始 htm），并登记来源与哈希。

路径：统计数据首页 → 某年统计数据 → 金融市场统计（或同类栏目）→ 标题含"国债收益"的表 → htm 附件。
只做只读下载；原始文件写入 data/raw/pbc_yields/，清单写入 MANIFEST.json。
"""
import re, json, time, hashlib, urllib.request, pathlib, sys

B = "http://www.pbc.gov.cn"
ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/pbc_yields"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (research; CUPL data lab)"}


def get(url, binary=False):
    for k in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            b = urllib.request.urlopen(req, timeout=40).read()
            return b if binary else b.decode("utf-8", "ignore")
        except Exception as e:  # noqa
            err = e
            time.sleep(2)
    raise err


def links(html):
    for m in re.finditer(r"<a[^>]+href=.([^\"' >]+)[^>]*>(.*?)</a>", html, re.S):
        yield m.group(1), re.sub(r"\s+", " ", re.sub("<[^>]+>", "", m.group(2))).strip()


def rows(html):
    for tr in re.findall(r"<tr.*?</tr>", html, re.S):
        txt = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", tr)).strip()
        hs = re.findall(r"href=.([^\"' >]+\.(?:htm|html|xlsx?|pdf))", tr)
        yield txt, hs


def main(years):
    idx = get(B + "/diaochatongjisi/116219/116319/index.html")
    ypages = {}
    for h, s in links(idx):
        m = re.match(r"(\d{4})年统计数据", s)
        if m:
            ypages.setdefault(int(m.group(1)), h)
    man = []
    for y in years:
        yp = ypages.get(y)
        rec = {"year": y, "year_page": B + yp if yp else None}
        if not yp:
            rec["status"] = "no year page"; man.append(rec); continue
        yh = get(B + yp)
        sec = [h for h, s in links(yh) if "金融市场" in s and yp.rsplit("/", 2)[0] in h]
        rec["market_page"] = B + sec[0] if sec else None
        cand = []
        for page in ([B + sec[0]] if sec else []) + [B + yp]:
            for txt, hs in rows(get(page)):
                if "国债收益" in txt and hs:
                    cand.append((txt[:80], hs))
            if cand:
                break
        if not cand:
            rec["status"] = "table not found"; man.append(rec); continue
        title, hs = cand[0]
        htm = [h for h in hs if h.endswith((".htm", ".html"))] or hs
        url = htm[0] if htm[0].startswith("http") else B + htm[0]
        b = get(url, binary=True)
        fn = OUT / f"pbc_cgb_yield_{y}{pathlib.Path(url).suffix}"
        fn.write_bytes(b)
        rec.update(status="ok", title=title, url=url, file=fn.name,
                   bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
        man.append(rec)
        print(y, rec["status"], title[:30], len(b))
        time.sleep(1)
    (OUT / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    main(range(2002, 2027))
