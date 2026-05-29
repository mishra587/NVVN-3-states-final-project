# utils/weather.py
from datetime import date, datetime, timedelta
import os
import time
from typing import Union, Optional
import pandas as pd
import requests

from power.models.weather import Condition, Source
from core.utils.logger import get_logger
from power.models import State
from power.services.weather import fetch_weather_from_db, store_weather_in_db
from power.utils.proxy import get_proxies

logger = get_logger("WeatherFetch")
proxies = get_proxies()




# Constants
API_TIMEOUT = int(os.getenv("WEATHER_API_TIMEOUT", "10"))
RETRY_ATTEMPTS = int(os.getenv("WEATHER_RETRY_ATTEMPTS", "2"))
RETRY_DELAY = int(os.getenv("WEATHER_RETRY_DELAY", "1"))
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Weather parameters
HOURLY_PARAMS = [
    "temperature_2m",
    "relativehumidity_2m",
    "windspeed_10m",
    "winddirection_10m",
    "precipitation",
    "pressure_msl",
    "cloudcover"
]

# DataFrame column mapping
COLUMN_MAPPING = {
    "temperature_2m": "temperature_c",
    "relativehumidity_2m": "humidity_pct",
    "windspeed_10m": "wind_speed_ms",
    "winddirection_10m": "wind_direction",
    "precipitation": "rain_mm",
    "pressure_msl": "pressure_hpa",
    "cloudcover": "cloud_cover_pct"
}





def _parse_date(date_input: Union[str, date]) -> date:
    """Parse date input to date object"""
    if isinstance(date_input, date):
        return date_input
    return datetime.strptime(date_input, "%Y-%m-%d").date()






def _make_api_request(url: str, params: dict, state_code: str, context: str) -> Optional[dict]:
    """Make API request with retry logic"""
    for attempt in range(RETRY_ATTEMPTS):
        try:
            r = requests.get(url, params=params, timeout=API_TIMEOUT,proxies=proxies)
            r.raise_for_status()
            data = r.json()
            logger.info(f"[{state_code}] Weather fetched: {context}")
            return data
        except Exception as e:
            if attempt == RETRY_ATTEMPTS - 1:
                logger.error(f"[{state_code}] Weather fetch failed: {context} - {e}")
                return None
            time.sleep(RETRY_DELAY)
    return None





def _get_source_value(source: str) -> str:
    """Get source value from model choices"""
    
    source_map = {
        'open_meteo': Source.OPEN_METEO.value,
        'nasa_power': Source.NASA_POWER.value,
        'imd': Source.IMD.value,
        'manual': Source.MANUAL.value,
    }
    
    return source_map.get(source, Source.OPEN_METEO.value)





def _calculate_condition(row: pd.Series) -> str:
    """Calculate weather condition based on parameters"""
    rain = row.get('rain_mm', 0)
    clouds = row.get('cloud_cover_pct', 0)
    
    if pd.isna(rain) or pd.isna(clouds):
        return None
    
    if rain > 10:
        return Condition.HEAVY_RAIN.value 
    elif rain > 2:
        return Condition.RAINY.value 
    elif rain > 0:
        return Condition.LIGHT_RAIN.value
    elif clouds > 80:
        return Condition.CLOUDY.value
    elif clouds > 30:
        return Condition.PARTLY_CLOUDY.value
    else:
        return Condition.CLEAR.value





def _create_dataframe(data: dict, state_code: str) -> pd.DataFrame:
    """Create DataFrame from API response with calculated condition"""
    if "hourly" not in data:
        logger.warning(f"[{state_code}] No hourly data in response")
        return pd.DataFrame()
    
    hourly = data["hourly"]
    
    # Build DataFrame with all fields
    df_dict = {"datetime": hourly["time"]}
    for api_field, df_field in COLUMN_MAPPING.items():
        if api_field in hourly:
            df_dict[df_field] = hourly[api_field]
    
    df = pd.DataFrame(df_dict)
    
    # Calculate condition based on weather parameters
    df["condition"] = df.apply(_calculate_condition, axis=1)
    
    from core.utils.helper import to_ist_naive
    df["datetime"] = to_ist_naive(pd.to_datetime(df["datetime"]))
    df["state_code"] = state_code
    
    logger.info(f"[{state_code}] Added condition field to {len(df)} records")
    
    return df






