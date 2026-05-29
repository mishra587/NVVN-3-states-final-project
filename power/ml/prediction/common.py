from __future__ import annotations

from datetime import date

import pandas as pd

from power.models.holiday import Holiday
from power.models.state import State
from power.services.historical_data import (
    get_state_load_data_for_range,
    get_state_load_data_for_same_date,
)
from power.utils.timeblocks import build_slot_series, slots_per_day


from django.db import models

def _build_slot_profile(
    df: pd.DataFrame,
    value_col: str,
    interval_minutes: int,
    output_col: str,
    smooth_window: int = 3,
) -> pd.DataFrame | None:
    if df is None or df.empty or value_col not in df.columns:
        return None

    working_df = df.copy()
    working_df["datetime"] = pd.to_datetime(working_df["datetime"])
    working_df["slot"] = build_slot_series(working_df["datetime"], interval_minutes)

    profile = working_df.groupby("slot")[value_col].mean().reset_index()
    profile.rename(columns={value_col: output_col}, inplace=True)
    return profile


def _build_slot_profile_by_group(
    df: pd.DataFrame,
    group_col: str,
    value_col: str,
    interval_minutes: int,
    output_col: str,
    smooth_window: int = 3,
) -> pd.DataFrame | None:
    if df is None or df.empty or value_col not in df.columns:
        return None

    working_df = df.copy()
    working_df["datetime"] = pd.to_datetime(working_df["datetime"])
    working_df["slot"] = build_slot_series(working_df["datetime"], interval_minutes)

    profile = working_df.groupby([group_col, "slot"])[value_col].mean().reset_index()
    profile.rename(columns={value_col: output_col}, inplace=True)
    return profile


def get_batch_target_context(state: State, df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = df["ds"].dt.date
    
    dates = df["date"].unique()
    holidays = Holiday.objects.filter(
        models.Q(state=state) | models.Q(state__isnull=True),
        date__in=dates
    ).values_list("date", flat=True)
    
    holiday_set = set(holidays)
    
    df["day_of_week"] = df["ds"].dt.dayofweek
    df["is_weekend"] = df["day_of_week"] >= 5
    df["is_holiday"] = df["date"].isin(holiday_set)
    return df


def get_recent_profiles_batch(
    state: State,
    reference_date: date,
    interval_minutes: int,
    window_days: int = 56,
):
    end_date = reference_date - pd.Timedelta(days=1)
    start_date = end_date - pd.Timedelta(days=window_days)

    df = get_state_load_data_for_range(
        state=state,
        start_date=start_date,
        end_date=end_date,
        interval_minutes=interval_minutes,
        fill_missing=True,
    )

    if df is None or df.empty:
        return {}, None

    df["datetime"] = pd.to_datetime(df["datetime"])
    df["date"] = df["datetime"].dt.date
    df["day_of_week"] = df["datetime"].dt.dayofweek
    df["is_weekend"] = df["day_of_week"] >= 5

    holiday_dates = set(
        Holiday.get_by_state(state)
        .filter(date__gte=start_date, date__lte=end_date)
        .values_list("date", flat=True)
    )
    df["is_holiday"] = df["date"].isin(holiday_dates)

    profiles = {
        "recent": _build_slot_profile(df, "load_mw", interval_minutes, "recent_y", smooth_window=5),
        "same_weekday": _build_slot_profile_by_group(
            df,
            "day_of_week",
            "load_mw",
            interval_minutes,
            "same_weekday_y",
        ),
        "weekday": _build_slot_profile(
            df[(~df["is_weekend"]) & (~df["is_holiday"])],
            "load_mw",
            interval_minutes,
            "weekday_y",
        ),
        "weekend": _build_slot_profile(
            df[df["is_weekend"]],
            "load_mw",
            interval_minutes,
            "weekend_y",
        ),
        "holiday": _build_slot_profile(
            df[df["is_holiday"]],
            "load_mw",
            interval_minutes,
            "holiday_y",
        ),
    }

    return profiles, df


def select_best_profile_batch(
    df: pd.DataFrame,
    recent_profiles: dict,
) -> pd.DataFrame:
    
    if "recent" in recent_profiles and recent_profiles["recent"] is not None:
        df = df.merge(recent_profiles["recent"], on="slot", how="left")
    else:
        df["recent_y"] = pd.NA
        
    if "same_weekday" in recent_profiles and recent_profiles["same_weekday"] is not None:
        df = df.merge(recent_profiles["same_weekday"], on=["day_of_week", "slot"], how="left")
    else:
        df["same_weekday_y"] = pd.NA
        
    for key in ["weekday", "weekend", "holiday"]:
        if key in recent_profiles and recent_profiles[key] is not None:
            df = df.merge(recent_profiles[key], on="slot", how="left")
        else:
            df[f"{key}_y"] = pd.NA

    df["base_y"] = 0.0

    # Holiday calculation
    holiday_mask = df["is_holiday"] == True
    if holiday_mask.any():
        weights = {"holiday_y": 0.45, "same_weekday_y": 0.15, "recent_y": 0.40}
        df.loc[holiday_mask, "base_y"] = _compute_weighted_sum(df[holiday_mask], weights)

    # Weekend calculation
    weekend_mask = (df["is_weekend"] == True) & (~holiday_mask)
    if weekend_mask.any():
        weights = {"weekend_y": 0.40, "same_weekday_y": 0.30, "recent_y": 0.30}
        df.loc[weekend_mask, "base_y"] = _compute_weighted_sum(df[weekend_mask], weights)

    # Weekday calculation
    weekday_mask = (~df["is_weekend"]) & (~df["is_holiday"])
    if weekday_mask.any():
        weights = {"same_weekday_y": 0.45, "weekday_y": 0.35, "recent_y": 0.20}
        df.loc[weekday_mask, "base_y"] = _compute_weighted_sum(df[weekday_mask], weights)

    df["base_y"] = df["base_y"].ffill().bfill().fillna(0)
    return df

def _compute_weighted_sum(subset, weights):
    weighted_sum = 0
    total_weight = 0
    for col, weight in weights.items():
        if col in subset.columns:
            # Use pd.to_numeric to handle NAType/None safely before weighted calculation
            values = pd.to_numeric(subset[col], errors='coerce')
            weighted_sum += values.fillna(0) * weight
            total_weight += values.notna().astype("float32") * weight
    
    # Avoid division by zero
    mask = total_weight > 0
    result = pd.Series(0.0, index=subset.index)
    result[mask] = weighted_sum[mask] / total_weight[mask]
    return result.fillna(0)


def add_prediction_diff_features(df: pd.DataFrame, interval_minutes: int = 5) -> pd.DataFrame:
    if "base_y" in df.columns and "y_lag_1" in df.columns:
        df["diff_1"] = (df["base_y"] - df["y_lag_1"]).astype("float32")

    hour_lag = max(1, int(round(60 / interval_minutes)))
    lag_col = f"y_lag_{hour_lag}"
    if "base_y" in df.columns and lag_col in df.columns:
        df[f"diff_{hour_lag}"] = (df["base_y"] - df[lag_col]).astype("float32")

    return df
