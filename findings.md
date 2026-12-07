# Solar Data EDA - Key Findings

Weather explains solar generation very well when plant hardware is healthy, but breaks down quickly when inverters trip or stop reporting. In Plant 1, daytime irradiation explains 98.5% of plant-mean power variance (`R² = 0.9847`) and keeps 15-minute errors below 15% of capacity 99.6% of the time. In Plant 2, irradiation explains only 73.2% (`R² = 0.7319`), and 40.4% of daytime blocks still miss by over 15% due to midday shutdowns and missing inverter data.

## Top 5 Findings

1. On held-out test days (June 8-17), switching from yesterday's power (`t - 96`) to `k * IRRADIATION` (fit on May 15-June 7) cut Plant 1 MAE by 77.8%, from 3,438 kW to 763 kW (2.8% mean deviation of training-only capacity, dropping >15% blocks from 31.1% to 0.4%). At Plant 2, MAE fell only 8.4% (3,105 to 2,845 kW; 40.4% >15% blocks), with 52-71% error spikes on June 10, 11, and 16 when all 22 inverters dropped to 0 kW under 0.56-0.78 kW/m² sun. Missing inverters explain only part of this gap: scaling mean inverter output to 22 units drops >15% blocks from 40.4% to 36.9% against the same 20,695 kW capacity base (32.7% vs scaled 22,757 kW), with midday shutdowns driving the rest.

2. Zero-power rows (`AC_POWER == 0`) hide daytime behavior. Across all 24 hours, zero-power rows make up 44.5% of Plant 1 and 49.7% of Plant 2 (actual night rows outside 06:00-18:45 are 45.8% of both grids), pulling all-hours medians down to 41.3 kW and 0.0 kW. Filtering to daytime reveals true medians of 568.9 kW and 380.0 kW, and exposes 11.9% daytime zero-power rows at Plant 2 versus 2.8% at Plant 1 (12.7% vs 2.9% excluding NaNs).

3. Module heat reduces efficiency in Plant 1, while Plant 2 is confounded. Within fixed irradiation bands during active generation, Plant 1 specific power drops by 5.49 kW/(kW/m²) per °C in 0.6-0.8 kW/m² and 4.33 in 0.8-1.0 kW/m² (~-0.4%/°C; OLS coefficient -0.25). Plant 2 flips positive within the same bands (+5.20 and +4.67; OLS +2.84) and stays positive on 22-inverter active intervals (small sample: n=51 in 0.6-0.8), indicating confounding by unmeasured site or operational factors. On June 14 at 14:00 (1.22 kW/m², 59.4 °C module temp), heat derating and saturation held Plant 1 to 27.9 MW (below its 29.15 MW peak on May 30), creating an overshoot of 24.8% of capacity (24.6% above actual).

4. Plant 2 generates less energy despite slightly stronger sunlight. After clearing stale pre-generation `DAILY_YIELD` carry-overs, Plant 1 averaged 158,259 kWh/day (981.2 kW peak at 12:00) versus 131,591 kWh/day at Plant 2 when scaled to 22 inverters (~17% lower; 676.5 kW peak at 12:15 — ~31% lower at peak and ~20% lower on daytime means), despite slightly higher daytime mean irradiation (0.430 vs 0.418 kW/m²). Four inverters have no data on May 21-28 (18/22 reporting), which pulls both the raw `DAILY_YIELD` sum (124,870 kWh/day) and integrated `AC_POWER * 0.25h` (120,033 kWh/day) downward.

5. Comparing all 22 inverters spots both weak units and silent dropouts. At Plant 1, `bvBOhCH3iADSZry` (503.6 kW) and `1BY6WEcLGh8j5v7` (511.7 kW) lag the top unit (580.0 kW) by ~12-13%. At Plant 2, the three worst units — `Quc1TzYxW2pYoWX` (313.1 kW, 18.4% daytime zeros), `Et9kgGMDl729KT4` (340.0 kW), and `LYwnQax7tkwH5Cb` (355.0 kW) — lag badly (five sit under 410 kW), while four units (`NgDl19wMapZy17u`, `mqwcsP2rE7J0TFp`, `xMbIugepa2P7lBB`, `IQ2d7wF4YD8zU1Q`) miss 28.0% of daytime rows as `NaN`.

## Data Issues and How I Handled Them

Raw CSVs in `data/` remain untouched. All fixes run in `cleaning.py`, leaving missing readings as `NaN` rather than 0.

| Issue | Plant 1 | Plant 2 | How I handled it |
|---|---:|---:|---|
| Timestamp format mismatch | 68,778 rows | - | Parsed `%d-%m-%Y %H:%M` (P1 Gen) vs `%Y-%m-%d %H:%M:%S` |
| DC power 10x scale mismatch | 36,827 non-zero | 0 rows | Divided whole `DC_POWER` column (68,778 rows) by 10 (DC/AC = 1.022) |
| Power at night (20:00-04:59) | 0 rows | 0 rows | Verified 0 nocturnal rows; 17 of 726 Plant 2 05:45 `IRR > 0` rows have `AC > 0` (dawn generation, not a fault) |
| `AC_POWER > DC_POWER` | 18 rows* | 18 rows | Set DC and AC power to `NaN` (*revealed after /10 fix) |
| Stale pre-generation `DAILY_YIELD > 0` | 162 rows | 6,152 rows | Set carry-over `DAILY_YIELD` (`AC == 0` before day's 1st +AC) to `NaN` |
| Missing 15-min generation slots | 3,030 rows | 4,110 rows | Reindexed `3,264 x 22` as `NaN` (P1: `106 ts x 22 = 2,332 + 698`; P2: `5 x 22 = 110 + 4,000`) |
| Missing 15-min weather slots | 82 rows | 5 rows | Reindexed 3,264-slot weather grid with `NaN` |
| Night pyranometer noise (20-04h) | 0 rows | 47 rows | Clamped low sensor drift (<= 2.87 W/m²) to 0.0 |
| Power > 0 with zero irradiation | 0 rows | 14 rows | Set dusk 18:00 readings with `IRRADIATION == 0` to `NaN` |

## What a Real Forecast Model Would Need

- **Forecasted weather (NWP / satellite / sky-cam):** Site pyranometers only show current conditions; persistence (`t - 96`) fails whenever cloud cover changes from yesterday.
- **Live inverter availability and curtailment flags:** Scaling to 22 inverters lowers Plant 2's >15% misses from 40.4% to 36.9% (at the same 20,695 kW capacity base); midday trips cause most misses.
- **Temperature derating and capacity caps:** Modeling `MODULE_TEMPERATURE` and rated inverter ceilings avoids overshoots on hot peak-sun afternoons.
- **Fault-aware aggregation:** Track chronic laggards and silent `NaN` dropouts separately from healthy inverters.
- **DSM-aware evaluation:** Using training-only 99.5th-percentile capacity proxies (27,643 kW Plant 1, 20,695 kW Plant 2), models should optimize 15-minute daytime ramp and cloud-transition blocks.
