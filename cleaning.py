"""Data loading and cleaning helpers for Plant 1 and Plant 2 solar datasets."""

from pathlib import Path
import numpy as np
import pandas as pd

PLANTS = {
    1: {
        "gen_file": "Plant_1_Generation_Data.csv",
        "wx_file": "Plant_1_Weather_Sensor_Data.csv",
        "gen_fmt": "%d-%m-%Y %H:%M",
        "wx_fmt": "%Y-%m-%d %H:%M:%S",
        "dc_scale": 10.0,  # Plant 1 DC_POWER is 10x larger than AC_POWER / Plant 2
    },
    2: {
        "gen_file": "Plant_2_Generation_Data.csv",
        "wx_file": "Plant_2_Weather_Sensor_Data.csv",
        "gen_fmt": "%Y-%m-%d %H:%M:%S",
        "wx_fmt": "%Y-%m-%d %H:%M:%S",
        "dc_scale": 1.0,
    },
}

NIGHT_HOURS = (20, 21, 22, 23, 0, 1, 2, 3, 4)


def _log(logs, plant, dataset, step, count, note):
    if logs is not None:
        logs.append({
            "plant": plant,
            "dataset": dataset,
            "step": step,
            "rows": int(count),
            "note": note,
        })


def load_raw_plant(plant, data_dir="data"):
    """Read raw generation and weather CSVs and parse DATE_TIME without altering files."""
    if plant not in PLANTS:
        raise ValueError(f"plant must be 1 or 2, got {plant}")

    cfg = PLANTS[plant]
    base = Path(data_dir)

    gen = pd.read_csv(base / cfg["gen_file"])
    gen["DATE_TIME"] = pd.to_datetime(gen["DATE_TIME"], format=cfg["gen_fmt"])
    gen = gen.sort_values(["DATE_TIME", "SOURCE_KEY"]).reset_index(drop=True)

    wx = pd.read_csv(base / cfg["wx_file"])
    wx["DATE_TIME"] = pd.to_datetime(wx["DATE_TIME"], format=cfg["wx_fmt"])
    wx = wx.sort_values("DATE_TIME").reset_index(drop=True)

    return gen, wx


def reindex_generation(gen, freq="15min"):
    """Expand generation data to a full 15-min x inverter grid, leaving gaps as NaN."""
    full_dt = pd.date_range(gen["DATE_TIME"].min(), gen["DATE_TIME"].max(), freq=freq)
    inverters = sorted(gen["SOURCE_KEY"].unique())

    counts = gen.groupby("DATE_TIME")["SOURCE_KEY"].nunique().reindex(full_dt, fill_value=0)
    missing_ts = int((counts == 0).sum())
    partial_missing = int((len(inverters) - counts[(counts > 0) & (counts < len(inverters))]).sum())

    grid = pd.MultiIndex.from_product([full_dt, inverters], names=["DATE_TIME", "SOURCE_KEY"])
    out = gen.set_index(["DATE_TIME", "SOURCE_KEY"]).reindex(grid).reset_index()

    if "PLANT_ID" in out.columns and gen["PLANT_ID"].notna().any():
        out["PLANT_ID"] = out["PLANT_ID"].fillna(gen["PLANT_ID"].dropna().iloc[0]).astype("int64")

    stats = {
        "missing_timestamps": missing_ts,
        "missing_from_whole_ts": missing_ts * len(inverters),
        "missing_from_partial_ts": partial_missing,
        "added_rows": len(out) - len(gen),
    }
    return out, stats


def reindex_weather(wx, freq="15min"):
    """Expand weather data to a full 15-min grid, leaving missing slots as NaN."""
    full_dt = pd.date_range(wx["DATE_TIME"].min(), wx["DATE_TIME"].max(), freq=freq)
    out = wx.set_index("DATE_TIME").reindex(full_dt).rename_axis("DATE_TIME").reset_index()

    for col in ("PLANT_ID", "SOURCE_KEY"):
        if col in out.columns and wx[col].notna().any():
            out[col] = out[col].fillna(wx[col].dropna().iloc[0])
    if "PLANT_ID" in out.columns:
        out["PLANT_ID"] = out["PLANT_ID"].astype("int64")

    return out, len(out) - len(wx)


