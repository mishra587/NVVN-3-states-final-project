from __future__ import annotations

from datetime import timedelta

import pandas as pd

from power.ml.prediction.state_load_forecasting import generate_state_load_forecast


def build_batch_forecast_points(state, start_date, total_days: int):
    if total_days <= 0:
        return pd.DataFrame()
        
    end_date = start_date + timedelta(days=total_days - 1)
    
    # Generate batched forecast
    forecast_result = generate_state_load_forecast(state=state, start_date=start_date, end_date=end_date)
    forecast_df = forecast_result["df"]
    forecast_type = forecast_result["forecast_type"]
    
    if forecast_df.empty:
        return pd.DataFrame()
        
    # Format points
    points_df = forecast_df[["ds", "date", "mw", "actual_mw", "temperature_c"]].copy()
    points_df.rename(columns={"ds": "datetime", "temperature_c": "temperature"}, inplace=True)
    points_df["datetime"] = points_df["datetime"].dt.isoformat()
    points_df["state_code"] = state.code
    points_df["forecast_type"] = forecast_type
    
    return points_df


def build_fourteen_day_forecast_points(state, start_date):
    return build_batch_forecast_points(state=state, start_date=start_date, total_days=14)
