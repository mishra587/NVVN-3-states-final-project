from __future__ import annotations

from copy import deepcopy
from datetime import date

import pandas as pd
from ninja.errors import HttpError

from power.models.prediction_history import PredictionHistory
from power.models.state import State
from power.services.historical_data import get_actual_load_data_for_date
from power.utils.metrics import calculate_mape
from power.utils.timeblocks import get_state_block_minutes


def save_prediction_history(
    state: State,
    forecast_date: date,
    prediction_json: dict,
    predicted_by: str = "system",
    model_version: str = "v1",
    model_config=None,
):
    # Log entry before attempting to upsert prediction
    import logging
    logger = logging.getLogger('prediction_history')
    logger.info('Attempting upsert for state=%s date=%s', getattr(state, 'code', None), forecast_date)
    try:
        result = PredictionHistory.upsert_prediction(
            state=state,
            forecast_date=forecast_date,
            prediction_json=prediction_json,
            predicted_by=predicted_by,
            model_version=model_version,
            model_config=model_config,
        )
        logger.info('Upsert successful, result id=%s', getattr(result, 'id', None))
        return result
    except ValueError as exc:
        raise HttpError(status_code=400, message=str(exc))
    except Exception as exc:
        raise HttpError(status_code=500, message=f"Failed to save prediction: {exc}")


def _attach_actual_loads(state: State, prediction_date: date, prediction_json: dict) -> dict:
    response = deepcopy(prediction_json)
    
    from power.utils.forecast import resolve_holiday
    is_holiday, holiday_name = resolve_holiday(prediction_date, state)
    response["is_holiday"] = is_holiday
    response["holiday_name"] = holiday_name

    block_minutes = int(response.get("block_minutes") or get_state_block_minutes(state))
    response.setdefault("state", state.name)
    response.setdefault("state_code", state.code)
    response.setdefault("block_minutes", block_minutes)
    response.setdefault("forecast_type", f"{block_minutes}min")
    actual_df = get_actual_load_data_for_date(
        state=state,
        date=prediction_date,
        interval_minutes=block_minutes,
    )

    if actual_df is None or actual_df.empty:
        for point in response.get("points", []):
            point.setdefault("actual_mw", None)
        return response

    from core.utils.helper import make_ist_naive

    actual_lookup = {}
    for _, row in actual_df.iterrows():
        dt_naive = make_ist_naive(row["datetime"])
        actual_lookup[dt_naive] = float(row["load_mw"])

    actual = []
    predicted = []
    points_with_actuals = []

    for point in response.get("points", []):
        point_dt = make_ist_naive(point["datetime"])
        actual_val = actual_lookup.get(point_dt)
        point["actual_mw"] = actual_val

        if actual_val is not None:
            actual.append(actual_val)
            predicted.append(float(point["mw"]))
            points_with_actuals.append(point)

    if actual:
        response["mape_difference_percent"] = calculate_mape(actual, predicted)
        
        # Calculate current hour MAPE (last 1 hour of available actuals)
        from core.utils.helper import make_ist_naive
        last_dt = make_ist_naive(points_with_actuals[-1]["datetime"])
        one_hour_ago = last_dt - pd.Timedelta(hours=1)
        
        last_hour_points = [p for p in points_with_actuals if make_ist_naive(p["datetime"]) >= one_hour_ago]
        if last_hour_points:
            act_h = [float(p["actual_mw"]) for p in last_hour_points]
            pre_h = [float(p["mw"]) for p in last_hour_points]
            # Use fixed ISO strings or original datetime strings from the points
            # To be strictly 1 hour, we can use one_hour_ago and last_dt
            from core.utils.helper import make_ist
            response["current_hour_mape"] = {
                "mape": round(calculate_mape(act_h, pre_h), 2),
                "from_time": make_ist(one_hour_ago).isoformat(),
                "to_time": make_ist(last_dt).isoformat()
            }
        else:
            response["current_hour_mape"] = None
    else:
        response["current_hour_mape"] = None

    return response


def get_prediction_response(state: State, forecast_date: date):
    try:
        obj = (
            PredictionHistory.objects.select_related("state")
            .filter(state=state, date=forecast_date)
            .first()
        )

        if not obj or not obj.prediction_data:
            raise HttpError(status_code=404, message="Prediction not found")

        return _attach_actual_loads(state, forecast_date, obj.prediction_data)

    except HttpError:
        raise
    except Exception as exc:
        raise HttpError(status_code=500, message=f"Failed to fetch prediction: {exc}")


def get_predictions(
    state: State,
    forecast_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    page: int = 1,
    page_size: int = 10,
):
    try:
        qs = PredictionHistory.objects.select_related("state").filter(state=state)

        if forecast_date:
            qs = qs.filter(date=forecast_date)

        if from_date:
            qs = qs.filter(date__gte=from_date)

        if to_date:
            qs = qs.filter(date__lte=to_date)

        qs = qs.order_by("-date")

        total = qs.count()
        page = max(1, int(page or 1))
        page_size = min(100, max(1, int(page_size or 10)))

        start = (page - 1) * page_size
        end = start + page_size

        results = [
            _attach_actual_loads(obj.state, obj.date, obj.prediction_data)
            for obj in qs[start:end]
        ]

        return {
            "count": total,
            "page": page,
            "page_size": page_size,
            "has_next": end < total,
            "has_previous": start > 0,
            "results": results,
        }

    except HttpError:
        raise
    except Exception as exc:
        raise HttpError(status_code=500, message=f"Failed to fetch predictions: {exc}")
