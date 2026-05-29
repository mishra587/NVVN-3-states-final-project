import numpy as np
import pandas as pd

from power.ml.features import add_all_features
from power.ml.model_store import load_model
from power.ml.prediction.common import (
    add_prediction_diff_features,
    get_batch_target_context,
    get_recent_profiles_batch,
    select_best_profile_batch,
)
from power.ml.trainy.common import interpolate_weather_to_interval
from power.models import ModelType
from power.models.state import State
from power.services.historical_data import (
    get_actual_load_data_for_date,
    get_state_load_data_for_range,
)
from core.utils.helper import to_ist_naive
from core.utils.logger import get_logger
from power.utils.metrics import calculate_mape
from power.utils.timeblocks import build_day_index, build_slot_series, get_state_block_minutes
from power.utils.weather import get_weather_for_training


logger = get_logger(__name__)


def _merge_weather_features(forecast_frame: pd.DataFrame, state: State, block_minutes: int) -> pd.DataFrame:
    weather_df = get_weather_for_training(state, forecast_frame[["ds"]])

    if weather_df is None or weather_df.empty:
        logger.warning("Weather data missing for %s, using defaults", state.code)
        fallback = forecast_frame.copy()
        fallback["temperature_c"] = 25.0
        fallback["humidity_pct"] = 50.0
        fallback["rain_mm"] = 0.0
        fallback["wind_speed_ms"] = 3.0
        return fallback

    weather_df = interpolate_weather_to_interval(weather_df, interval_minutes=block_minutes)
    weather_df["ds"] = to_ist_naive(pd.to_datetime(weather_df["ds"]))
    weather_df = weather_df.sort_values("ds")

    # Ensure forecast_frame ds is also naive before merge
    forecast_frame = forecast_frame.copy()
    forecast_frame["ds"] = to_ist_naive(forecast_frame["ds"])

    merged = pd.merge_asof(
        forecast_frame.sort_values("ds"),
        weather_df.sort_values("ds"),
        on="ds",
        direction="nearest",
        tolerance=pd.Timedelta("1h"),
    )

    for column in ["temperature_c", "humidity_pct", "rain_mm", "wind_speed_ms"]:
        if column in merged.columns:
            merged[column] = merged[column].interpolate(limit=12).bfill().ffill()

    return merged


def generate_state_load_forecast(state: State, start_date, end_date=None, model_type: ModelType = ModelType.XGBOOST):
    start_date_dt = pd.to_datetime(start_date).normalize()
    start_date_obj = start_date_dt.date()
    end_date_obj = pd.to_datetime(end_date).normalize().date() if end_date else start_date_obj

    block_minutes = get_state_block_minutes(state)
    forecast_type = f"{block_minutes}min"

    from power.utils.timeblocks import build_range_index
    forecast_frame = pd.DataFrame({"ds": build_range_index(start_date_obj, end_date_obj, block_minutes)})
    # ds is already IST-aware from build_range_index
    forecast_frame["slot"] = build_slot_series(forecast_frame["ds"], block_minutes)


    forecast_frame = get_batch_target_context(state, forecast_frame)
    recent_profiles, historical_df = get_recent_profiles_batch(state, start_date_obj, block_minutes)

    forecast_frame = select_best_profile_batch(forecast_frame, recent_profiles)

    if historical_df is None or historical_df.empty:
        logger.warning(f"Historical data required for {state.code} {forecast_type} prediction is missing. Using base_y only.")

    # Fetch weather features for all models (needed for response display)
    forecast_frame = _merge_weather_features(forecast_frame, state, block_minutes)

    if historical_df is not None and not historical_df.empty:
        historical_features = historical_df.rename(columns={"datetime": "ds", "load_mw": "y"})
        historical_features["ds"] = to_ist_naive(pd.to_datetime(historical_features["ds"]))
        historical_features = historical_features[["ds", "y"]].sort_values("ds").reset_index(drop=True)
    else:
        historical_features = pd.DataFrame(columns=["ds", "y"])

    feature_frame = add_all_features(
        forecast_frame,
        state,
        historical_df=historical_features,
        interval_minutes=block_minutes,
    )
    feature_frame = add_prediction_diff_features(feature_frame, interval_minutes=block_minutes)

    active_model = load_model(
        state=state,
        model_type=model_type,
        forecast_type=forecast_type,
    )

    if active_model is None:
        raise ValueError(f"No active {forecast_type} model found for {state.code}. Train the model first.")

    for column in active_model.feature_cols:
        if column not in feature_frame.columns:
            feature_frame[column] = 0

    if model_type == ModelType.PROPHET:
        future = feature_frame[["ds"] + active_model.feature_cols].copy()
        future["ds"] = to_ist_naive(future["ds"])
        if active_model.feature_cols:
            future[active_model.feature_cols] = future[active_model.feature_cols].ffill().bfill()
        forecast = active_model.predict(future)
        feature_frame["mw_model"] = forecast["yhat"].values
    else:
        feature_matrix = feature_frame[active_model.feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0)
        feature_frame["mw_model"] = active_model.predict(feature_matrix)

    # We need to map is_holiday and is_weekend for the controls
    feature_frame = _apply_forecast_controls_batch(feature_frame)
    feature_frame = _scale_forecast_to_recent_actuals(feature_frame, state, start_date_obj, block_minutes)
    feature_frame["mw"] = feature_frame["mw"].rolling(3, center=True, min_periods=1).mean()

    # Actuals
    actual_load_df = get_state_load_data_for_range(
        state=state,
        start_date=start_date_obj,
        end_date=end_date_obj,
        interval_minutes=block_minutes,
        fill_missing=False,
    )

    if actual_load_df is not None and not actual_load_df.empty:
        actual_load_df = actual_load_df.rename(columns={"datetime": "ds", "load_mw": "actual_mw"})
        # Normalize both sides to naive IST to avoid datetime64[ns] vs datetime64[ns, tz] merge error
        actual_load_df["ds"] = to_ist_naive(pd.to_datetime(actual_load_df["ds"]))
        actual_load_df = actual_load_df.sort_values("ds").drop_duplicates(subset="ds")
        feature_frame["ds"] = to_ist_naive(feature_frame["ds"])
        feature_frame = pd.merge(feature_frame, actual_load_df, on="ds", how="left")
    else:
        feature_frame["actual_mw"] = None

    valid_forecast_df = feature_frame.dropna(subset=["actual_mw"]).copy()
    forecast_mape = (
        calculate_mape(
            valid_forecast_df["actual_mw"].astype(float).tolist(),
            valid_forecast_df["mw"].astype(float).tolist(),
        )
        if not valid_forecast_df.empty and len(valid_forecast_df) > 5
        else None
    )
    
    feature_frame["date"] = feature_frame["ds"].dt.date

    return {
        "df": feature_frame[
            [
                "ds",
                "date",
                "mw",
                "actual_mw",
                "temperature_c",
                "humidity_pct",
                "rain_mm",
                "wind_speed_ms",
                "is_holiday",
                "is_weekend",
            ]
        ],
        "mape": forecast_mape,
        "block_minutes": block_minutes,
        "forecast_type": forecast_type,
    }


