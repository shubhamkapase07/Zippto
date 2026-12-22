# Zippto Night Owl

Reproducible analysis of the midnight–4 AM delivery launch and randomized free-delivery offer.

## Run locally

```bash
python -m pip install -r requirements.txt
python analyze.py
streamlit run dashboard.py
```

Place the provided `1797833337810-zippto_night_owl_v1.1/` dataset folder beside these files. `analyze.py` writes cleaned data, aggregate dashboard summaries and answer metrics into `outputs/`. The dashboard reads aggregate outputs only.

## Files

- `analyze.py`: cleaning, unit economics, answer metrics, and user-level experiment analysis.
- `dashboard.py`: interactive dashboard with city, hour-band, week and experiment-group filters and aggregate drill-down.
- `report.md`: decision memo, method, quality log, experiment readout and twelve answers with query logic.
- `answers.sql`: SQL query patterns for the answer table against the generated cleaned CSVs.
- `outputs/`: aggregate dashboard summaries and answer metrics. Public dashboard files contain no customer or order records. Regenerate them with `python analyze.py`.

## Definitions and limitations

All timestamps are normalized to Asia/Kolkata before classifying the 00:00–04:00 window. A delivered order is one unique, non-test, delivered order ID with a recognized city and parseable timestamp. Refund rows are linked by the original order ID plus `-R`. For contribution margin, store-night cost is accrued for every enabled store for every calendar night from launch through the last observed order date, including nights with no orders, and allocated to that city’s night orders. Assigned-user experiment metrics include all 42,000 assigned customers, including customers with no post-launch orders.

Dashboard source: `docs/index.html`; GitHub Actions publishes it to GitHub Pages at `https://shubhamkapase07.github.io/Zippto/` after Pages is enabled for the repository. Streamlit source remains available via `streamlit run dashboard.py` for local use.
