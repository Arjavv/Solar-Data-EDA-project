# Solar Data EDA Project

Exploratory data analysis and baseline 15-minute forecasting across 34 days (May 15 - June 17, 2020) of generation and weather sensor data from two Indian solar power plants.

Main takeaway: when plant equipment is healthy (Plant 1), daytime irradiation explains 98.5% of plant-mean power variance and keeps 15-minute baseline errors under 15% of capacity 99.6% of the time. At Plant 2, unscheduled midday shutdowns and missing inverter telemetry drop that fit to 73.2% and leave 41.3% of blocks over 15% error.

## Project Files

- `data/` - Raw Kaggle CSV files (kept unmodified)
- `cleaning.py` - Reusable loading, timestamp parsing, unit scaling, physics checks, and 15-min NaN grid alignment
- `cleaning.ipynb` - Data quality audit, missing block analysis, and cleaning log counts
- `patterns.ipynb` - Daytime-only distributions, 15-min daily profiles, and daily energy trends
- `relationships.ipynb` - Power vs irradiation, module temperature derating, and 22-inverter comparison
- `forecasting.ipynb` - Persistence (`t - 96`) vs `k * IRRADIATION` baseline evaluation per 15-min block
- `findings.md` - Concise 2-page summary of findings, data fixes, and production forecasting needs
- `Solar_Data_EDA_Report.pdf` - Illustrated PDF summary with key charts and tables

## Setup & Usage

```bash
pip install pandas numpy matplotlib seaborn jupyter nbformat nbconvert
```

Run the notebooks in order (`cleaning.ipynb` -> `patterns.ipynb` -> `relationships.ipynb` -> `forecasting.ipynb`), or execute them from the command line:

```bash
python -m nbconvert --to notebook --execute --inplace cleaning.ipynb patterns.ipynb relationships.ipynb forecasting.ipynb
```
