"""Shared paths and a verification logger. Run from the results/ folder."""
import os, datetime, hashlib, json

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")
TAB = os.path.join(ROOT, "outputs", "tables")
FIG = os.path.join(ROOT, "outputs", "figures")
LOG = os.path.join(ROOT, "logs", "verification.md")


class Checker:
    """Collects named checks for one stage; writes them to logs/verification.md."""

    def __init__(self, stage):
        self.stage, self.rows = stage, []

    def check(self, name, ok, detail=""):
        self.rows.append((name, bool(ok), str(detail)))
        print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail) if detail else ""))
        return bool(ok)

    def close(self):
        n_fail = sum(not ok for _, ok, _ in self.rows)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"\n## {self.stage}  ({datetime.datetime.utcnow():%Y-%m-%d %H:%M} UTC)\n\n")
            f.write("| 检查 | 结果 | 说明 |\n|---|---|---|\n")
            for name, ok, d in self.rows:
                f.write(f"| {name} | {'通过' if ok else '**未通过**'} | {d} |\n")
            f.write(f"\n阶段结论：{'全部通过' if n_fail == 0 else f'{n_fail} 项未通过，不得进入下一阶段'}\n")
        print(f"== {self.stage}: {len(self.rows) - n_fail}/{len(self.rows)} passed")
        return n_fail == 0


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()
