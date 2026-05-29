import pandas as pd
from dateutil.relativedelta import relativedelta
from django.utils import timezone

from power.ml.features import add_all_features
from power.ml.model_store import save_model
from power.ml.models.xgb_model import train_xgb_model
from power.ml.progress import log_progress
from power.ml.trainy.common import (
    calculate_mape,
    calculate_rmse,
    clean_outliers,
    interpolate_weather_to_interval,
    optimize_memory,
)
from power.models import ModelType
from power.models.state import State
from power.services.historical_data import get_state_load_data_for_range
from core.utils.helper import to_ist_naive
from core.utils.logger import get_logger
from power.utils.timeblocks import get_state_block_minutes, interval_to_pandas_freq
from power.utils.weather import get_weather_for_training


logger = get_logger(__name__)


def train_state_load_model(state: State):
    logger = get_logger(f"TRAIN-{state.code}")
    block_minutes = get_state_block_minutes(state)
    forecast_type = f"{block_minutes}min"

    try:
        log_progress(logger, f"Initializing {forecast_type} training", ModelType.XGBOOST.value, 5)

        end_date = timezone.now()
        start_date = end_date - relativedelta(years=5)

        logger.info(
            "Training period %s -> %s | block=%s minutes",
            start_date.date(),
            end_date.date(),
            block_minutes,
        )

        log_progress(logger, "Fetching historical load", ModelType.XGBOOST.value, 10)
        raw_load = get_state_load_data_for_range(
            state=state,
            start_date=start_date.date(),
            end_date=end_date.date(),
            interval_minutes=block_minutes,
            fill_missing=False,
        )

        if raw_load is None or raw_load.empty:
            msg = f"No training data found for {state.code}, skipping"
            logger.warning(msg)
            raise ValueError(msg)

        raw_load["datetime"] = pd.to_datetime(raw_load["datetime"])
        raw_load = raw_load.sort_values("datetime").reset_index(drop=True)

        if "load_mw" not in raw_load.columns:
            raise ValueError(f"'load_mw' column missing for {state.code}")

        raw_load["y"] = raw_load["load_mw"]

        log_progress(logger, "Resampling", ModelType.XGBOOST.value, 20)
        load_df = (
            raw_load.set_index("datetime")[["y"]]
            .resample(interval_to_pandas_freq(block_minutes))
            .mean()
            .interpolate(method="time")
            .reset_index()
            .rename(columns={"datetime": "ds"})
        )
        load_df = load_df.sort_values("ds").reset_index(drop=True)

        logger.info("Resampled rows for %s: %s", state.code, len(load_df))

        load_df["ds"] = to_ist_naive(pd.to_datetime(load_df["ds"]))

        log_progress(logger, "Fetching weather", ModelType.XGBOOST.value, 25)
        weather_df = get_weather_for_training(state, load_df)

        if weather_df is not None and not weather_df.empty:
            weather_df = interpolate_weather_to_interval(weather_df, interval_minutes=block_minutes)
            weather_df["ds"] = to_ist_naive(pd.to_datetime(weather_df["ds"]))

            weather_df = weather_df.sort_values("ds").reset_index(drop=True)
            training_df = pd.merge(load_df, weather_df, on="ds", how="left")
        else:
            logger.warning("Weather missing for %s, using defaults", state.code)
            training_df = load_df.copy()
            training_df["temperature_c"] = 25
            training_df["humidity_pct"] = 50
            training_df["rain_mm"] = 0
            training_df["wind_speed_ms"] = 3

        for column in ["temperature_c", "humidity_pct", "rain_mm", "wind_speed_ms"]:
            if column in training_df.columns:
                training_df[column] = training_df[column].interpolate(limit=48).bfill().ffill()

        log_progress(logger, "Adding features", ModelType.XGBOOST.value, 35)
        historical_feature_df = raw_load[["datetime", "y"]].rename(columns={"datetime": "ds"})
        historical_feature_df["ds"] = to_ist_naive(pd.to_datetime(historical_feature_df["ds"]))
        historical_feature_df = historical_feature_df.sort_values("ds").reset_index(drop=True)

        training_df = training_df.sort_values("ds").reset_index(drop=True)
        training_df = add_all_features(
            training_df,
            state,
            historical_feature_df,
            interval_minutes=block_minutes,
        )

        log_progress(logger, "Cleaning outliers", ModelType.XGBOOST.value, 65)
        training_df = clean_outliers(training_df, block_minutes=block_minutes)

        log_progress(logger, "Adding weights", ModelType.XGBOOST.value, 70)
        training_df["sample_weight"] = 1.0

        if "is_peak" in training_df.columns:
            training_df.loc[training_df["is_peak"] == 1, "sample_weight"] *= 3

        if "is_weekend" in training_df.columns:
            training_df.loc[training_df["is_weekend"] == 1, "sample_weight"] *= 1.5

        if "is_holiday" in training_df.columns:
            training_df.loc[training_df["is_holiday"] == 1, "sample_weight"] *= 2

        log_progress(logger, "Final preparation", ModelType.XGBOOST.value, 75)
        training_df = training_df.dropna(subset=["y"]).reset_index(drop=True)
        training_df = optimize_memory(training_df)

        logger.info("Final training dataset for %s: %s", state.code, training_df.shape)

        MIN_ROWS = 5000
        if len(training_df) < MIN_ROWS:
            msg = (
                f"XGBoost training skipped for {state.code}: insufficient historical data.\n"
                f"  Found    : {len(training_df)} data rows (after feature engineering)\n"
                f"  Required : {MIN_ROWS} minimum rows\n"
                f"  Action   : Upload more historical load data (at least ~18 months of 5-min data)."
            )
            logger.warning(msg)
            raise ValueError(msg)

        log_progress(logger, "Training model", ModelType.XGBOOST.value, 80)
        trained_model = train_xgb_model(df=training_df, optimize_hyperparams=len(training_df) > 20000)

        log_progress(logger, "Calculating metrics", ModelType.XGBOOST.value, 90)
        mape = calculate_mape(training_df, trained_model)
        rmse = calculate_rmse(training_df, trained_model)

        logger.info("Training metrics for %s | MAPE=%.2f%% RMSE=%.2f", state.code, mape, rmse)

        log_progress(logger, "Saving model", ModelType.XGBOOST.value, 95)
        excluded_columns = ["y", "ds", "sample_weight"]
        feature_columns = [column for column in training_df.columns if column not in excluded_columns]

        save_model(
            state=state,
            model_type=ModelType.XGBOOST,
            model=trained_model,
            forecast_type=forecast_type,
            feature_columns=feature_columns,
            metrics={
                "mape": mape,
                "rmse": rmse,
                "rows": len(training_df),
                "features": len(feature_columns),
                "block_minutes": block_minutes,
            },
            hyperparameters=trained_model.training_params,
            trained_by="system",
        )

        log_progress(logger, "Training complete", ModelType.XGBOOST.value, 100)
        return trained_model

    except Exception as exc:
        logger.error("Training failed for %s: %s", state.code, exc, exc_info=True)
        raise exc
