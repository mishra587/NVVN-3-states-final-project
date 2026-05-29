from __future__ import annotations

from datetime import date, datetime, time
from typing import Iterable

import pandas as pd

from core.utils.helper import make_ist, make_ist_naive


SUPPORTED_BLOCK_MINUTES = (5, 15)


def normalize_block_minutes(value, default: int = 5) -> int:
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return default

    if minutes in SUPPORTED_BLOCK_MINUTES:
        return minutes

    return default


def interval_to_pandas_freq(minutes: int) -> str:
    return f"{normalize_block_minutes(minutes)}min"


def slots_per_day(minutes: int) -> int:
    block_minutes = normalize_block_minutes(minutes)
    return int((24 * 60) / block_minutes)


def build_slot_series(ds: pd.Series, minutes: int) -> pd.Series:
    block_minutes = normalize_block_minutes(minutes)
    return ((ds.dt.hour * 60 + ds.dt.minute) // block_minutes).astype("int16")


def floor_datetime_to_block(dt: datetime, minutes: int) -> datetime:
    block_minutes = normalize_block_minutes(minutes)
    aware_dt = make_ist(dt)

    if aware_dt is None:
        return None

    floored_minute = (aware_dt.minute // block_minutes) * block_minutes
    return aware_dt.replace(minute=floored_minute, second=0, microsecond=0)


from core.utils.helper import make_ist, to_ist_naive

def build_day_index(target_date: date, minutes: int) -> pd.DatetimeIndex:
    block_minutes = normalize_block_minutes(minutes)
    start = pd.Timestamp(make_ist(datetime.combine(target_date, time.min)))
    end = start + pd.Timedelta(days=1) - pd.Timedelta(minutes=block_minutes)
    return pd.date_range(start=start, end=end, freq=interval_to_pandas_freq(block_minutes))


def build_range_index(start_date: date, end_date: date, minutes: int) -> pd.DatetimeIndex:
    block_minutes = normalize_block_minutes(minutes)
    start = pd.Timestamp(make_ist(datetime.combine(start_date, time.min)))
    end = pd.Timestamp(make_ist(datetime.combine(end_date, time.min))) + pd.Timedelta(days=1) - pd.Timedelta(minutes=block_minutes)
    return pd.date_range(start=start, end=end, freq=interval_to_pandas_freq(block_minutes))


def infer_block_minutes_from_series(
    datetimes: Iterable,
    default: int = 5,
) -> int:
    try:
        ds = pd.Series(list(datetimes))
    except Exception:
        return default

    if ds.empty:
        return default

    ds = pd.to_datetime(ds, errors="coerce").dropna().sort_values()

    if len(ds) < 2:
        return default

    diffs = ds.diff().dropna()

    if diffs.empty:
        return default

    minutes = int(diffs.dt.total_seconds().mode().iloc[0] / 60)
    return normalize_block_minutes(minutes, default=default)


def get_state_block_minutes(state, default: int = 5) -> int:
    if hasattr(state, 'block_minutes') and state.block_minutes:
        return normalize_block_minutes(state.block_minutes, default=default)

    additional_info = getattr(state, "additional_info", {}) or {}

    configured = (
        additional_info.get("load_block_minutes")
        or additional_info.get("load_frequency_minutes")
        or additional_info.get("forecast_block_minutes")
    )
    block_minutes = normalize_block_minutes(configured, default=default)

    if configured:
        return block_minutes

    try:
        from power.models import HistoricalData

        sample = list(
            HistoricalData.objects.filter(state=state)
            .order_by("-datetime")
            .values_list("datetime", flat=True)[:64]
        )
        inferred = infer_block_minutes_from_series(sample, default=block_minutes)
        return inferred
    except Exception:
        return block_minutes


def to_block_naive_datetime(ds: pd.Series) -> pd.Series:
    series = pd.to_datetime(ds, errors="coerce")
    return to_ist_naive(series)
