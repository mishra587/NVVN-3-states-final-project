import logging
import pandas as pd
from datetime import date
from typing import Any

from django.db.models import QuerySet
from ninja.errors import HttpError

from power.services.historical_data import get_actual_load_data_for_date
from power.services.prediction_history import get_predictions
from power.ml.prediction import generate_state_load_forecast
from power.models import ModelType
from power.models.prediction_history import PredictionHistory
from power.models.season import Season
from power.utils.metrics import calculate_mape
from core.utils.helper import IST, make_ist
import holidays

logger = logging.getLogger(__name__)

_INDIA_HOLIDAYS = holidays.India()

def resolve_holiday(date_val, state) -> tuple[bool, str | None]:
    """
    Resolves holiday status and name for a given date and state.
    
    Required resolution order:
    1. State holiday from DB using `date + state_code`
    2. National holiday from DB using `date`
    3. Optional India calendar fallback only if DB has no match
    """
    from datetime import date
    import pandas as pd
    from power.models.holiday import Holiday
    from power.models.state import State
    
    # Standardize date_val to datetime.date
    if not isinstance(date_val, date):
        date_val = pd.to_datetime(date_val).date()
        
    state_obj = None
    if isinstance(state, str):
        state_obj = State.objects.filter(code__iexact=state).first()
    elif hasattr(state, 'code'):
        state_obj = state
        
    # 1. State holiday from DB using date + state_code
    if state_obj:
        state_holiday = Holiday.objects.filter(state=state_obj, date=date_val).first()
        if state_holiday:
            return True, state_holiday.name
            
    # 2. National holiday from DB using date
    national_holiday = Holiday.objects.filter(state__isnull=True, date=date_val).first()
    if national_holiday:
        return True, national_holiday.name
        
    # 3. Optional India calendar fallback only if DB has no match
    if date_val in _INDIA_HOLIDAYS:
        h_name = _INDIA_HOLIDAYS.get(date_val)
        return True, h_name
        
    return False, None


def _safe_round(val, decimals=2):
    try:
        if val is None or pd.isna(val):
            return None
        return round(float(val), decimals)
    except (ValueError, TypeError):
        return None


def _calculate_current_hour_mape(group_df: pd.DataFrame) -> dict | None:
    if "actual_mw" not in group_df.columns:
        return None

    valid_actuals = group_df.dropna(subset=["actual_mw"])
    if valid_actuals.empty:
        return None

    # Get the last available point's time
    last_time = valid_actuals["ds"].max()
    # We want to look at the last 1 hour of available actual data
    one_hour_ago = last_time - pd.Timedelta(hours=1)

    # Filter for the last hour (inclusive)
    last_hour_df = valid_actuals[valid_actuals["ds"] >= one_hour_ago]

    if last_hour_df.empty:
        return None

    try:
        mape = round(calculate_mape(
            last_hour_df["actual_mw"].astype(float).tolist(),
            last_hour_df["mw"].astype(float).tolist()
        ), 2)

        return {
            "mape": mape,
            "from_time": one_hour_ago.isoformat(),
            "to_time": last_time.isoformat()
        }
    except Exception:
        return None

