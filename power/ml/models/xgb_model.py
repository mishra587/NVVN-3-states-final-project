import numpy as np
from xgboost import XGBRegressor
from sklearn.model_selection import TimeSeriesSplit

import optuna

from core.utils.logger import get_logger


logger = get_logger(__name__)


# =========================================================
# TRAIN MODEL
# =========================================================

def train_xgb_model(df,target_col="y",weight_col="sample_weight",optimize_hyperparams=False):

    exclude_cols = ["y", "ds", "sample_weight", "mmdd", "slot"]

    feature_cols = [c for c in df.columns if c not in exclude_cols]

    X = df[feature_cols]
    y = df[target_col]

    # Drop features that are entirely NaN
    nan_features = [col for col in feature_cols if X[col].isna().all()]
    if nan_features:
        logger.warning(f"Dropping features that are entirely NaN: {nan_features}")
        X = X.drop(columns=nan_features)
        feature_cols = [c for c in feature_cols if c not in nan_features]

    weights = df[weight_col] if weight_col in df.columns else None

    logger.info(f"Training with {len(feature_cols)} features")

    # ------------------------------------------------
    # HYPERPARAM OPT
    # ------------------------------------------------

    tscv = TimeSeriesSplit(n_splits=5)

    if optimize_hyperparams:
        params = optimize_xgb_hyperparameters(X, y, weights, tscv)
    else:
        params = {
            "n_estimators": 600,
            "learning_rate": 0.02,
            "max_depth": 6,
            "subsample": 0.9,
            "colsample_bytree": 0.9,
            "min_child_weight": 5,
            "gamma": 0.05,
            "reg_alpha": 0.2,
            "reg_lambda": 2.0
        }

    # ------------------------------------------------
    # BASE PARAMS
    # ------------------------------------------------

    params.update({
        "tree_method": "hist",
        "random_state": 42,
        "n_jobs": -1,
        "objective": "reg:squarederror",
        "early_stopping_rounds": 50
    })

    model = XGBRegressor(**params)

    # ------------------------------------------------
    # TRAIN / VALIDATION SPLIT (TIME SAFE)
    # ------------------------------------------------

    split = int(len(df) * 0.8)

    X_train = X.iloc[:split]
    X_val = X.iloc[split:]

    y_train = y.iloc[:split]
    y_val = y.iloc[split:]

    w_train = weights.iloc[:split] if weights is not None else None
    w_val = weights.iloc[split:] if weights is not None else None

    # ------------------------------------------------
    # TRAIN
    # ------------------------------------------------

    model.fit(
        X_train,
        y_train,
        sample_weight=w_train,
        eval_set=[(X_val, y_val)],
        sample_weight_eval_set=[w_val] if w_val is not None else None,
        verbose=False
    )

    # ------------------------------------------------
    # VALIDATION METRIC
    # ------------------------------------------------

    preds = model.predict(X_val)

    # ⚠️ SAFE MAPE (avoid division by zero)
    epsilon = 1e-5
    val_mape = np.mean(np.abs((y_val - preds) / (y_val + epsilon))) * 100

    logger.info(f"Validation MAPE {val_mape:.2f}%")

    model.feature_cols = feature_cols
    model.training_params = params

    return model








# =========================================================
# HYPERPARAM OPTIMIZATION
# =========================================================

def optimize_xgb_hyperparameters(X,y,sample_weight,tscv,trials=20):
    # ------------------------------------------------
    # SAMPLING (SPEED UP)
    # ------------------------------------------------

    if len(X) > 80000:
        sample_idx = np.random.choice(len(X), 80000, replace=False)
        X = X.iloc[sample_idx].sort_index()
        y = y.iloc[sample_idx].sort_index()

        if sample_weight is not None:
            sample_weight = sample_weight.iloc[sample_idx].sort_index()

    # ------------------------------------------------
    # OBJECTIVE
    # ------------------------------------------------

    def objective(trial):

        params = {
            "n_estimators": trial.suggest_int("n_estimators", 300, 900),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.08, log=True),
            "max_depth": trial.suggest_int("max_depth", 4, 10),
            "subsample": trial.suggest_float("subsample", 0.7, 1),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.7, 1),
            "min_child_weight": trial.suggest_int("min_child_weight", 1, 8),
            "gamma": trial.suggest_float("gamma", 0, 0.3),
            "reg_alpha": trial.suggest_float("reg_alpha", 0, 1.5),
            "reg_lambda": trial.suggest_float("reg_lambda", 0.5, 2),
            "early_stopping_rounds": 30
        }

        model = XGBRegressor(
            **params,
            tree_method="hist",
            random_state=42,
            n_jobs=-1,
            objective="reg:squarederror"
        )

        scores = []

        for train_idx, val_idx in tscv.split(X):

            X_train = X.iloc[train_idx]
            X_val = X.iloc[val_idx]

            y_train = y.iloc[train_idx]
            y_val = y.iloc[val_idx]

            w_train = sample_weight.iloc[train_idx] if sample_weight is not None else None
            w_val = sample_weight.iloc[val_idx] if sample_weight is not None else None

            model.fit(
                X_train,
                y_train,
                sample_weight=w_train,
                eval_set=[(X_val, y_val)],
                sample_weight_eval_set=[w_val] if w_val is not None else None,
                verbose=False
            )

            preds = model.predict(X_val)

            # SAFE MAPE
            epsilon = 1e-5
            mape = np.mean(np.abs((y_val - preds) / (y_val + epsilon)))

            scores.append(mape)

        return np.mean(scores)

    # ------------------------------------------------
    # OPTUNA STUDY
    # ------------------------------------------------

    study = optuna.create_study(direction="minimize")

    study.optimize(objective, n_trials=trials, n_jobs=1)

    logger.info(f"Best params: {study.best_params}")

    return study.best_params
