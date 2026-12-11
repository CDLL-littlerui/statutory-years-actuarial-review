"""S12a 下载联合国《世界人口展望 2024》（WPP2024）完整单岁寿命表，按流式方式只保留中国（ISO3=CHN）。

原始文件每个约 200 MB，不整体保存；保存：中国子集 CSV、原始文件的 URL、字节数和 SHA-256（流式计算），
以便他人下载同一文件核对。中方案（Medium），男女两性，1950–2023 历史估计 + 2024–2100 预测。
"""
import gzip, io, csv, json, hashlib, time, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/wpp2024"; OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/"
FILES = [f"WPP2024_Life_Table_Complete_Medium_{s}_{p}.csv.gz" for s in ("Male", "Female")
         for p in ("1950-2023", "2024-2100")]


class Tee(io.RawIOBase):
    def __init__(self, r):
        self.r, self.h, self.n = r, hashlib.sha256(), 0

    def readable(self):
        return True

    def readinto(self, b):
        chunk = self.r.read(len(b))
        self.h.update(chunk); self.n += len(chunk)
        b[:len(chunk)] = chunk
        return len(chunk)


def main():
    man = []
    for f in FILES:
        url = BASE + f
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120)
        tee = Tee(r)
        gz = gzip.GzipFile(fileobj=io.BufferedReader(tee, 1 << 20))
        rd = csv.reader(io.TextIOWrapper(gz, encoding="utf-8"))
        head = next(rd)
        i3 = head.index("ISO3_code")
        out = OUT / f.replace(".csv.gz", "_CHN.csv")
        n = 0
        with open(out, "w", newline="", encoding="utf-8") as fo:
            w = csv.writer(fo); w.writerow(head)
            for row in rd:
                if row[i3] == "CHN":
                    w.writerow(row); n += 1
        while tee.read(1 << 20):  # 读完剩余字节以完成哈希（经由 tee，保证计入哈希）
            pass
        man.append(dict(source_file=f, url=url, bytes=tee.n, sha256_gz=tee.h.hexdigest(),
                        chn_rows=n, extract=out.name, retrieved=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())))
        print(f, n, tee.n)
    (OUT / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    main()