def _apply_forecast_controls_batch(forecast_frame: pd.DataFrame) -> pd.DataFrame:
    controlled = forecast_frame.copy()

    controlled["delta"] = controlled["mw_model"] - controlled["base_y"]
    safe_base = controlled["base_y"].replace(0, np.nan)
    controlled["delta_pct"] = (controlled["delta"] / safe_base).replace([np.inf, -np.inf], 0).fillna(0)

    is_daytime = controlled["ds"].dt.hour.between(6, 18)
    
    # Base clips
    controlled["daytime_clip"] = 0.12
    controlled["nighttime_clip"] = 0.08
    
    # Weekend
    weekend_mask = controlled["is_weekend"] == True
    controlled.loc[weekend_mask, "daytime_clip"] = 0.14
    controlled.loc[weekend_mask, "nighttime_clip"] = 0.09
    
    # Holiday
    holiday_mask = controlled["is_holiday"] == True
    controlled.loc[holiday_mask, "daytime_clip"] = 0.16
    controlled.loc[holiday_mask, "nighttime_clip"] = 0.10

    controlled.loc[is_daytime, "delta_pct"] = controlled.loc[is_daytime, "delta_pct"].clip(
        -controlled.loc[is_daytime, "daytime_clip"],
        controlled.loc[is_daytime, "daytime_clip"],
    )
    controlled.loc[~is_daytime, "delta_pct"] = controlled.loc[~is_daytime, "delta_pct"].clip(
        -controlled.loc[~is_daytime, "nighttime_clip"],
        controlled.loc[~is_daytime, "nighttime_clip"],
    )

    temperature_impact = np.where(
        controlled["temperature_c"] >= 35,
        0.02,
        np.where(controlled["temperature_c"] <= 16, -0.015, 0.0),
    )
    rain_series = controlled["rain_mm"].fillna(0) if "rain_mm" in controlled.columns else 0
    rain_impact = np.where(rain_series > 5, -0.01, 0.0)

    controlled["mw"] = controlled["base_y"] * (1 + controlled["delta_pct"] + temperature_impact + rain_impact)
    controlled["mw"] = controlled["mw"].clip(lower=0)
    return controlled


def _scale_forecast_to_recent_actuals(
    forecast_frame: pd.DataFrame, state: State, start_date_obj, block_minutes: int
) -> pd.DataFrame:
    """
    Scales the generated forecast 'mw' column based on recent historical actuals.
    If no recent actuals are found, it leaves the forecast unchanged.
    """
    from power.services.historical_data import get_state_load_data_for_range

    end_date = pd.to_datetime(start_date_obj) - pd.Timedelta(days=1)
    start_date = end_date - pd.Timedelta(days=2)

    actuals = get_state_load_data_for_range(
        state=state,
        start_date=start_date.date(),
        end_date=end_date.date(),
        interval_minutes=block_minutes,
        fill_missing=False,
    )

    if actuals is None or actuals.empty:
        return forecast_frame

    # Compute recent average actual vs recent average base_y
    recent_actual_mean = actuals["load_mw"].mean()
    if recent_actual_mean <= 0:
        return forecast_frame

    # Find the average base_y from the forecast frame (as a proxy for recent levels)
    recent_base_mean = forecast_frame["base_y"].mean()
    if recent_base_mean <= 0:
        return forecast_frame

    # Calculate a conservative scaling factor (max 10% adjustment)
    scale_factor = recent_actual_mean / recent_base_mean
    scale_factor = max(0.90, min(1.10, scale_factor))

    # Apply scaling
    forecast_frame["mw"] = forecast_frame["mw"] * scale_factor

    return forecast_frame
