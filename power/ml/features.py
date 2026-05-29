import pandas as pd
import numpy as np

from power.models.holiday import Holiday
from power.models.season import Season
from power.models.leap_year import LeapYear
from power.models.state import State
from core.utils.logger import get_logger
from power.utils.timeblocks import build_slot_series, slots_per_day
from core.utils.helper import to_ist_naive


logger = get_logger(__name__)


# =========================================================
# MAIN PIPELINE
# =========================================================

def add_all_features(
    df: pd.DataFrame,
    state: State,
    historical_df: pd.DataFrame | None = None,
    interval_minutes: int = 5,
) -> pd.DataFrame:

    df = df.copy()

    logger.info(f"Starting feature engineering for {state.code} | shape={df.shape}")

    # Standardize timezones to naive IST for consistency
    df["ds"] = to_ist_naive(pd.to_datetime(df["ds"]))
    if historical_df is not None and not historical_df.empty:
        historical_df = historical_df.copy()
        historical_df["ds"] = to_ist_naive(pd.to_datetime(historical_df["ds"]))

    df = create_profile_features(df, interval_minutes=interval_minutes)

    df = add_time_features(df)

    df = add_holiday_features(df, state)

    df = add_season_features(df, state, interval_minutes=interval_minutes)

    df = add_leap_year_features(df)

    if any(col in df.columns for col in ["temperature_c", "humidity_pct", "rain_mm", "wind_speed_ms"]):
        df = add_weather_features(df)

    df = add_cyclical_features(df)

    # LAG + ROLLING + DIFF (IMPORTANT ORDER)
    if historical_df is not None and not historical_df.empty:
        df = add_lag_features(df, historical_df, interval_minutes=interval_minutes)
        df = add_rolling_features(df, historical_df, interval_minutes=interval_minutes)
        df = add_diff_features(df, interval_minutes=interval_minutes)

    # PEAK + INTERACTION
    df = add_peak_features(df)

    df = add_interaction_features(df)

    df.replace([np.inf, -np.inf], np.nan, inplace=True)

    if "y" in df.columns:
        df = df[df["y"].notna()]

    logger.info(f"Feature engineering complete | final shape={df.shape}")

    return df


# =========================================================
# PROFILE FEATURES
# =========================================================

def create_profile_features(df: pd.DataFrame, interval_minutes: int = 5) -> pd.DataFrame:

    df = df.copy()

    df["slot"] = build_slot_series(df["ds"], interval_minutes)

    df["mmdd"] = df["ds"].dt.strftime("%m-%d")

    feb_29 = (df["ds"].dt.month == 2) & (df["ds"].dt.day == 29)

    df.loc[feb_29, "mmdd"] = "02-28"

    return df


# =========================================================
# TIME FEATURES
# =========================================================

def add_time_features(df: pd.DataFrame) -> pd.DataFrame:

    ds = df["ds"]

    df["hour"] = ds.dt.hour.astype("int8")
    df["minute"] = ds.dt.minute.astype("int8")

    df["day_of_week"] = ds.dt.dayofweek.astype("int8")
    df["day_of_month"] = ds.dt.day.astype("int8")

    df["day_of_year"] = ds.dt.dayofyear.astype("int16")

    df["week_of_year"] = ds.dt.isocalendar().week.astype("int8")

    df["month"] = ds.dt.month.astype("int8")

    df["quarter"] = ds.dt.quarter.astype("int8")

    df["year"] = ds.dt.year.astype("int16")

    df["is_weekend"] = (df["day_of_week"] >= 5).astype("int8")

    df["is_office_hour"] = df["hour"].between(9, 18).astype("int8")

    return df


# =========================================================
# HOLIDAY FEATURES
# =========================================================

def add_holiday_features(df: pd.DataFrame, state: State) -> pd.DataFrame:

    holidays = Holiday.get_by_state(state)

    holiday_df = pd.DataFrame(
        [(h.date, h.holiday_type) for h in holidays],
        columns=["date", "holiday_type"]
    )

    df["date"] = df["ds"].dt.date

    df = df.merge(holiday_df, how="left", on="date")

    df["is_holiday"] = df["holiday_type"].notna().astype("int8")

    holiday_dummies = pd.get_dummies(df["holiday_type"], prefix="holiday")

    df = pd.concat([df, holiday_dummies], axis=1)

    df.drop(columns=["holiday_type", "date"], inplace=True)

    return df


# =========================================================
# SEASON FEATURES
# =========================================================

def add_season_features(
    df: pd.DataFrame,
    state: State,
    interval_minutes: int = 5,
) -> pd.DataFrame:

    seasons = Season.get_by_state(state)

    season_map = {}

    for s in seasons:

        if s.start_month <= s.end_month:
            months = range(s.start_month, s.end_month + 1)
        else:
            months = list(range(s.start_month, 13)) + list(range(1, s.end_month + 1))

        for m in months:
            season_map[m] = s

    df["season_name"] = df["month"].map(
        lambda m: season_map[m].season if m in season_map else "unknown"
    )

    season_dummies = pd.get_dummies(df["season_name"], prefix="season")

    df = pd.concat([df, season_dummies], axis=1)

    season_slots = slots_per_day(interval_minutes)
    df["days_in_season"] = df.groupby("season_name").cumcount() // season_slots + 1

    df["days_in_season"] = df["days_in_season"].astype("int16")

    df.drop(columns=["season_name"], inplace=True)

    return df


# =========================================================
# LEAP YEAR FEATURES
# =========================================================

