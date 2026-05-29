import numpy as np
import pandas as pd
from prophet import Prophet
from sklearn.model_selection import TimeSeriesSplit
import optuna
import gc

from core.utils.helper import to_ist_naive
from core.utils.logger import get_logger

logger = get_logger(__name__)


def train_prophet_model(df: pd.DataFrame, target_col="y", optimize_hyperparams=False):

    df = df.copy()

    if "ds" not in df.columns or target_col not in df.columns:
        raise ValueError("Data must contain 'ds' and target column")

    df["ds"] = pd.to_datetime(df["ds"], errors="coerce")
    df = df.dropna(subset=["ds", target_col])

    df["ds"] = to_ist_naive(df["ds"])

    df = df.sort_values("ds").reset_index(drop=True)

    df["y"] = df[target_col]

    exclude_cols = ["ds", "y", "mmdd", "slot"]
    feature_cols = [c for c in df.columns if c not in exclude_cols]

    logger.info(f"Training with {len(feature_cols)} features")

    # season encoding
    if "season" in df.columns:
        season_dummies = pd.get_dummies(df["season"], prefix="season")
        df = pd.concat([df.drop(columns=["season"]), season_dummies], axis=1)
        feature_cols = [c for c in df.columns if c not in exclude_cols]

    # bool → int (memory optimized)
    for col in feature_cols:
        if df[col].dtype == "bool":
            df[col] = df[col].astype("int8")

    # fill missing
    df[feature_cols] = df[feature_cols].ffill().bfill()

    # drop fully NaN columns
    nan_features = [col for col in feature_cols if df[col].isna().all()]
    if nan_features:
        logger.warning(f"Dropping fully NaN features: {nan_features}")
        df = df.drop(columns=nan_features)
        feature_cols = [c for c in feature_cols if c not in nan_features]

    df = df.dropna(subset=["y"]).reset_index(drop=True)

    # ⚡ MEMORY OPTIMIZATION
    df[feature_cols] = df[feature_cols].astype("float32")
    df["y"] = df["y"].astype("float32")

    # split
    split = int(len(df) * 0.8)
    train_df = df.iloc[:split].copy()
    val_df = df.iloc[split:].copy()

    if len(train_df) < 2:
        raise ValueError("Train data too small")

    # params
    if optimize_hyperparams:
        params = optimize_prophet_hyperparameters(train_df, feature_cols)
    else:
        params = {
            "changepoint_prior_scale": 0.03,
            "seasonality_prior_scale": 10,
        }

    # model
    m = Prophet(
        daily_seasonality=True,
        weekly_seasonality=True,
        yearly_seasonality=True,
        n_changepoints = 25,
        changepoint_prior_scale=params["changepoint_prior_scale"],
        seasonality_prior_scale=params["seasonality_prior_scale"],
        seasonality_mode="multiplicative", 
    )

    for col in feature_cols:
        m.add_regressor(col)

    logger.info(f"Fitting Prophet on {len(train_df)} rows")

    # ✅ FAST + LOW MEMORY FIT
    m.fit(train_df, algorithm="LBFGS", iter=100)

    # free memory
    del train_df
    gc.collect()

    # validation
    if len(val_df) > 0:
        future = val_df[["ds"] + feature_cols].copy()

        # chunk prediction to avoid memory spike
        chunk_size = 20000
        preds = []

        for i in range(0, len(future), chunk_size):
            chunk = future.iloc[i:i + chunk_size]
            preds.append(m.predict(chunk))

        forecast = pd.concat(preds)

        y_val = val_df["y"].values
        y_pred = forecast["yhat"].values

        epsilon = 1e-5
        val_mape = np.mean(np.abs((y_val - y_pred) / (y_val + epsilon))) * 100

        logger.info(f"Validation MAPE {val_mape:.2f}%")

        del future, forecast, preds
        gc.collect()
    else:
        val_mape = None

    m.feature_cols = feature_cols
    m.training_params = params
    m.validation_mape = val_mape

    return m


# =========================================================
# HYPERPARAM OPTIMIZATION
# =========================================================

def optimize_prophet_hyperparameters(df, feature_cols, trials=20):

    def objective(trial):

        params = {
            "changepoint_prior_scale": trial.suggest_float("changepoint_prior_scale", 0.01, 0.1),
            "seasonality_prior_scale": trial.suggest_float("seasonality_prior_scale", 5, 20),
        }

        tscv = TimeSeriesSplit(n_splits=3)
        scores = []

        for train_idx, val_idx in tscv.split(df):

            train_df = df.iloc[train_idx].copy()
            val_df = df.iloc[val_idx].copy()

            m = Prophet(
                daily_seasonality=True,
                weekly_seasonality=True,
                yearly_seasonality=True,
                n_changepoints = 25,
                changepoint_prior_scale=params["changepoint_prior_scale"],
                seasonality_prior_scale=params["seasonality_prior_scale"],
                seasonality_mode="multiplicative", 
            )

            for col in feature_cols:
                m.add_regressor(col)

            m.fit(train_df, algorithm="LBFGS", iter=100)

            del train_df

            future = val_df[["ds"] + feature_cols]
            forecast = m.predict(future)

            y_val = val_df["y"].values
            y_pred = forecast["yhat"].values

            epsilon = 1e-5
            mape = np.mean(np.abs((y_val - y_pred) / (y_val + epsilon)))

            scores.append(mape)

            del future, forecast
            gc.collect()

        return np.mean(scores)

    study = optuna.create_study(direction="minimize")
    study.optimize(objective, n_trials=trials, n_jobs=1)

    logger.info(f"Best params: {study.best_params}")

    return study.best_params