def clean_generation(gen, plant, logs=None, reindex=True):
    """Fix unit scaling, physics violations, stale midnight yield, and missing grid slots."""
    df = gen.copy()
    scale = PLANTS[plant]["dc_scale"]

    dups = int(df.duplicated(["DATE_TIME", "SOURCE_KEY"]).sum())
    if dups:
        df = df.drop_duplicates(["DATE_TIME", "SOURCE_KEY"]).reset_index(drop=True)
    _log(logs, plant, "generation", "drop_duplicates", dups, "duplicate (DATE_TIME, SOURCE_KEY) rows")

    # Scale DC power first so AC > DC checks use matching units
    if scale != 1.0:
        n_scaled = int((df["DC_POWER"] > 0).sum())
        df["DC_POWER"] = df["DC_POWER"] / scale
        _log(
            logs,
            plant,
            "generation",
            "scale_dc_power",
            n_scaled,
            f"divided full DC_POWER column ({len(df)} rows) by {scale:g}; {n_scaled} non-zero rows changed",
        )

    neg = (df["DC_POWER"] < 0) | (df["AC_POWER"] < 0)
    if neg.any():
        df.loc[neg, ["DC_POWER", "AC_POWER"]] = np.nan
    _log(logs, plant, "generation", "fix_negative_power", neg.sum(), "set negative DC/AC power to NaN")

    ac_gt_dc = df["AC_POWER"] > df["DC_POWER"]
    if ac_gt_dc.any():
        df.loc[ac_gt_dc, ["DC_POWER", "AC_POWER"]] = np.nan
    _log(logs, plant, "generation", "fix_ac_gt_dc", ac_gt_dc.sum(), "set DC/AC power to NaN where AC > DC")

    # Some inverters carry yesterday's DAILY_YIELD past 00:00 until first generation
    date_col = df["DATE_TIME"].dt.date
    first_pos_dt = (
        df["DATE_TIME"]
        .where(df["AC_POWER"] > 0)
        .groupby([date_col, df["SOURCE_KEY"]])
        .transform("min")
    )
    stale_yield = (
        (df["DATE_TIME"] < first_pos_dt)
        & (df["DAILY_YIELD"] > 0)
        & (df["AC_POWER"].fillna(0) == 0)
    )
    if stale_yield.any():
        df.loc[stale_yield, "DAILY_YIELD"] = np.nan
    _log(
        logs,
        plant,
        "generation",
        "fix_stale_daily_yield",
        stale_yield.sum(),
        "set carry-over DAILY_YIELD > 0 (AC == 0 before day's first positive AC) to NaN",
    )

    if reindex:
        df, stats = reindex_generation(df)
        _log(
            logs,
            plant,
            "generation",
            "reindex_15min_nan",
            stats["added_rows"],
            (
                f"{stats['missing_timestamps']} missing timestamps ({stats['missing_from_whole_ts']} rows) "
                f"+ {stats['missing_from_partial_ts']} partial inverter dropouts"
            ),
        )

    return df


def clean_weather(wx, plant, logs=None, reindex=True):
    """Remove sensor drift at night and expand missing weather timestamps to NaN."""
    df = wx.copy()

    dups = int(df.duplicated(["DATE_TIME"]).sum())
    if dups:
        df = df.drop_duplicates(["DATE_TIME"]).reset_index(drop=True)
    _log(logs, plant, "weather", "drop_duplicates", dups, "duplicate DATE_TIME rows")

    neg_irr = df["IRRADIATION"] < 0
    if neg_irr.any():
        df.loc[neg_irr, "IRRADIATION"] = np.nan
    _log(logs, plant, "weather", "fix_negative_irradiation", neg_irr.sum(), "set negative IRRADIATION to NaN")

    night_irr = df["DATE_TIME"].dt.hour.isin(NIGHT_HOURS) & (df["IRRADIATION"] > 0)
    if night_irr.any():
        df.loc[night_irr, "IRRADIATION"] = 0.0
    _log(logs, plant, "weather", "zero_night_irradiation", night_irr.sum(), "clamped night sensor drift to 0.0")

    if reindex:
        df, added = reindex_weather(df)
        _log(logs, plant, "weather", "reindex_15min_nan", added, "added NaN rows for missing 15-min timestamps")

    return df


def merge_gen_weather(gen, wx, plant=None, logs=None, drop_zero_irr_power=True):
    """Left-join weather readings onto generation data and handle power when irradiation is 0."""
    wx_cols = ["DATE_TIME", "AMBIENT_TEMPERATURE", "MODULE_TEMPERATURE", "IRRADIATION"]
    merged = gen.merge(wx[wx_cols], on="DATE_TIME", how="left")

    bad_power = (merged["IRRADIATION"] == 0) & ((merged["AC_POWER"] > 0) | (merged["DC_POWER"] > 0))
    if drop_zero_irr_power and bad_power.any():
        merged.loc[bad_power, ["DC_POWER", "AC_POWER"]] = np.nan
    if plant is not None:
        note = "set power to NaN where IRRADIATION == 0" if drop_zero_irr_power else "flagged power where IRRADIATION == 0"
        _log(logs, plant, "merged", "fix_power_without_irradiation", bad_power.sum(), note)

    return merged


def filter_daytime(df, start_hour=6, end_hour=18, positive_irr_only=False):
    """Keep daytime rows (default 06:00-18:45) so night zeros don't skew distributions."""
    mask = df["DATE_TIME"].dt.hour.between(start_hour, end_hour)
    if positive_irr_only and "IRRADIATION" in df.columns:
        mask &= df["IRRADIATION"] > 0
    return df.loc[mask].copy()


def load_clean_plant(plant, data_dir="data", reindex=True, drop_zero_irr_power=True):
    """Run the full load, clean, and merge pipeline for a plant.

    Returns (gen_clean, wx_clean, merged_clean, logs_df).
    """
    logs = []
    raw_gen, raw_wx = load_raw_plant(plant, data_dir=data_dir)
    gen = clean_generation(raw_gen, plant=plant, logs=logs, reindex=reindex)
    wx = clean_weather(raw_wx, plant=plant, logs=logs, reindex=reindex)
    merged = merge_gen_weather(gen, wx, plant=plant, logs=logs, drop_zero_irr_power=drop_zero_irr_power)
    return gen, wx, merged, pd.DataFrame(logs)
