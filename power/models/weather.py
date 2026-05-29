from django.db import models, transaction
from django.core.validators import MinValueValidator, MaxValueValidator
from .base import BaseModel
from .state import State







# Class-based choices for data source
class Source(models.TextChoices):
    OPEN_METEO = 'open_meteo', 'Open Meteo'
    NASA_POWER = 'nasa_power', 'NASA POWER'
    IMD = 'imd', 'Indian Meteorological Department'
    MANUAL = 'manual', 'Manual Entry'
    
# Class-based choices for weather condition
class Condition(models.TextChoices):
    CLEAR = 'clear', 'Clear Sky'
    PARTLY_CLOUDY = 'partly_cloudy', 'Partly Cloudy'
    CLOUDY = 'cloudy', 'Cloudy'
    LIGHT_RAIN = 'light_rain', 'Light Rain'
    RAINY = 'rainy', 'Rainy'
    HEAVY_RAIN = 'heavy_rain', 'Heavy Rain'
    THUNDERSTORM = 'thunderstorm', 'Thunderstorm'
    FOG = 'fog', 'Fog/Mist'
    HAIL = 'hail', 'Hail'
    





class Weather(BaseModel):
    """Weather data for load forecasting - Hourly only"""
    
    # ForeignKey to State
    state = models.ForeignKey(
        State,
        on_delete=models.CASCADE,
        db_index=True,
        related_name='weather_data',
        help_text="State for which weather data belongs"
    )
    
    # DateTime - Hourly data
    datetime = models.DateTimeField(
        db_index=True,
        help_text="Timestamp of weather reading (hourly)"
    )
    
    # Temperature
    temperature_c = models.FloatField(
        help_text="Temperature in Celsius"
    )
    
    # Humidity
    humidity_pct = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Relative humidity percentage"
    )
    
    # Rainfall
    rain_mm = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Rainfall in millimeters"
    )
    
    # Wind
    wind_speed_ms = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Wind speed in meters/second"
    )
    
    # Wind direction
    wind_direction = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(360)],
        help_text="Wind direction in degrees (0-360)"
    )
    
    # Pressure
    pressure_hpa = models.FloatField(
        null=True,
        blank=True,
        help_text="Atmospheric pressure in hPa"
    )
    
    # Cloud cover
    cloud_cover_pct = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Cloud cover percentage"
    )
    
    # Weather condition
    condition = models.CharField(
        max_length=20,
        choices=Condition.choices,
        null=True,
        blank=True,
        help_text="Weather condition description"
    )
    
    # Data source
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.OPEN_METEO,
        help_text="Source of weather data"
    )
    
    # Is this forecast or historical?
    is_forecast = models.BooleanField(
        default=False,
        help_text="Is this forecast data?"
    )
    
    class Meta:
        db_table = 'weather'
        ordering = ['-datetime', 'state']
        constraints = [
            models.UniqueConstraint(
                fields=["state", "datetime", "source"],
                name="unique_state_datetime_weather"  
            )
        ]
        indexes = [
            models.Index(fields=['state', 'datetime']),
            models.Index(fields=['datetime']),
            models.Index(fields=['state', 'is_forecast']),
        ]
        verbose_name = 'Weather Data'
        verbose_name_plural = 'Weather Data'
    
    def __str__(self):
        return f"{self.state.code} - {self.datetime.strftime('%Y-%m-%d %H:00')}"
    
    @property
    def date(self):
        """Get date part"""
        return self.datetime.date()
    
    @property
    def hour(self):
        """Get hour part"""
        return self.datetime.hour
    
    @property
    def is_extreme(self):
        """Check if weather is extreme"""
        if self.temperature_c and self.temperature_c > 45:
            return True
        if self.temperature_c and self.temperature_c < 5:
            return True
        if self.wind_speed_ms and self.wind_speed_ms > 20:
            return True
        if self.rain_mm and self.rain_mm > 50:
            return True
        return False
    
    @classmethod
    def get_for_date(cls, state_code, date):
        """Get hourly weather for a specific date"""
        return cls.objects.filter(
            state__code=state_code,
            datetime__date=date
        ).order_by('datetime')
    
    @classmethod
    def get_for_range(cls, state_code, start_date, end_date):
        """Get hourly weather for date range"""
        return cls.objects.filter(
            state__code=state_code,
            datetime__date__gte=start_date,
            datetime__date__lte=end_date
        ).order_by('datetime')
    
    @classmethod
    def get_latest(cls, state_code):
        """Get latest weather data for state"""
        return cls.objects.filter(
            state__code=state_code,
            is_forecast=False
        ).order_by('-datetime').first()
    
    @classmethod
    def get_daily_summary(cls, state_code, date):
        """Get daily weather summary"""
        from django.db.models import Avg, Max, Min
        
        return cls.objects.filter(
            state__code=state_code,
            datetime__date=date
        ).aggregate(
            avg_temp=Avg('temperature_c'),
            max_temp=Max('temperature_c'),
            min_temp=Min('temperature_c'),
            total_rain=models.Sum('rain_mm'),
            avg_humidity=Avg('humidity_pct'),
            max_wind=Max('wind_speed_ms')
        )
    
    @classmethod
    def bulk_create_weather_hourly(cls, state, data_list, source=Source.OPEN_METEO, chunk_size=500):
        if not data_list:
            return {'created': 0, 'updated': 0, 'skipped': 0, 'total': 0}
        
        # Get datetime range
        datetimes = [item['datetime'] for item in data_list]
        min_dt = min(datetimes)
        max_dt = max(datetimes)
        
        # Fetch existing records in this range
        existing_qs = cls.objects.filter(
            state=state,
            datetime__gte=min_dt,
            datetime__lte=max_dt
        )
        
        # Create lookup dictionary
        existing_dict = {}
        for record in existing_qs:
            existing_dict[record.datetime] = record
        
        # Prepare operations
        to_create = []
        to_update = []
        unchanged_count = 0
        changes_log = []
        
        fields_to_check = [
            'temperature_c', 'humidity_pct', 'rain_mm', 'wind_speed_ms',
            'wind_direction', 'pressure_hpa', 'cloud_cover_pct', 'condition'
        ]
        
        for item in data_list:
            dt = item['datetime']
            
            if dt in existing_dict:
                # Record exists - check for changes
                existing = existing_dict[dt]
                changed_fields = {}
                
                for field in fields_to_check:
                    if field in item:
                        old_value = getattr(existing, field)
                        new_value = item[field]
                        
                        if old_value != new_value:
                            changed_fields[field] = {
                                'old': old_value,
                                'new': new_value
                            }
                            setattr(existing, field, new_value)
                
                if changed_fields:
                    existing.source = source
                    existing.is_forecast = item.get('is_forecast', existing.is_forecast)
                    to_update.append(existing)
                    changes_log.append({
                        'datetime': dt,
                        'changed_fields': changed_fields
                    })
                else:
                    unchanged_count += 1
            else:
                # New record
                to_create.append(cls(
                    state=state,
                    datetime=dt,
                    temperature_c=item['temperature_c'],
                    humidity_pct=item.get('humidity_pct'),
                    rain_mm=item.get('rain_mm'),
                    wind_speed_ms=item.get('wind_speed_ms'),
                    wind_direction=item.get('wind_direction'),
                    pressure_hpa=item.get('pressure_hpa'),
                    cloud_cover_pct=item.get('cloud_cover_pct'),
                    condition=item.get('condition'),
                    source=source,
                    is_forecast=item.get('is_forecast', False)
                ))
        
        # Perform bulk operations
        created_count = 0
        updated_count = 0
        
        with transaction.atomic():
            if to_create:
                # Create in chunks
                for i in range(0, len(to_create), chunk_size):
                    chunk = to_create[i:i + chunk_size]
                    created_objs = cls.objects.bulk_create(chunk, ignore_conflicts=True)
                    created_count += len(created_objs)
            
            if to_update:
                # Update in chunks
                for i in range(0, len(to_update), chunk_size):
                    chunk = to_update[i:i + chunk_size]
                    cls.objects.bulk_update(
                        chunk,
                        fields_to_check + ['source', 'is_forecast'],
                        batch_size=chunk_size
                    )
                    updated_count += len(chunk)
        
        result = {
            'created': created_count,
            'updated': updated_count,
            'skipped': unchanged_count,
            'total': len(data_list),
            'state_code': state.code
        }
        
        return result
