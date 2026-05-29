import pandas as pd
from core.utils.helper import to_ist_naive
from power.utils.timeblocks import interval_to_pandas_freq



# ------------------------------------------------------------------
# OUTLIER CLEAN (SAFE)
# ------------------------------------------------------------------
def clean_outliers(df: pd.DataFrame, block_minutes: int = 5) -> pd.DataFrame:
    """Clean outliers from time series data"""
    df = df.copy()

    # Ensure datetime is proper
    df["ds"] = pd.to_datetime(df["ds"])
    df["ds"] = to_ist_naive(df["ds"])
    
    df = df.set_index("ds")
    df.index = pd.to_datetime(df.index)

    slots = int((24 * 60) / block_minutes)

    rolling_mean = df["y"].rolling(slots).mean()
    rolling_std = df["y"].rolling(slots).std()

    df.loc[(df["y"] - rolling_mean).abs() > 3 * rolling_std, "y"] = None

    # Interpolate missing values
    df["y"] = df["y"].interpolate(method='time').bfill().ffill()

    return df.reset_index()









# ----------------------------------
# 🔥 Weather Interpolation Function
# ----------------------------------
def interpolate_weather_to_interval(
    weather_df: pd.DataFrame,
    interval_minutes: int = 5,
) -> pd.DataFrame:
    if weather_df.empty:
        return weather_df
    
    if 'ds' not in weather_df.columns:
        return weather_df
    
    df = weather_df.copy()
    
    df['ds'] = pd.to_datetime(df['ds'])
    df = df.sort_values('ds')
    
    
    # 🔥 5-MIN INTERPOLATION
    df_interpolated = (
        df.set_index("ds")
        .resample(interval_to_pandas_freq(interval_minutes))
        .interpolate(method='time')
        .reset_index()
    )
    
    return df_interpolated


def interpolate_weather_to_5min(weather_df: pd.DataFrame) -> pd.DataFrame:
    return interpolate_weather_to_interval(weather_df, interval_minutes=5)





# ----------------------------------
# 🔥 MAPE Calculation Function
# ----------------------------------

def calculate_mape(df, model):
    """Calculate MAPE on validation set"""
    # Simple implementation - you may want proper validation
    from sklearn.metrics import mean_absolute_percentage_error
    
    # Use last 10% as validation
    split = int(len(df) * 0.9)
    X = df[model.feature_cols].iloc[split:]
    y_true = df['y'].iloc[split:]
    y_pred = model.predict(X)
    
    return float(mean_absolute_percentage_error(y_true, y_pred))








# ----------------------------------
# 🔥 RMSE Calculation Function
# ----------------------------------

def calculate_rmse(df, model):
    """Calculate RMSE on validation set"""
    from sklearn.metrics import mean_squared_error
    import numpy as np
    
    split = int(len(df) * 0.9)
    X = df[model.feature_cols].iloc[split:]
    y_true = df['y'].iloc[split:]
    y_pred = model.predict(X)
    
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))








# ----------------------------------
# 🔥 Memory Optimization Function
# ----------------------------------

def optimize_memory(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.select_dtypes(include=["float64"]).columns:
        df[col] = df[col].astype("float32")

    for col in df.select_dtypes(include=["int64"]).columns:
        df[col] = df[col].astype("int32")

    return df