def fetch_weather_batch(state: State, start_date: Union[str, date], end_date: Union[str, date],source: Source = Source.OPEN_METEO.value) -> pd.DataFrame:
    """
    Fetch weather data for a date range in a single API call
    """
    start_dt = _parse_date(start_date)
    end_dt = _parse_date(end_date)
    today = datetime.now().date()

    # Handle mixed past/future ranges
    if start_dt < today <= end_dt:
        logger.info(f"[{state.code}] Date range spans past and future, splitting...")
        
        all_dfs = []
        
        # Past part
        if start_dt < today:
            past_df = fetch_weather_batch(state, start_dt, today - timedelta(days=1))
            if not past_df.empty:
                all_dfs.append(past_df)
        
        # Future part
        if end_dt >= today:
            future_df = fetch_weather_batch(state, today, end_dt)
            if not future_df.empty:
                all_dfs.append(future_df)
        
        if not all_dfs:
            return pd.DataFrame()
        return pd.concat(all_dfs, ignore_index=True)

    # Determine API URL
    if end_dt < today:
        url = ARCHIVE_URL
        api_type = "ARCHIVE"
    else:
        url = FORECAST_URL
        api_type = "FORECAST"

    params = {
        "latitude": round(state.latitude, 4),
        "longitude": round(state.longitude, 4),
        "hourly": HOURLY_PARAMS,
        "start_date": start_dt.strftime("%Y-%m-%d"),
        "end_date": end_dt.strftime("%Y-%m-%d"),
        "timezone": "Asia/Kolkata",
    }

    context = f"{api_type} {start_dt} to {end_dt}"
    data = _make_api_request(url, params, state.code, context)
    
    if not data:
        return pd.DataFrame()

    df = _create_dataframe(data, state.code)
    
    if not df.empty:
        df["source"] = _get_source_value(source)
        logger.info(f"[{state.code}] Fetched {len(df)} weather records in batch from {source}")
    
    return df






def fetch_weather_range(state: State, start_date: Union[str, date], end_date: Union[str, date]) -> pd.DataFrame:
    logger.info(f"[{state.code}] Fetching weather range: {start_date} to {end_date}")
    
    df = fetch_weather_batch(state, start_date, end_date)
    
    if df.empty:
        logger.warning(f"[{state.code}] No weather data for range {start_date} to {end_date}")
    else:
        logger.info(f"[{state.code}] Total weather records: {len(df)}")
    
    return df






def ensure_weather_data(
    state: State,
    start_date: Union[str, date],
    end_date: Union[str, date],
    force_refresh: bool = False,
    fetch_missing: bool = True,
) -> pd.DataFrame:
    logger.info(f"[{state.code}] Ensuring weather data: {start_date} to {end_date}")
    
    start_dt = _parse_date(start_date)
    end_dt = _parse_date(end_date)
    
    # Try DB first (unless force refresh)
    if not force_refresh:
        weather_df = fetch_weather_from_db(state, start_dt, end_dt)
        if not weather_df.empty:
            logger.info(f"[{state.code}] Found {len(weather_df)} records in DB")
            return weather_df

    if not fetch_missing:
        logger.info(f"[{state.code}] Weather API fetch disabled; using DB data only")
        return pd.DataFrame()
    
    # Fetch from API
    logger.info(f"[{state.code}] Fetching from API...")
    weather_df = fetch_weather_range(state, start_dt, end_dt)
    
    if weather_df.empty:
        logger.warning(f"[{state.code}] Could not fetch from API")
        return pd.DataFrame()
    
    # Store in DB
    store_result = store_weather_in_db(state, weather_df)
    logger.info(f"[{state.code}] Stored {store_result.get('created', 0)} records in DB")
    
    # Return from DB for consistent format
    return fetch_weather_from_db(state, start_dt, end_dt)







def get_weather_for_training(state: State, load_df: pd.DataFrame) -> pd.DataFrame:
    start_date = load_df["ds"].min().date()
    end_date = load_df["ds"].max().date()
    
    # If range includes today, we might want to force refresh to get latest hourly data
    today = datetime.now().date()
    force_refresh = False
    if start_date <= today <= end_date:
        force_refresh = True
        
    return ensure_weather_data(state, start_date, end_date, force_refresh=force_refresh)
