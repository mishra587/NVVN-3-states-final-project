from __future__ import annotations

from datetime import date

from power.models.state import State
from power.utils.forecast import (
    build_long_horizon_forecast_response,
    build_short_horizon_forecast_response,
    build_term_ahead_forecast_response,
)


def build_term_ahead_forecast(state: State, forecast_date: date | str):
    return build_term_ahead_forecast_response(state=state, forecast_date=forecast_date)


def build_short_horizon_forecast(state: State, from_date: date | str, to_date: date | str):
    return build_short_horizon_forecast_response(
        state=state,
        from_date=from_date,
        to_date=to_date,
    )


def build_long_horizon_forecast(state: State, from_date: date | str, to_date: date | str):
    return build_long_horizon_forecast_response(
        state=state,
        from_date=from_date,
        to_date=to_date,
    )