def add_leap_year_features(df: pd.DataFrame) -> pd.DataFrame:

    years = df["year"].unique()

    leap_year_info = {}

    for year in years:

        info = LeapYear.get_year_info(year)

        if isinstance(info, dict):
            leap_year_info[year] = info
        else:
            leap_year_info[year] = {
                "is_leap": info.is_leap,
                "feb_days": info.feb_days,
                "total_days": info.total_days
            }

    df["is_leap_year"] = df["year"].map(lambda y: leap_year_info[y]["is_leap"]).astype("int8")

    df["feb_days"] = df["year"].map(lambda y: leap_year_info[y]["feb_days"]).astype("int8")

    df["total_days_year"] = df["year"].map(lambda y: leap_year_info[y]["total_days"]).astype("int16")

    df["day_of_year_norm"] = df["day_of_year"] / df["total_days_year"]

    return df


# =========================================================
# WEATHER FEATURES
# =========================================================

def add_weather_features(df: pd.DataFrame) -> pd.DataFrame:

    if "temperature_c" in df.columns:
        df["temp_squared"] = (df["temperature_c"] ** 2).astype("float32")
        df["cooling_degree"] = (df["temperature_c"] - 24).clip(lower=0)
        df["heating_degree"] = (18 - df["temperature_c"]).clip(lower=0)

    if "rain_mm" in df.columns:
        df["is_rainy"] = (df["rain_mm"] > 0).astype("int8")

    return df


# =========================================================
# CYCLICAL FEATURES
# =========================================================

def add_cyclical_features(df: pd.DataFrame) -> pd.DataFrame:

    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)

    df["dow_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["dow_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)

    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12)

    return df


# =========================================================
# LAG FEATURES
# =========================================================

def _build_step_windows(interval_minutes: int, minute_windows: list[int]) -> list[int]:
    steps = {
        max(1, int(round(window / interval_minutes)))
        for window in minute_windows
    }
    return sorted(steps)


def add_lag_features(
    df: pd.DataFrame,
    historical_df: pd.DataFrame,
    interval_minutes: int = 5,
) -> pd.DataFrame:
    lags = _build_step_windows(
        interval_minutes,
        [interval_minutes, 2 * interval_minutes, 3 * interval_minutes, 60, 120, 240, 480, 1440, 2880, 10080],
    )

    # Add yearly lag only if enough data
    yearly_lag = max(1, int(round((365 * 24 * 60) / interval_minutes)))
    if len(historical_df) > yearly_lag:
        lags.append(yearly_lag)

    hist = historical_df[["ds", "y"]].copy()
    hist = hist.sort_values("ds")
    hist = hist[hist["ds"] < df["ds"].max()]

    for lag in lags:
        hist[f"y_lag_{lag}"] = hist["y"].shift(lag)

    lag_cols = [c for c in hist.columns if c.startswith("y_lag_")]

    df = df.sort_values("ds").reset_index(drop=True)
    hist = hist.sort_values("ds").reset_index(drop=True)

    df = pd.merge_asof(
        df,
        hist[["ds"] + lag_cols],
        on="ds",
        direction="backward"
    )

    return df


# =========================================================
# ROLLING FEATURES
# =========================================================

def add_rolling_features(
    df: pd.DataFrame,
    historical_df: pd.DataFrame,
    interval_minutes: int = 5,
) -> pd.DataFrame:
    windows = _build_step_windows(interval_minutes, [60, 120, 240, 1440, 2880])

    hist = historical_df[["ds", "y"]].copy()
    hist = hist.sort_values("ds")
    hist = hist[hist["ds"] < df["ds"].max()]

    for w in windows:
        hist[f"y_roll_mean_{w}"] = hist["y"].shift(1).rolling(w).mean()
        hist[f"y_roll_std_{w}"] = hist["y"].shift(1).rolling(w).std()

    roll_cols = [c for c in hist.columns if "roll" in c]

    df = df.sort_values("ds").reset_index(drop=True)
    hist = hist.sort_values("ds").reset_index(drop=True)

    df = pd.merge_asof(
        df,
        hist[["ds"] + roll_cols],
        on="ds",
        direction="backward"
    )

    return df

# =========================================================
# INTERACTION FEATURES
# =========================================================

def add_interaction_features(df: pd.DataFrame) -> pd.DataFrame:

    if "temperature_c" in df.columns:
        df["temp_x_hour"] = df["temperature_c"] * df["hour"]
        df["temp_x_peak"] = df["temperature_c"] * df["is_peak"]

    if "humidity_pct" in df.columns:
        df["humidity_x_hour"] = df["humidity_pct"] * df["hour"]

    if "rain_mm" in df.columns:
        df["rain_x_hour"] = df["rain_mm"] * df["hour"]

    return df


# =========================================================
# PEAK FEATURES
# =========================================================

def add_peak_features(df):

    if "hour" not in df.columns:
        return df

    df["is_peak"] = (
        (df["hour"].between(7, 10)) |
        (df["hour"].between(18, 21))
    ).astype("int8")

    df["peak_hour_sq"] = (df["is_peak"] * (df["hour"] ** 2)).astype("float32")

    return df




# =========================================================
# DIFF FEATURES
# =========================================================

def add_diff_features(df: pd.DataFrame, interval_minutes: int = 5) -> pd.DataFrame:

    # short-term momentum
    if "y" in df.columns and "y_lag_1" in df.columns:
        df["diff_1"] = (df["y"] - df["y_lag_1"]).astype("float32")

    # smoother trend (1 hour lag diff)
    hour_lag = max(1, int(round(60 / interval_minutes)))
    lag_col = f"y_lag_{hour_lag}"
    if "y" in df.columns and lag_col in df.columns:
        df[f"diff_{hour_lag}"] = (df["y"] - df[lag_col]).astype("float32")

    return df
