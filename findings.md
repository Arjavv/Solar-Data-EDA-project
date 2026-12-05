# Solar Data EDA - Key Findings

Weather explains solar generation very well when plant hardware is healthy, but breaks down quickly when inverters trip or stop reporting. In Plant 1, daytime irradiation explains 98.5% of plant-mean power variance (`R² = 0.9847`) and keeps 15-minute errors below 15% of capacity 99.6% of the time. In Plant 2, irradiation explains only 73.2% (`R² = 0.7319`), and 41.3% of daytime blocks still miss by over 15% due to midday shutdowns and missing inverter data.

## Top 5 Findings

1. On held-out test days (June 8-17), switching from yesterday's power (`t - 96`) to `k * IRRADIATION` (fit on May 15-June 7) cut Plant 1 MAE by 77.8%, from 3,438 kW to 763 kW (2.8% mean capacity deviation). At Plant 2, MAE fell only 8.4% (3,105 to 2,845 kW), with 52-72% error spikes on June 10, 11, and 16 when all 22 inverters dropped to 0 kW under 0.56-0.78 kW/m² sun.

2. Nighttime zeros hide daytime behavior. Night rows make up 44.5% of Plant 1 and 49.7% of Plant 2, dragging all-hours medians down to 41.3 kW and 0.0 kW. Filtering to daytime (06:00-18:45) reveals true medians of 568.9 kW and 380.0 kW, and exposes 11.9% daytime zeros at Plant 2 versus 2.8% at Plant 1.

3. Module heat reduces efficiency. During active output (irradiation >= 0.2 kW/m², AC power > 0), specific power drops by 4.59 kW/(kW/m²) per °C at Plant 1 and 5.32 at Plant 2 as sunlight heats panels up to ~30 °C above ambient air. On June 14 at 14:00 (1.22 kW/m², 59.4 °C module temp), heat derating and saturation held Plant 1 to 27.9 MW (below its 29.15 MW peak on May 30), creating a 24.8% linear overshoot.

4. Plant 2 generates less energy despite slightly stronger sunlight. Plant 1 averaged 158,259 kWh/day (981.2 kW peak per inverter at 12:00) versus 131,193 kWh/day at Plant 2 (676.5 kW peak at 12:15), even though Plant 2 saw higher daytime mean irradiation (0.430 vs 0.418 kW/m²) and warmer air (30.2 vs 27.5 °C). Partial logging gaps also make Plant 2's integrated `AC_POWER * 0.25h` (120,033 kWh/day) undercount `DAILY_YIELD` by ~11,160 kWh/day.

5. Comparing all 22 inverters spots both weak units and silent dropouts. At Plant 1, `bvBOhCH3iADSZry` (503.6 kW) and `1BY6WEcLGh8j5v7` (511.7 kW) lag the top unit (580.0 kW) by ~12-13%. At Plant 2, `Quc1TzYxW2pYoWX` (313.1 kW, 18.4% zeros), `Et9kgGMDl729KT4` (340.0 kW), and `LYwnQax7tkwH5Cb` (355.0 kW) lag badly, while four units (`NgDl19wMapZy17u`, `mqwcsP2rE7J0TFp`, `xMbIugepa2P7lBB`, `IQ2d7wF4YD8zU1Q`) miss 28.0% of daytime rows as `NaN`.

## Data Issues and How I Handled Them

Raw CSVs in `data/` remain untouched. All fixes run in `cleaning.py`, leaving missing readings as `NaN` rather than 0.

| Issue | Plant 1 | Plant 2 | How I handled it |
|---|---:|---:|---|
| Timestamp format mismatch | 68,778 rows | - | Parsed `%d-%m-%Y %H:%M` (P1 Gen) vs `%Y-%m-%d %H:%M:%S` |
| DC power 10x scale mismatch | 36,827 rows | 0 rows | Divided Plant 1 `DC_POWER` by 10 (median DC/AC = 1.022) |
| `AC_POWER > DC_POWER` | 18 rows* | 18 rows | Set DC and AC power to `NaN` (*revealed after /10 fix) |
| Stale midnight `DAILY_YIELD > 0` | 161 rows | 516 rows | Set un-reset 00:00 `DAILY_YIELD` (`AC_POWER == 0`) to `NaN` |
| Missing 15-min generation slots | 3,030 rows | 4,110 rows | Reindexed 3,264 x 22 grid as `NaN` (P1: 106+698; P2: 5+4,000) |
| Missing 15-min weather slots | 82 rows | 5 rows | Reindexed 3,264-slot weather grid with `NaN` |
| Night pyranometer noise (20-04h) | 0 rows | 47 rows | Clamped low sensor drift (<= 2.87 W/m²) to 0.0 |
| Power > 0 with zero irradiation | 0 rows | 14 rows | Set dusk 18:00 readings with `IRRADIATION == 0` to `NaN` |

## What a Real Forecast Model Would Need

- **Forecasted weather (NWP / satellite / sky-cam):** Site pyranometers only show current conditions; persistence (`t - 96`) fails whenever cloud cover changes from yesterday.
- **Live inverter availability and curtailment flags:** Plant 2 averaged 20.19/22 reporting inverters in training vs 21.97/22 in testing, biasing a static multiplier downward.
- **Temperature derating and capacity caps:** Modeling `MODULE_TEMPERATURE` and rated inverter ceilings prevents overshoots on hot peak-sun afternoons.
- **Fault-aware aggregation:** Track chronic laggards and silent `NaN` dropouts separately from healthy inverters.
- **DSM-aware evaluation:** Using 99.5th-percentile capacity proxies (27,611 kW for Plant 1, 20,427 kW for Plant 2), models should optimize 15-minute daytime ramp and cloud-transition blocks.
