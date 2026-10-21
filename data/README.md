# Data

Synthetic and reproducible (`generate.py`, fixed seed; CI checks it).

| File | What it holds |
| --- | --- |
| `reports.jsonl` | 81 past 8D investigation reports from Werk Nord (Germany, in German), Planta Bajío (Mexico, in Spanish) and Pune Plant (India, in English): customer, year, part number, problem, root cause and corrective action |
| `report_labels.jsonl` | The failure type of each past report, used only to score how well the index was built |
| `part_renumbering.csv` | Every part's old number and the number that replaced it in 2023, with its part family |
| `complaints_dev.jsonl`, `complaints_golden.jsonl` | 30 and 60 new complaints from vehicle manufacturers, using today's part numbers |
| `labels_dev.jsonl`, `labels_golden.jsonl` | The past reports that describe the same failure on the same part family (none for a new failure), and the quirk |

Quirks: `plain`, `renumbered` (similar reports carry old part numbers), `cross_language` (every similar report is in German or Spanish), `different_wording` (another plant's words for the same failure), `german_complaint`, and `no_match` (a failure never seen on that part family). Licence: CC BY 4.0.
