import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta
from django.utils import timezone

from power.ml.features import add_all_features
from power.ml.model_store import save_model
from power.ml.models.prophet_model import train_prophet_model
from power.ml.progress import log_progress
from power.ml.trainy.common import interpolate_weather_to_interval
from power.models import ModelType, State
from power.services.historical_data import get_state_load_data_for_range
from core.utils.helper import to_ist_naive
from core.utils.logger import get_logger
from power.utils.timeblocks import get_state_block_minutes, interval_to_pandas_freq
from power.utils.weather import get_weather_for_training




def train_state_prophet_model(state: State):
    logger = get_logger(f"PROPHET-{state.code}")
    block_minutes = get_state_block_minutes(state)
    forecast_type = f"{block_minutes}min"

    try:
        log_progress(logger, "Initializing Prophet training", ModelType.PROPHET.value, 5)

        end_date = timezone.now()
        start_date = end_date - relativedelta(years=2)

        logger.info(
            "Prophet training period %s -> %s | block=%s minutes",
            start_date.date(),
            end_date.date(),
            block_minutes,
        )

        # ================= FETCH =================
        log_progress(logger, "Fetching historical load", ModelType.PROPHET.value, 10)

        raw_load = get_state_load_data_for_range(
            state=state,
            start_date=start_date.date(),
            end_date=end_date.date(),
            interval_minutes=block_minutes,
            fill_missing=False,
        )

        if raw_load is None or raw_load.empty:
            raise ValueError(f"No training data found for {state.code}")

        raw_load["datetime"] = pd.to_datetime(raw_load["datetime"], errors="coerce")
        raw_load = raw_load.dropna(subset=["datetime"]).sort_values("datetime").reset_index(drop=True)
        raw_load["y"] = raw_load["load_mw"]

        # ================= RESAMPLE =================
        log_progress(logger, "Resampling load", ModelType.PROPHET.value, 20)

        df = (
            raw_load.set_index("datetime")[["y"]]
            .resample(interval_to_pandas_freq(block_minutes))
            .mean()
            .interpolate(method="time")
            .reset_index()
            .rename(columns={"datetime": "ds"})
        )

        df["ds"] = to_ist_naive(pd.to_datetime(df["ds"]))
        df = df.sort_values("ds").reset_index(drop=True)

        # ================= FEATURES =================
        log_progress(logger, "Adding features", ModelType.PROPHET.value, 40)

        historical_df = raw_load[["datetime", "y"]].rename(columns={"datetime": "ds"})
        historical_df["ds"] = to_ist_naive(pd.to_datetime(historical_df["ds"]))

        df = add_all_features(
            df,
            state,
            historical_df,
            interval_minutes=block_minutes
        )

        df = df.dropna(subset=["y"]).reset_index(drop=True)

        # ⚡ MEMORY OPTIMIZATION (IMPORTANT)
        df = df.astype({col: "float32" for col in df.select_dtypes("float").columns})

        # ================= TRAIN =================
        log_progress(logger, f"Training Prophet model on {len(df)} points", ModelType.PROPHET.value, 50)

        model = train_prophet_model(df)

        # ================= METRICS =================
        log_progress(logger, "Calculating metrics", ModelType.PROPHET.value, 80)

        feature_cols = getattr(model, "feature_cols", [])

        eval_frame = df[["ds"] + feature_cols].copy()

        if feature_cols:
            eval_frame[feature_cols] = eval_frame[feature_cols].ffill().bfill()

        # ⚡ CHUNK PREDICTION (NO OOM)
        chunk_size = 10000
        preds = []

        for i in range(0, len(eval_frame), chunk_size):
            chunk = eval_frame.iloc[i:i+chunk_size]
            preds.append(model.predict(chunk))

        forecast = pd.concat(preds, ignore_index=True)

        del eval_frame
        del preds

        y_true = df["y"].astype("float32").to_numpy()
        y_pred = forecast["yhat"].astype("float32").to_numpy()

        del forecast

        epsilon = 1e-5
        mape = float(np.mean(np.abs((y_true - y_pred) / (y_true + epsilon))) * 100)
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))

        logger.info("Prophet metrics for %s | MAPE=%.2f%% RMSE=%.2f", state.code, mape, rmse)

        # ================= SAVE =================
        log_progress(logger, "Saving Prophet model", ModelType.PROPHET.value, 90)

        save_model(
            state=state,
            model_type=ModelType.PROPHET,
            model=model,
            forecast_type=forecast_type,
            feature_columns=feature_cols,
            metrics={
                "mape": mape,
                "rmse": rmse,
                "rows": len(df),
                "features": len(feature_cols),
                "block_minutes": block_minutes,
            },
            hyperparameters=getattr(model, "training_params", {}),
            trained_by="system",
        )

        log_progress(logger, "Prophet training complete", ModelType.PROPHET.value, 100)

        return model

    except Exception as exc:
        logger.error("Prophet training failed for %s: %s", state.code, exc, exc_info=True)
        raise
