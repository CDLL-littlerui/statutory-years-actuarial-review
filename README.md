# Replication package: an actuarial review of the statutory multiplier in Chinese personal-injury damages

Data and code for the manuscript on China's rule that death and disability compensation equals
an annual income standard multiplied by a statutory number of years (20 years; one year less
for each year of age above 60; 5 years from age 75).

This repository is anonymised for double-blind peer review.

## What is here

| Path | Content |
|---|---|
| `code/` | Python scripts, one per stage (`s1` … `s26`), plus shared modules (`common.py`, `lifetable.py`, `actuarial.py`, `rules.py`) |
| `data/raw/` | Source files as downloaded, with `MANIFEST.json` (URL, SHA-256) per folder and `FILE_INVENTORY.csv` |
| `data/raw/pkulaw/` | Coded variables from court judgments (no judgment text; parties de-identified) |
| `data/processed/` | Life tables, employment rates, macro series built by the scripts |
| `outputs/tables/` | Every result table used in the manuscript |
| `outputs/figures/` | Figures 1–3 (Chinese labels) |
| `logs/verification.md` | Checks written by each stage on the last full run |
| `run_all.py` | Runs all stages in order |

Code comments, check labels and some column values are in Chinese.

## Running

```
pip install -r requirements.txt
python run_all.py
```

Python 3.11 or later. The full run takes under one minute and needs no network access: the raw
inputs are in `data/raw/`. Figures need the font *Noto Sans CJK SC*. The scripts `s11a`, `s11b`,
`s11c` and `s12a` only download raw data and are not part of `run_all.py`.

A full run reproduces `data/processed/` and `outputs/tables/` exactly. Four checks are reported
as failed by design; they record limits that the manuscript states, not errors:

- `s18`: the smallest jump in the implied rate from age 74 to 75 across settings is 4.35
  percentage points, below the 5-point threshold set in advance;
- `s19` (two checks): the life table built from the age-specific corrections of Li et al.
  (2022) has a life expectancy at birth above the value reported in that paper;
- `s20`: a cross-country comparison that the manuscript does not use has missing cells.

## Where each result comes from

| Manuscript item | Script | Output |
|---|---|---|
| Table 1, Figure 2 (statutory years and actuarial multipliers) | `s5_main` | `multipliers_national.csv` |
| Table 2 (statutory years and remaining life) | `s10_drafter_check` | `s10_drafter_check_remaining_life.csv` |
| Figure 3 and Section 4 (implied net discount rate) | `s5_main`, `s21_revision` | `implied_rates_national.csv`, `s21_unisex_implied.csv` |
| Section 4.2 (deduction for personal consumption; wage basis) | `s21_revision` | `s21_consumption_deduction.csv` |
| Section 4.4 (retirement and employment-weighted benchmarks) | `s6_extensions` | `s6_retirement.csv` |
| Section 5.1 and Table 3 (mortality settings; under-reporting corrections) | `s7_robustness`, `s18_oldage_robustness`, `s19_liting_correction` | `s7_robustness.csv`, `s18_*.csv`, `s19_*.csv` |
| Section 5.2 (observed net discount rates, 2006–2025) | `s11d_build_series`, `s13_net_discount` | `s13_net_discount_*.csv` |
| Section 5.2 (break-even growth) and Table 4 (scenario grid) | `s17_forward_stochastic`, `s21_revision` | `s17_breakeven_growth.csv`, `s21_grid_step.csv` |
| Section 6.1 (two judgment samples, 2024) | `s22_sample2024c`, `s9_court_sample` | `s22_sample2024c_summary.csv`, `s9_*.csv` |
| Section 6.2 (continued-payment judgments) | `s15_art19_merge`, `s16_art19_full`, `s21b_art19_original_award` | `s16_art19_*.csv`, `s21_art19_original_award.csv` |
| Section 7.2 (dependants, minors, other schemes) | `s6_extensions`, `s21_revision` | `s6_dependants.csv`, `s6_three_regimes.csv`, `s21_minors.csv` |
| Appendix Table D2 (multipliers by age) | `s21_revision` | `s21_proposed_multipliers.csv` |
| Figure 1 (research design, schematic) | `s25_fig_design` | `fig0_research_design_zh.png` |
| Figures 2 and 3 | `s26_figures_paper` | `fig1_statutory_vs_actuarial_v2.png`, `fig2_implied_rate_v2.png` |

`s23_consistency.py` and `s24_consistency_extra.py` compare every number in the manuscript text
with these tables (183 checks). They take a text export and a tagged export of the manuscript as
arguments; the manuscript itself is not in this repository.

## Data sources and terms

See `data/README.md` for the source, access date and terms of each dataset, and for the files
that are not redistributed here.

## Licence

Code: MIT (see `LICENSE`). Data files remain under the terms of their original publishers.
