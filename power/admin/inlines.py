# power/admin/inlines.py

from django.contrib import admin
from power.models import ( 
    Holiday,
    Season,
    PredictionHistory,
    TrainingHistory,
    Weather,
    HistoricalData
)


class HolidayInline(admin.TabularInline):
    """Inline holidays in State admin"""
    model = Holiday
    extra = 0
    fields = ['date', 'name', 'holiday_type', 'is_recurring_yearly']
    show_change_link = True
    ordering = ['-date']
    verbose_name = "Holiday"
    verbose_name_plural = "Holidays"


class SeasonInline(admin.TabularInline):
    """Inline seasons in State admin"""
    model = Season
    extra = 0
    fields = ['season', 'start_month', 'end_month', 'climate_type', 'priority']
    show_change_link = True
    ordering = ['start_month']
    verbose_name = "Season"
    verbose_name_plural = "Seasons"


class PredictionInline(admin.TabularInline):
    """Inline predictions in State admin"""
    model = PredictionHistory
    extra = 0
    fields = ['date', 'average_load_mw', 'peak_load_mw', 'model_version', 'predicted_at']
    readonly_fields = ['predicted_at']
    show_change_link = True
    ordering = ['-date']
    max_num = 10
    verbose_name = "Prediction"
    verbose_name_plural = "Predictions"


class TrainingHistoryInline(admin.TabularInline):
    """Inline training history in State admin"""
    model = TrainingHistory
    extra = 0
    fields = ['model_algorithm', 'forecast_type', 'version', 'training_status', 'is_active', 'trained_at']
    readonly_fields = ['trained_at']
    show_change_link = True
    ordering = ['-trained_at']
    max_num = 10
    verbose_name = "Training History"
    verbose_name_plural = "Training History"


class WeatherInline(admin.TabularInline):
    """Inline weather in State admin"""
    model = Weather
    extra = 0
    fields = ['datetime', 'temperature_c', 'humidity_pct', 'rain_mm', 'source', 'is_forecast']
    readonly_fields = ['datetime']
    show_change_link = True
    ordering = ['-datetime']
    max_num = 10
    verbose_name = "Weather"
    verbose_name_plural = "Weather"


class HistoricalDataInline(admin.TabularInline):
    """Inline historical data in State admin"""
    model = HistoricalData
    extra = 0
    fields = ['datetime', 'load_mw', 'data_source']
    readonly_fields = ['datetime']
    show_change_link = True
    ordering = ['-datetime']
    max_num = 10
    verbose_name = "Historical Data"
    verbose_name_plural = "Historical Data"
