from __future__ import annotations

from datetime import date, datetime

import pandas as pd
from django.db import DataError, IntegrityError
from ninja.errors import HttpError

from power.models import HistoricalData
from power.models.state import State
from core.utils.helper import make_ist, make_ist_naive, IST
from core.utils.logger import get_logger
from power.utils.timeblocks import (
    floor_datetime_to_block,
    get_state_block_minutes,
    interval_to_pandas_freq,
)


logger = get_logger(__name__)


def _load_dataframe_from_queryset(qs) -> pd.DataFrame:
    df = pd.DataFrame(list(qs))

    if df.empty:
        return pd.DataFrame(columns=["datetime", "load_mw"])

    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    df["datetime"] = df["datetime"].apply(make_ist)
    df["load_mw"] = pd.to_numeric(df["load_mw"], errors="coerce")
    df = df.dropna(subset=["datetime", "load_mw"]).sort_values("datetime").reset_index(drop=True)
    return df


def _resample_load_dataframe(
    df: pd.DataFrame,
    interval_minutes: int,
    fill_missing: bool = False,
) -> pd.DataFrame:
    if df.empty:
        return df

    resampled = (
        df.set_index("datetime")[["load_mw"]]
        .resample(interval_to_pandas_freq(interval_minutes))
        .mean()
    )

    if fill_missing:
        resampled["load_mw"] = resampled["load_mw"].interpolate(method="time").bfill().ffill()
    else:
        resampled = resampled.dropna(subset=["load_mw"])

    return resampled.reset_index()


def bulk_upsert_state_load(records, source: str, uploaded_by=None):
    if not records:
        logger.warning("No historical load records to upsert")
        return (0, 0)

    try:
        records_by_state = {}

        for record in records:
            state = record.state
            records_by_state.setdefault(state, [])
            record.datetime = make_ist(record.datetime)
            records_by_state[state].append(record)

        total_created = 0
        total_updated = 0

        for state, state_records in records_by_state.items():
            df = pd.DataFrame(
                [
                    {
                        "datetime": r.datetime,
                        "load_mw": r.load_mw,
                    }
                    for r in state_records
                ]
            )

            if df.empty:
                continue

            result = HistoricalData.bulk_upsert_from_dataframe(
                df=df,
                state=state,
                source=source,
                uploaded_by=uploaded_by,
            )
            total_created += result["created"]
            total_updated += result["updated"]

            logger.info(
                "State %s load upsert | created=%s updated=%s unchanged=%s",
                state.code,
                result["created"],
                result["updated"],
                result["unchanged"],
            )

        logger.info("Historical load upsert complete | created=%s updated=%s", total_created, total_updated)
        return (total_created, total_updated)

    except IntegrityError as exc:
        logger.error("Historical load integrity error: %s", exc, exc_info=True)

        if "unique constraint" in str(exc).lower():
            raise ValueError("Duplicate data detected. Each state can have only one record per timestamp.")
        if "foreign key" in str(exc).lower():
            raise ValueError("Invalid state reference.")
        raise ValueError(f"Database error: {exc}")

    except DataError as exc:
        logger.error("Historical load data error: %s", exc, exc_info=True)

        if "numeric" in str(exc).lower():
            raise ValueError("Invalid numeric values.")
        raise ValueError(f"Data format error: {exc}")

    except Exception as exc:
        logger.error("Unexpected load upsert error: %s", exc, exc_info=True)
        raise ValueError(f"Failed to save data: {exc}")


def delete_state_load_range(state: State, min_dt, max_dt):
    HistoricalData.objects.filter(
        state=state,
        datetime__gte=make_ist(min_dt),
        datetime__lte=make_ist(max_dt),
    ).delete()

def get_state_load_data_for_range(
    state: State,
    start_date,
    end_date,
    interval_minutes: int | None = None,
    fill_missing: bool = False,
) -> pd.DataFrame:
    try:
        if state is None:
            logger.error("State is None while fetching historical load range")
            return pd.DataFrame()

        qs = HistoricalData.get_for_range(
            state=state,
            start_date=start_date,
            end_date=end_date,
        ).values("datetime", "load_mw")

        if not qs.exists():
            logger.warning("No historical load data for %s between %s and %s", state.code, start_date, end_date)
            return pd.DataFrame()

        df = _load_dataframe_from_queryset(qs)

        target_interval = interval_minutes or get_state_block_minutes(state)
        df = _resample_load_dataframe(df, interval_minutes=target_interval, fill_missing=fill_missing)

        logger.info(
            "Fetched %s historical rows for %s between %s and %s at %s-minute blocks",
            len(df),
            state.code,
            start_date,
            end_date,
            target_interval,
        )
        return df

    except Exception as exc:
        logger.error("Error fetching historical load range: %s", exc, exc_info=True)
        return pd.DataFrame()


