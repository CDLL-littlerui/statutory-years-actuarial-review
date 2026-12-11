"""Run the whole pipeline in order. Usage: python run_all.py   (from the repository root)

Stages that only download raw data (s11a, s11b, s11c, s12a) are not run here: the raw files
they fetch are already in data/raw (see data/README.md for the few that are not redistributed).
Each stage appends its checks to logs/verification.md and prints PASS/FAIL lines.
"""
import pathlib, runpy, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent
CODE = ROOT / "code"
STAGES = [
    "s1_census", "s2_lifetables", "s3s4_tests", "s5_main", "s6_extensions", "s7_robustness", "s8_keynumbers",
    "s9_court_sample", "s10_drafter_check", "s11d_build_series", "s12b_wpp_tables", "s13_net_discount", "s15_art19_merge",
    "s16_art19_full", "s17_forward_stochastic", "s18_oldage_robustness", "s19_liting_correction",
    "s20_comparative", "s21_revision", "s21b_art19_original_award", "s22_sample2024c", "s26_figures_paper", "s25_fig_design",
]
CALL_MAIN = {"s2_lifetables", "s3s4_tests", "s5_main", "s6_extensions", "s7_robustness", "s8_keynumbers", "s9_court_sample"}

if __name__ == "__main__":
    (ROOT / "logs").mkdir(exist_ok=True)
    summary = []
    for s in STAGES:
        t0 = time.time()
        if s in CALL_MAIN:
            boot = f"import runpy,sys;sys.path.insert(0,{str(CODE)!r});runpy.run_path({str(CODE / (s + '.py'))!r},run_name='lib')['main']()"
            cmd = [sys.executable, "-c", boot]
        else:
            cmd = [sys.executable, str(CODE / (s + ".py"))]
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, env={**__import__("os").environ, "PYTHONPATH": str(CODE)})
        out = r.stdout + r.stderr
        fails = [l for l in r.stdout.splitlines() if l.startswith("FAIL")]
        closing = [l for l in r.stdout.splitlines() if l.startswith("== ")]
        summary.append((s, r.returncode, len(fails), round(time.time() - t0, 1)))
        print(f"[{s}] exit {r.returncode}, {len(fails)} failed checks, {time.time() - t0:.1f}s" + (" | " + closing[-1] if closing else ""))
        for l in fails:
            print("    " + l)
        if r.returncode != 0:
            print(out[-1500:])
    bad = [s for s, rc, _, _ in summary if rc != 0]
    print("\nfinished:", len(summary) - len(bad), "of", len(summary), "stages ran without error" + (f"; errors in {bad}" if bad else ""))
