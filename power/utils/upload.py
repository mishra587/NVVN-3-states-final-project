import os

import pandas as pd
from django.core.exceptions import ValidationError

from power.models import HistoricalData
from power.services.historical_data import bulk_upsert_state_load
from power.services.holiday import bulk_inseart_holidays
from power.services.leap_year import bulk_create_leap_years
from power.services.season import bulk_insert_seasons
from power.services.state import get_state
from core.utils.helper import make_ist
from core.utils.logger import get_logger
from power.utils.weather import ensure_weather_data


logger = get_logger(__name__)


def _fetch_weather_on_upload() -> bool:
    return os.getenv("FETCH_WEATHER_ON_UPLOAD", "true").lower() in {"1", "true", "yes", "on"}


def _resolve_state_for_column(column_name: str):
    normalized = str(column_name).strip()

    return (
        get_state(state_code=normalized.upper())
        or get_state(merit_code=normalized.upper())
        or get_state(state_name=normalized)
    )


def _ensure_metadata_for_state(state, start_date, end_date):
    years = list(range(start_date.year, end_date.year + 1))

    if years:
        bulk_create_leap_years(start_year=min(years), end_year=max(years))
        bulk_insert_seasons(start_year=min(years), end_year=max(years), state=state)
        bulk_inseart_holidays(start_year=min(years), end_year=max(years), state=state)

    if not _fetch_weather_on_upload():
        logger.info("Weather fetch on upload disabled for %s", state.code)
        return

    weather_df = ensure_weather_data(
        state=state,
        start_date=start_date,
        end_date=end_date,
    )

    if weather_df.empty:
        logger.warning("Could not ensure weather data for %s", state.code)


def save_state_load_from_csv(df, source="Excel Upload", uploaded_by=None):
    if "DateTime" not in df.columns:
        raise ValidationError("Missing required column: DateTime")

    # Fix issue where pandas parses "IST" as Israel Standard Time (UTC+02:00)
    # by stripping the string "IST" or "ist" before parsing.
    if df["DateTime"].dtype == "O":
        df["DateTime"] = df["DateTime"].astype(str).str.replace("IST", "", case=False).str.strip()

    df["DateTime"] = pd.to_datetime(df["DateTime"], dayfirst=True, errors="coerce")
    df["DateTime"] = df["DateTime"].apply(make_ist)
    df = df.dropna(subset=["DateTime"]).drop_duplicates(subset=["DateTime"], keep="last")

    if df.empty:
        raise ValidationError("No valid datetime rows found")

    state_columns = [col for col in df.columns if col != "DateTime"]
    resolved_states = {
        column: _resolve_state_for_column(column)
        for column in state_columns
    }
    resolved_states = {
        column: state
        for column, state in resolved_states.items()
        if state is not None
    }

    if not resolved_states:
        raise ValidationError("No valid state columns found in uploaded file")

    total_records = 0
    processed_states = []

    for column, state in resolved_states.items():
        state_df = df[["DateTime", column]].copy()
        state_df[column] = pd.to_numeric(state_df[column], errors="coerce")
        state_df = state_df.dropna(subset=[column])

        if state_df.empty:
            continue

        records = []
        for _, row in state_df.iterrows():
            dt = make_ist(row["DateTime"])
            if dt is None:
                continue

            records.append(
                HistoricalData(
                    state=state,
                    datetime=dt,
                    load_mw=float(row[column]),
                )
            )

        if not records:
            continue

        logger.info("Processing state %s from column %s with %s records", state.code, column, len(records))
        bulk_upsert_state_load(records, source=source, uploaded_by=uploaded_by)
        total_records += len(records)
        processed_states.append(state)
        logger.info("Completed state %s. Total so far: %s", state.code, total_records)

    if total_records == 0:
        raise ValidationError("No valid historical data found")

    start_date = df["DateTime"].min().date()
    end_date = df["DateTime"].max().date()

    for state in processed_states:
        try:
            _ensure_metadata_for_state(state, start_date, end_date)
        except Exception as exc:
            logger.error("State metadata preparation failed for %s: %s", state.code, exc)

    return total_records
def save_power_data_from_xlsx(file, uploaded_by=None) -> int:
    filename = file.name.lower()

    if filename.endswith(".csv"):
        df = pd.read_csv(file)
    elif filename.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file)
    else:
        raise ValidationError("Unsupported file type. Please upload a CSV or Excel file (.xlsx, .xls).")

    if df.empty:
        raise ValidationError("Uploaded file is empty")

    return save_state_load_from_csv(df, uploaded_by=uploaded_by)