def get_state_load_data_for_same_date(
    state: State,
    target_date,
    interval_minutes: int | None = None,
    fill_missing: bool = True,
) -> pd.DataFrame:
    try:
        if state is None:
            logger.error("State is None while fetching same-date historical load")
            return pd.DataFrame()

        qs = HistoricalData.get_for_day_month(
            state=state,
            date=make_ist(target_date),
        ).values("datetime", "load_mw")

        if not qs.exists():
            logger.warning("No same-date historical load found for %s", state.code)
            return pd.DataFrame()

        df = _load_dataframe_from_queryset(qs)
        target_interval = interval_minutes or get_state_block_minutes(state)

        if not df.empty:
            df["datetime"] = pd.to_datetime(df["datetime"]).dt.floor(interval_to_pandas_freq(target_interval))
            df = (
                df.groupby("datetime", as_index=False)["load_mw"]
                .mean()
                .sort_values("datetime")
                .reset_index(drop=True)
            )

        logger.info(
            "Fetched %s same-date rows for %s at %s-minute blocks",
            len(df),
            state.code,
            target_interval,
        )
        return df

    except Exception as exc:
        logger.error("Error fetching same-date historical load: %s", exc, exc_info=True)
        return pd.DataFrame()


def upsert_state_load_single(
    state_code: str,
    load_mw,
    source: str = "",
    uploaded_by=None,
    dt: datetime | None = None,
):
    try:
        if not state_code:
            raise ValueError("State is required")

        if load_mw is None:
            raise ValueError("load_mw is required")

        if uploaded_by == "system":
            uploaded_by = None

        state = State.get_by_code(code=state_code.strip().upper())

        if not state:
            raise ValueError(f"State not found: {state_code}")

        block_minutes = get_state_block_minutes(state)
        target_dt = floor_datetime_to_block(dt or datetime.now(), block_minutes)

        result = HistoricalData.upsert_single(
            state=state,
            dt=target_dt,
            load_mw=float(load_mw),
            source=source,
            uploaded_by=uploaded_by,
        )

        logger.info(
            "%s historical load for %s at %s (%s-minute block)",
            "Created" if result["created"] else "Updated",
            state.code,
            result["datetime"],
            block_minutes,
        )
        return result

    except IntegrityError as exc:
        logger.error("Historical load single upsert integrity error: %s", exc, exc_info=True)
        raise ValueError("Duplicate or invalid state reference")

    except DataError as exc:
        logger.error("Historical load single upsert data error: %s", exc, exc_info=True)
        raise ValueError("Invalid numeric value")

    except Exception as exc:
        logger.error("Historical load single upsert failed: %s", exc, exc_info=True)
        raise ValueError(f"Failed to save data: {exc}")


def get_actual_load_data_for_range(
    state: State,
    start_date,
    end_date,
    interval_minutes: int | None = None,
) -> pd.DataFrame:
    try:
        if state is None:
            return pd.DataFrame()

        qs = HistoricalData.get_for_range(
            state=state,
            start_date=start_date,
            end_date=end_date,
        ).values("datetime", "load_mw")

        df = _load_dataframe_from_queryset(qs)

        if df.empty:
            return df

        if interval_minutes:
            df = _resample_load_dataframe(df, interval_minutes=interval_minutes, fill_missing=False)

        return df

    except Exception as exc:
        logger.exception(
            "Error fetching actual load range | state=%s | start=%s | end=%s",
            state.code if state else None,
            start_date,
            end_date,
        )
        raise HttpError(status_code=500, message=f"Failed to fetch actual load data: {exc}")


def get_actual_load_data_for_date(
    state: State,
    date: date,
    interval_minutes: int | None = None,
) -> pd.DataFrame:
    return get_actual_load_data_for_range(
        state=state,
        start_date=date,
        end_date=date,
        interval_minutes=interval_minutes,
    )
