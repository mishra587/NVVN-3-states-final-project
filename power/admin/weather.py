from django.contrib import admin
from django.utils.html import format_html
from power.models import Weather
from core.utils.helper import make_ist  




@admin.register(Weather)
class WeatherAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'state_code',
        'datetime_display',
        'temperature_display',
        'humidity_display',
        'rain_display',
        'wind_display',
        'condition_display',
        'source_display',
        'forecast_badge'
    ]

    list_filter = [
        'source',
        'condition',
        'is_forecast',
        'state',
        ('datetime', admin.DateFieldListFilter),
    ]

    search_fields = [
        'state__code',
        'state__name',
        'source',
        'condition'
    ]

    date_hierarchy = 'datetime'

    ordering = ['-datetime', 'state']

    list_per_page = 50

    fieldsets = (
        ('Basic Information', {
            'fields': ('state', 'datetime', 'source', 'is_forecast'),
            'classes': ('wide',)
        }),
        ('Temperature', {
            'fields': ('temperature_c',),
            'classes': ('wide',),
        }),
        ('Precipitation', {
            'fields': ('rain_mm',),
            'classes': ('wide',),
        }),
        ('Wind', {
            'fields': ('wind_speed_ms', 'wind_direction'),
            'classes': ('wide',),
        }),
        ('Atmospheric', {
            'fields': ('pressure_hpa', 'humidity_pct', 'cloud_cover_pct'),
            'classes': ('collapse',),
        }),
        ('Condition', {
            'fields': ('condition',),
            'classes': ('wide',),
        }),
    )

    readonly_fields = ['created_at', 'updated_at']

    # ------------------------
    # Custom Display Methods
    # ------------------------

    def state_code(self, obj):
        return obj.state.code
    state_code.short_description = 'State'
    state_code.admin_order_field = 'state__code'

    def datetime_display(self, obj):
        """Show datetime in IST"""
        if obj.datetime:
            ist_dt = make_ist(obj.datetime)
            return ist_dt.strftime('%d %b %Y %H:00') + ' IST'
        return "-"
    datetime_display.short_description = 'Datetime'
    datetime_display.admin_order_field = 'datetime'

    def temperature_display(self, obj):
        if obj.temperature_c:
            color = 'red' if obj.temperature_c > 35 else 'orange' if obj.temperature_c > 25 else 'green'
            temp_str = f"{obj.temperature_c:.1f}°C"
            return format_html('<span style="color: {};">{}</span>', color, temp_str)
        return '-'
    temperature_display.short_description = 'Temp'

    def humidity_display(self, obj):
        if obj.humidity_pct:
            return f"{obj.humidity_pct:.0f}%"
        return '-'
    humidity_display.short_description = 'Humidity'

    def rain_display(self, obj):
        if obj.rain_mm:
            if obj.rain_mm > 10:
                rain_str = f"{obj.rain_mm:.1f} mm"
                return format_html('<span style="color: blue;">{}</span>', rain_str)
            return f"{obj.rain_mm:.1f} mm"
        return '-'
    rain_display.short_description = 'Rain'

    def wind_display(self, obj):
        if obj.wind_speed_ms:
            return f"{obj.wind_speed_ms:.1f} m/s"
        return '-'
    wind_display.short_description = 'Wind'

    def condition_display(self, obj):
        if obj.condition:
            return obj.get_condition_display()
        return '-'
    condition_display.short_description = 'Condition'
    condition_display.admin_order_field = 'condition'

    def source_display(self, obj):
        return obj.get_source_display()
    source_display.short_description = 'Source'
    source_display.admin_order_field = 'source'

    def forecast_badge(self, obj):
        return "Forecast" if obj.is_forecast else "Historical"
    forecast_badge.short_description = 'Type'
    forecast_badge.admin_order_field = 'is_forecast'

    # ------------------------
    # Actions
    # ------------------------

    actions = [
        'mark_as_historical',
        'mark_as_forecast',
        'export_weather',
        'show_statistics'
    ]

    def mark_as_historical(self, request, queryset):
        updated = queryset.update(is_forecast=False)
        self.message_user(request, f'{updated} records marked as historical.')
    mark_as_historical.short_description = "Mark as historical data"

    def mark_as_forecast(self, request, queryset):
        updated = queryset.update(is_forecast=True)
        self.message_user(request, f'{updated} records marked as forecast.')
    mark_as_forecast.short_description = "Mark as forecast data"

    def export_weather(self, request, queryset):
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="weather_data.csv"'

        writer = csv.writer(response)

        writer.writerow([
            'State', 'Datetime', 'Temperature (°C)', 'Humidity (%)',
            'Rain (mm)', 'Wind Speed (m/s)', 'Wind Direction',
            'Pressure (hPa)', 'Cloud Cover (%)', 'Condition', 'Source', 'Type'
        ])

        for obj in queryset:

            ist_dt = make_ist(obj.datetime) if obj.datetime else None

            writer.writerow([
                obj.state.code,
                ist_dt.strftime('%Y-%m-%d %H:%M') + ' IST' if ist_dt else '',
                f"{obj.temperature_c:.1f}" if obj.temperature_c else '',
                f"{obj.humidity_pct:.0f}" if obj.humidity_pct else '',
                f"{obj.rain_mm:.1f}" if obj.rain_mm else '',
                f"{obj.wind_speed_ms:.1f}" if obj.wind_speed_ms else '',
                obj.wind_direction or '',
                obj.pressure_hpa or '',
                obj.cloud_cover_pct or '',
                obj.get_condition_display() if obj.condition else '',
                obj.get_source_display(),
                'Forecast' if obj.is_forecast else 'Historical'
            ])

        return response
    export_weather.short_description = "Export selected to CSV"