def build_historical_forecast_list_response(
    state: Any,
    forecast_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    return get_predictions(
        state=state,
        forecast_date=forecast_date,
        from_date=from_date,
        to_date=to_date,
        page=page,
        page_size=page_size
    )


def _group_df_by_day(df: pd.DataFrame, res: dict, state: Any) -> list:
    data = []
    if df.empty:
        return data
        
    df["ds"] = df["ds"].apply(make_ist)
    df["datetime"] = df["ds"].apply(lambda x: x.isoformat())
        
    for d, group_df in df.groupby("date"):
        first_row = group_df.iloc[0]
        points = []
        for _, row in group_df.iterrows():
            points.append({
                "datetime": row["datetime"],
                "mw": _safe_round(row["mw"]),
                "temperature": _safe_round(row["temperature_c"]),
                "actual_mw": _safe_round(row.get("actual_mw")),
            })
            
        day_avg = _safe_round(group_df["mw"].mean())
        day_peak = _safe_round(group_df["mw"].max())
        mw_sum = group_df["mw"].sum()
        # Temperature aggregates
        avg_temp = _safe_round(group_df["temperature_c"].mean())
        max_temp = _safe_round(group_df["temperature_c"].max())
        min_temp = _safe_round(group_df["temperature_c"].min())
        day_energy = _safe_round(float(mw_sum) * res["block_minutes"] / 60.0 / 1000.0) if pd.notnull(mw_sum) else None
        
        valid_actuals = group_df.dropna(subset=["actual_mw"]) if "actual_mw" in group_df.columns else pd.DataFrame()
        day_mape = None
        if not valid_actuals.empty and len(valid_actuals) > 5:
            day_mape = round(calculate_mape(
                valid_actuals["actual_mw"].astype(float).tolist(),
                valid_actuals["mw"].astype(float).tolist()
            ), 2)
            
        is_holiday, holiday_name = resolve_holiday(d, state)

        data.append({
            "date": str(d),
            "season": Season.get_season(d, state).replace("-", " ").title(),
            "weekday": pd.to_datetime(d).strftime("%A"),
            "is_weekend": bool(first_row["is_weekend"]),
            "is_holiday": is_holiday,
            "holiday_name": holiday_name,
            "energy_consumption_mu_per_day": day_energy,
            "average_load_mw": day_avg,
            "peak_load_mw": day_peak,
            "average_temperature": avg_temp,
            "max_temperature": max_temp,
            "min_temperature": min_temp,
            "mape_difference_percent": day_mape,
            "current_hour_mape": _calculate_current_hour_mape(group_df),
            "points": points,
        })
    return data

def build_term_ahead_forecast_response(state: Any, forecast_date: date) -> dict:
    try:
        res = generate_state_load_forecast(
            state, start_date=forecast_date, end_date=forecast_date, model_type=ModelType.XGBOOST
        )
        df = res["df"]
        
        first_row = df.iloc[0] if not df.empty else None
        
        points = []
        energy_mu = 0.0
        avg_mw = 0.0
        peak_mw = 0.0
        
        if not df.empty:
            df["ds"] = df["ds"].apply(make_ist)
                
            df["datetime"] = df["ds"].apply(lambda x: x.isoformat())
            for _, row in df.iterrows():
                points.append({
                    "datetime": row["datetime"],
                    "mw": _safe_round(row["mw"]),
                    "temperature": _safe_round(row["temperature_c"]),
                    "actual_mw": _safe_round(row.get("actual_mw")),
                })
            
            avg_mw = _safe_round(df["mw"].mean())
            peak_mw = _safe_round(df["mw"].max())
            mw_sum = df["mw"].sum()
            energy_mu = _safe_round(float(mw_sum) * res["block_minutes"] / 60.0 / 1000.0) if pd.notnull(mw_sum) else 0.0

        is_holiday, holiday_name = resolve_holiday(forecast_date, state)

        response = {
            "state": state.name,
            "state_code": state.code,
            "date": forecast_date.isoformat(),
            "forecast_type": res["forecast_type"],
            "block_minutes": res["block_minutes"],
            "season": Season.get_season(forecast_date, state).replace("-", " ").title(),
            "weekday": forecast_date.strftime("%A"),
            "is_weekend": bool(first_row["is_weekend"]) if first_row is not None else False,
            "is_holiday": is_holiday,
            "holiday_name": holiday_name,
            "energy_consumption_mu_per_day": energy_mu,
            "average_load_mw": avg_mw,
            "peak_load_mw": peak_mw,
            "mape_difference_percent": res["mape"] if res["mape"] is not None else None,
            "current_hour_mape": _calculate_current_hour_mape(df),
            "points": points,
        }

        if forecast_date < date.today():
            try:
                PredictionHistory.upsert_prediction(
                    state=state,
                    forecast_date=forecast_date,
                    prediction_json=response,
                    predicted_by="system",
                    model_version=res.get("model_version", "v1"),
                    model_config=None,
                )
            except Exception as err:
                logger.warning("Failed to upsert historical prediction for %s: %s", forecast_date, err)

        return response
    except Exception as e:
        logger.error(f"Error generating term-ahead forecast: {e}", exc_info=True)
        raise HttpError(500, str(e))

def build_short_horizon_forecast_response(
    state: Any, from_date: date, to_date: date, page: int = 1, page_size: int = 31
) -> dict:
    try:
        res = generate_state_load_forecast(
            state, start_date=from_date, end_date=to_date, model_type=ModelType.XGBOOST
        )
        df = res["df"]
        
        data = _group_df_by_day(df, res, state)
        energy_mu = 0.0
        avg_mw = 0.0
        peak_mw = 0.0
        days_count = (to_date - from_date).days + 1
        
        if not df.empty:
            avg_mw = _safe_round(df["mw"].mean())
            peak_mw = _safe_round(df["mw"].max())
            mw_sum = df["mw"].sum()
            energy_mu = _safe_round(float(mw_sum) * res["block_minutes"] / 60.0 / 1000.0) if pd.notnull(mw_sum) else 0.0
            
        total_days = len(data)
        page = max(1, page)
        page_size = max(1, page_size)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_data = data[start:end]

        # Persist each day's prediction
        for day_entry in data:
            day_date = date.fromisoformat(day_entry["date"])
            # Only persist historical dates
            if day_date < date.today():
                try:
                    PredictionHistory.upsert_prediction(
                        state=state,
                        forecast_date=day_date,
                        prediction_json=day_entry,
                        predicted_by="system",
                        model_version=res.get("model_version", "v1"),
                        model_config=None,
                    )
                except Exception as err:
                    logger.warning("Failed to upsert historical prediction for %s: %s", day_entry.get("date"), err)

        return {
            "state": state.name,
            "state_code": state.code,
            "horizon": "Short-Term",
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat(),
            "forecast_type": res["forecast_type"],
            "block_minutes": res["block_minutes"],
            "days_count": days_count,
            "energy_consumption_mu": energy_mu,
            "average_load_mw": avg_mw,
            "peak_load_mw": peak_mw,
            "count": total_days,
            "page": page,
            "page_size": page_size,
            "has_next": end < total_days,
            "has_previous": start > 0,
            "data": paginated_data,
        }
    except Exception as e:
        logger.error(f"Error generating short horizon forecast: {e}", exc_info=True)
        raise HttpError(500, str(e))

def build_long_horizon_forecast_response(
    state: Any, from_date: date, to_date: date, page: int = 1, page_size: int = 31
) -> dict:
    try:
        res = generate_state_load_forecast(
            state, start_date=from_date, end_date=to_date, model_type=ModelType.PROPHET
        )
        df = res["df"]
        
        data = _group_df_by_day(df, res, state)
        energy_mu = 0.0
        avg_mw = 0.0
        peak_mw = 0.0
        days_count = (to_date - from_date).days + 1
        
        if not df.empty:
            avg_mw = _safe_round(df["mw"].mean())
            peak_mw = _safe_round(df["mw"].max())
            mw_sum = df["mw"].sum()
            energy_mu = _safe_round(float(mw_sum) * res["block_minutes"] / 60.0 / 1000.0) if pd.notnull(mw_sum) else 0.0
            
        total_days = len(data)
        page = max(1, page)
        page_size = max(1, page_size)
        start = (page - 1) * page_size
        end = start + page_size
        paginated_data = data[start:end]

        # Persist each day's prediction
        for day_entry in data:
            day_date = date.fromisoformat(day_entry["date"])
            # Only persist historical dates
            if day_date < date.today():
                try:
                    PredictionHistory.upsert_prediction(
                        state=state,
                        forecast_date=day_date,
                        prediction_json=day_entry,
                        predicted_by="system",
                        model_version=res.get("model_version", "v1"),
                        model_config=None,
                    )
                except Exception as err:
                    logger.warning("Failed to upsert historical prediction for %s: %s", day_entry.get("date"), err)

        return {
            "state": state.name,
            "state_code": state.code,
            "horizon": "Long-Term",
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat(),
            "forecast_type": res["forecast_type"],
            "block_minutes": res["block_minutes"],
            "days_count": days_count,
            "energy_consumption_mu": energy_mu,
            "average_load_mw": avg_mw,
            "peak_load_mw": peak_mw,
            "count": total_days,
            "page": page,
            "page_size": page_size,
            "has_next": end < total_days,
            "has_previous": start > 0,
            "data": paginated_data,
        }
    except Exception as e:
        logger.error(f"Error generating long horizon forecast: {e}", exc_info=True)
        raise HttpError(500, str(e))

def build_actual_load_response(state: Any, target_date: date) -> dict:
    db_data = get_actual_load_data_for_date(state=state, date=target_date)
    
    points = []
    if db_data is not None and not db_data.empty:
        for _, row in db_data.iterrows():
            points.append({
                "datetime": make_ist(row["datetime"]).isoformat() if make_ist(row["datetime"]) else str(row["datetime"]),
                "mw": _safe_round(row["load_mw"]),
            })
            
    return {
        "state": state.code,
        "date": target_date.strftime("%Y-%m-%d"),
        "points": points,
    }
