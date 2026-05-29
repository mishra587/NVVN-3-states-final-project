import pandas as pd
from django.utils import timezone
from power.models import Weather
from power.models.state import State
from power.models.weather import Source
from core.utils.helper import IST, to_ist_naive
from core.utils.logger import get_logger


logger = get_logger(__name__)







def fetch_weather_from_db(state: State, start_date, end_date):
    try:
        logger.info(f"Fetching weather data for {state.code} from {start_date} to {end_date}")
        
        # Use model's get_for_range method
        qs = Weather.get_for_range(state.code, start_date, end_date).values(
            "datetime", "temperature_c", "humidity_pct", "rain_mm", "wind_speed_ms"
        )

        if not qs.exists():
            logger.warning(f"No weather data found for {state.code} in given date range")
            return pd.DataFrame()

        weather = pd.DataFrame(list(qs))
        weather["datetime"] = to_ist_naive(pd.to_datetime(weather["datetime"]))
        weather = weather.rename(columns={"datetime": "ds"})

        logger.info(f"Successfully fetched {len(weather)} weather records for {state.code}")
        return weather
        
    except Exception as e:
        logger.error(f"Error fetching weather data for {state.code}: {e}")
        return pd.DataFrame()







def store_weather_in_db(state: State, weather_df: pd.DataFrame, source=Source.OPEN_METEO):
    try:
        if weather_df.empty:
            logger.warning(f"Empty weather dataframe provided for {state.code}")
            return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0}

        if 'datetime' not in weather_df.columns or 'temperature_c' not in weather_df.columns:
            error_msg = "DataFrame must contain 'datetime' and 'temperature_c' columns"
            logger.error(error_msg)
            raise ValueError(error_msg)

        logger.info(f"Storing {len(weather_df)} weather records for {state.code} from source: {source}")

        data_list = []
        for _, row in weather_df.iterrows():
            try:
                dt = row["datetime"]
                
                if dt.tzinfo is None:
                    dt = timezone.make_aware(dt, IST)
                else:
                    dt = dt.astimezone(IST)

                data_item = {
                    'datetime': dt,
                    'temperature_c': row["temperature_c"],
                    'humidity_pct': row.get("humidity_pct"),
                    'rain_mm': row.get("rain_mm"),
                    'wind_speed_ms': row.get("wind_speed_ms"),
                    'wind_direction': row.get("wind_direction"),
                    'pressure_hpa': row.get("pressure_hpa"),
                    'cloud_cover_pct': row.get("cloud_cover_pct"),
                    'condition': row.get("condition"),
                    'is_forecast': row.get("is_forecast", False),
                }
                
                data_list.append(data_item)
                
            except Exception as e:
                logger.error(f"Error processing row for {state.code}: {e}")
                continue

        if not data_list:
            logger.warning(f"No valid data to store for {state.code}")
            return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0}

        result = Weather.bulk_create_weather_hourly(
            state=state,
            data_list=data_list,
            source=source,
            chunk_size=500
        )

        logger.info(f"Successfully stored weather data for {state.code}: "
                   f"Created {result['created']}, Updated {result['updated']}, "
                   f"Skipped {result['skipped']}")

        return result

    except ValueError as e:
        logger.error(f"Validation error for {state.code}: {e}")
        return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0, 'error': str(e)}
        
    except Exception as e:
        logger.error(f"Unexpected error storing weather data for {state.code}: {e}")
        return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0, 'error': str(e)}
