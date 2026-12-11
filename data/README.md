# Data

All raw files are stored as downloaded. Each folder has a `MANIFEST.json` with the source URL
and SHA-256 of each file; `raw/FILE_INVENTORY.csv` lists every file in this package with its
size and SHA-256.

| Folder | Source | Notes |
|---|---|---|
| `raw/census2020/` | National Bureau of Statistics of China, *China Population Census Yearbook 2020* (tables 1-5, 3-1, 6-1, 6-4, 6-4a–c, and long-form tables 1-4, 4-3) | Deaths by single year of age and sex, 1 Nov 2019 – 31 Oct 2020; population; employment |
| `raw/macro/communique/` | National Bureau of Statistics, annual Statistical Communiqués 2002–2025 | Income and price series are parsed from these pages by `s11d_build_series.py` |
| `raw/macro/yb2014/`, `yb2016/`, `yb2025/`, `raw/other/yb2025_*` | *China Statistical Yearbook* 2014, 2016, 2025 | Tables published only as images were transcribed by hand into the `*_transcribed.csv` files; the page images are not redistributed (URLs are in the manifests; table 6-24 of the 2025 yearbook is at https://www.stats.gov.cn/sj/ndsj/2025/html/C06-24.jpg) |
| `raw/macro/worldbank/` | World Bank, World Development Indicators (CC BY 4.0) | |
| `raw/macro/fred/` | FRED series INTDSRCNM193N (IMF, International Financial Statistics) | Used only as a cross-check |
| `raw/pbc_yields/`, `raw/other/pbc_chinabond_yields_2025-11.htm` | People's Bank of China, monthly tables of ChinaBond government bond yields | |
| `raw/chinabond/chinabond_cgb_monthend.csv` | China Central Depository & Clearing (ChinaBond), government bond yield curve, month-end values 2006–2026 | Built by `s11c_chinabond_monthend.py`; the raw query responses are not redistributed |
| `raw/wpp2024/` | United Nations, *World Population Prospects 2024*, complete life tables, China (CC BY 3.0 IGO) | |
| `raw/other/who_gho_chn_*.json` | WHO Global Health Observatory, life tables for China 2019 and 2021 (CC BY-NC-SA 3.0 IGO) | |
| `raw/other/economic_inputs.json`, `market_rates.csv` | Individual published figures (2025 income and wage; yields), each with its source URL | |
| `raw/pkulaw/` | Coded from judgments read in a commercial judgment database (PKULaw) between 4 and 8 December 2026 | See below |

## Judgment data (`raw/pkulaw/`)

Only variables coded by the authors are included. No judgment text is reproduced.

- `SAMPLING*.json`, `sample_2024c_plan.json`, `frame_2024c_period_counts.json`,
  `sample_2024c_drawn.txt`: search conditions, sampling frames, random seeds and the draws.
- `court_sample_2024c_coded.csv` (with `sample_2024c_coding.txt`): the full-year sample, 100 judgments.
- `court_sample_2024_coded.csv`, `court_sample_2024b_coded.csv`: the clause sample, 70 judgments.
- `frame_art19_*.csv`: the 175 documents containing the phrase for continued payment of
  disability compensation (database identifier, date, case number, court).
- `art19_coded_batch1–5.csv`: document-level coding; `s15_art19_merge.py` applies the recorded
  corrections and writes `art19_coded_final.csv`.
- `art19_original_award.csv`: length and starting year of the original award, where stated.

Judgments are public documents and are identified here by court and case number so that the
coding can be checked. Party names have been removed: documents belonging to the same case
share a code (`case_001`, …) in the column `cluster`, the document titles have been dropped,
and names in free-text notes are replaced by `[当事人]`.

## Not redistributed

- Published books and articles consulted for the legal and comparative discussion (copyright).
- Yearbook page images and raw ChinaBond query responses (see above).
