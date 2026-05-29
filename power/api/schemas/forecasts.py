from core.schemas.base import *
from pydantic import field_validator, model_validator
from core.utils.validators import validate_date_range
from power.utils.validators import validate_state_code

class ForecastDateQuery(Schema):
    forecast_date: date = Field(
        default_factory=date.today,
        description="Target date for the forecast in YYYY-MM-DD format. Default is tomorrow.",
        example=date.today(),
    )

class ForecastDateRangeQuery(Schema):
    from_date: Optional[date] = Field(None, description="Start date for the custom range (YYYY-MM-DD).")
    to_date: Optional[date] = Field(None, description="End date for the custom range (YYYY-MM-DD).")

    @model_validator(mode='after')
    def check_dates(self):
        validate_date_range(self.from_date, self.to_date)
        return self

class SavedForecastQuery(PaginationQuery):
    forecast_date: Optional[date] = Field(None, description="Search for a specific forecast date (YYYY-MM-DD).")
    from_date: Optional[date] = Field(None, description="Filter history starting from this date.")
    to_date: Optional[date] = Field(None, description="Filter history up to this date.")

    @model_validator(mode='after')
    def check_dates(self):
        validate_date_range(self.from_date, self.to_date)
        return self

class ForecastPointOut(Schema):
    datetime: str = Field(..., description="Timestamp in ISO 8601 format (with timezone).")
    mw: float = Field(..., description="Predicted load in MegaWatts (MW).")
    temperature: float = Field(..., description="Predicted/Actual temperature in Celsius.")
    actual_mw: Optional[float] = Field(None, description="Actual load in MW, if available for this timestamp.")

class CurrentHourMapeOut(Schema):
    pass

class ForecastTimelineOut(Schema):
    state: str = Field(..., description="Name of the state.")
    state_code: str = Field(..., description="ISO-style state code (e.g., DL, MH).")
    date: str = Field(..., description="Forecast date.")
    forecast_type: str = Field(..., description="Resolution of forecast (e.g., 5min, 15min).")
    block_minutes: int = Field(..., description="Duration of each time block in minutes.")
    season: str = Field(..., description="Season.")
    weekday: str = Field(..., description="Weekday.")
    is_weekend: bool = Field(..., description="Weekend flag.")
    is_holiday: bool = Field(..., description="Holiday flag.")
    holiday_name: Optional[str] = Field(None, description="Name of the holiday, if applicable.")
    energy_consumption_mu_per_day: float = Field(..., description="Daily energy consumption (MU).")
    average_load_mw: float = Field(..., description="Daily average load (MW).")
    peak_load_mw: float = Field(..., description="Daily peak load (MW).")
    mape_difference_percent: Optional[float] = Field(None, description="Daily MAPE percentage.")
    current_hour_mape: Optional[CurrentHourMapeOut] = Field(None, description="Current hour MAPE metrics.")
    points: List[ForecastPointOut] = Field(..., description="Granular time-series data.")

class SavedForecastOut(Schema):
    state: str = Field(..., description="State name.")
    state_code: str = Field(..., description="State code.")
    date: Optional[str] = Field(None, description="Forecast date.")
    forecast_type: str = Field(..., description="Forecast resolution.")
    block_minutes: int = Field(..., description="Block duration.")
    season: Optional[str] = Field(None, description="Season.")
    weekday: Optional[str] = Field(None, description="Weekday.")
    is_weekend: Optional[bool] = Field(None, description="Weekend flag.")
    is_holiday: Optional[bool] = Field(None, description="Holiday flag.")
    holiday_name: Optional[str] = Field(None, description="Name of the holiday, if applicable.")
    energy_consumption_mu_per_day: Optional[float] = Field(None, description="Daily energy consumption (MU).")
    average_load_mw: float = Field(..., description="Daily average load (MW).")
    peak_load_mw: float = Field(..., description="Daily peak load (MW).")
    mape_difference_percent: Optional[float] = Field(None, description="Calculated MAPE for history.")
    current_hour_mape: Optional[CurrentHourMapeOut] = Field(None, description="Hourly MAPE at the time of archival.")
    points: List[ForecastPointOut] = Field(..., description="Historical data points.")

class SavedForecastListOut(PaginatedResponse[SavedForecastOut]):
    pass

class DailyForecastSummaryOut(Schema):
    date: Optional[str] = Field(None, description="Forecast date.")
    season: Optional[str] = Field(None, description="Season.")
    weekday: Optional[str] = Field(None, description="Weekday.")
    is_weekend: Optional[bool] = Field(None, description="Weekend flag.")
    is_holiday: Optional[bool] = Field(None, description="Holiday flag.")
    holiday_name: Optional[str] = Field(None, description="Name of the holiday, if applicable.")
    energy_consumption_mu_per_day: Optional[float] = Field(None, description="Daily energy consumption (MU).")
    average_load_mw: Optional[float] = Field(None, description="Daily average load (MW).")
    peak_load_mw: Optional[float] = Field(None, description="Daily peak load (MW).")
    average_temperature: Optional[float] = Field(None, description="Daily average temperature (Celsius).")
    max_temperature: Optional[float] = Field(None, description="Daily max temperature (Celsius).")
    min_temperature: Optional[float] = Field(None, description="Daily min temperature (Celsius).")

class ActualLoadPointOut(Schema):
    datetime: str = Field(..., description="Timestamp of the actual load.")
    mw: float = Field(..., description="Recorded load in MW.")

class ActualLoadTimelineOut(Schema):
    state: str = Field(..., description="State code.")
    date: str = Field(..., description="Date of record.")
    points: List[ActualLoadPointOut] = Field(..., description="List of actual load readings.")

class ForecastRangeOut(Schema):
    state: str = Field(..., description="State name.")
    state_code: str = Field(..., description="State code.")
    horizon: str = Field(..., description="Forecast horizon (Short-Term/Long-Term).")
    from_date: str = Field(..., description="Start date of the range.")
    to_date: str = Field(..., description="End date of the range.")
    forecast_type: str = Field(..., description="Forecast resolution.")
    block_minutes: int = Field(..., description="Minutes per block.")
    days_count: int = Field(..., description="Total number of days in the range.")
    energy_consumption_mu: float = Field(..., description="Total energy consumption for the entire range (MU).")
    average_load_mw: float = Field(..., description="Average load across the entire range (MW).")
    peak_load_mw: float = Field(..., description="Peak load observed in the range.")
    count: Optional[int] = Field(None, description="Total number of daily records available.")
    page: Optional[int] = Field(None, description="Current page number.")
    page_size: Optional[int] = Field(None, description="Number of days per page.")
    has_next: Optional[bool] = Field(None, description="True if next page exists.")
    has_previous: Optional[bool] = Field(None, description="True if previous page exists.")
    data: List[DailyForecastSummaryOut] = Field(..., description="Paginated list of daily forecast summaries.")

class UploadHistoricalLoadResponse(Schema):
    status: str = Field(..., description="Upload processing status.", example="success")
    rows_inserted: int = Field(..., description="Number of historical load rows inserted into storage.", example=1440)
