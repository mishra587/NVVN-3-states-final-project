from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from .base import BaseModel
from .state import State
from django.utils import timezone

# Class-based choices for season names
class SeasonName(models.TextChoices):
    WINTER = 'winter', 'Winter'
    SUMMER = 'summer', 'Summer'
    MONSOON = 'monsoon', 'Monsoon'
    POST_MONSOON = 'post-monsoon', 'Post Monsoon'
    SPRING = 'spring', 'Spring'
    AUTUMN = 'autumn', 'Autumn'

# Class-based choices for climate types
class ClimateType(models.TextChoices):
    TROPICAL = 'tropical', 'Tropical'
    ARID = 'arid', 'Arid'
    SEMI_ARID = 'semi_arid', 'Semi-Arid'
    HUMID = 'humid', 'Humid'
    MOUNTAIN = 'mountain', 'Mountain'
    COASTAL = 'coastal', 'Coastal'

# Class-based choices for rainfall intensity
class RainfallIntensity(models.TextChoices):
    VERY_HIGH = 'very_high', 'Very High (>2000mm)'
    HIGH = 'high', 'High (1000-2000mm)'
    MODERATE = 'moderate', 'Moderate (500-1000mm)'
    LOW = 'low', 'Low (100-500mm)'
    VERY_LOW = 'very_low', 'Very Low (<100mm)'


class Season(BaseModel):
    """Season definitions per state/region"""
    
    state = models.ForeignKey(
        'State',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_index=True,
        related_name='seasons',
        help_text="State for state-specific seasons (null = global)"
    )
    
    season = models.CharField(
        max_length=20,
        choices=SeasonName.choices,
        db_index=True,
        help_text="Name of the season"
    )
    
    climate_type = models.CharField(
        max_length=20,
        choices=ClimateType.choices,
        default=ClimateType.TROPICAL,
        help_text="Type of climate"
    )
    
    rainfall_intensity = models.CharField(
        max_length=20,
        choices=RainfallIntensity.choices,
        null=True,
        blank=True,
        help_text="Typical rainfall intensity"
    )
    
    start_month = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text="Starting month (1-12)"
    )
    
    end_month = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text="Ending month (1-12)"
    )
    
    min_temp = models.FloatField(
        null=True,
        blank=True,
        help_text="Minimum temperature in °C"
    )
    
    max_temp = models.FloatField(
        null=True,
        blank=True,
        help_text="Maximum temperature in °C"
    )
    
    description = models.TextField(
        blank=True,
        help_text="Additional notes about this season"
    )
    
    typical_temp_range = models.CharField(
        max_length=50,
        blank=True,
        help_text="e.g., 25-35°C"
    )
    
    typical_rainfall = models.CharField(
        max_length=50,
        blank=True,
        help_text="e.g., High, Low, 500mm"
    )
    
    festivals = models.JSONField(
        default=list,
        blank=True,
        help_text="List of festivals in this season"
    )
    
    agricultural_significance = models.TextField(
        blank=True,
        help_text="Agricultural importance"
    )
    
    is_peak_tourism = models.BooleanField(
        default=False,
        help_text="Is this peak tourism season?"
    )
    
    priority = models.IntegerField(
        default=0,
        help_text="Priority order (lower = more important)"
    )
    
    class Meta:
        db_table = 'season'
        ordering = ['state', 'start_month', 'priority']
        constraints = [
            models.UniqueConstraint(
                fields=['state', 'season'],
                name='unique_state_season'
            )
        ]
        indexes = [
            models.Index(fields=['state', 'season']),
            models.Index(fields=['start_month', 'end_month']),
            models.Index(fields=['climate_type']),
        ]
        verbose_name = 'Season'
        verbose_name_plural = 'Seasons'
    
    def __str__(self):
        if self.state:
            return f"{self.state.code} - {self.get_season_display()} ({self.start_month}-{self.end_month})"
        return f"GLOBAL - {self.get_season_display()} ({self.start_month}-{self.end_month})"
    
    def clean(self):
        """Validation in clean method"""
        from django.core.exceptions import ValidationError
        
        if self.start_month and self.end_month:
            if not (1 <= self.start_month <= 12):
                raise ValidationError({'start_month': 'Start month must be between 1 and 12'})
            if not (1 <= self.end_month <= 12):
                raise ValidationError({'end_month': 'End month must be between 1 and 12'})
    
    @property
    def region(self):
        return self.state.region if self.state else None
    
    @property
    def region_display(self):
        if self.state:
            return self.state.get_region_display()
        return "Global"
    
    @property
    def duration_months(self):
        if self.start_month <= self.end_month:
            return self.end_month - self.start_month + 1
        else:
            return (12 - self.start_month + 1) + self.end_month
    
    @property
    def temp_range_str(self):
        if self.min_temp and self.max_temp:
            return f"{self.min_temp}°C - {self.max_temp}°C"
        return self.typical_temp_range or "N/A"
    
    def contains_month(self, month):
        if self.start_month <= self.end_month:
            return self.start_month <= month <= self.end_month
        else:
            return month >= self.start_month or month <= self.end_month
    
    def contains_date(self, date):
        return self.contains_month(date.month)
    
    def get_months(self):
        months = []
        if self.start_month <= self.end_month:
            months = list(range(self.start_month, self.end_month + 1))
        else:
            months = list(range(self.start_month, 13)) + list(range(1, self.end_month + 1))
        return months
    
    @classmethod
    def get_season(cls, date, state=None):
        month = date.month
        
        # Build query based on state
        if state:
            seasons = cls.objects.filter(
                models.Q(state=state) | 
                models.Q(state__isnull=True)
            ).order_by('state', 'priority')
        else:
            seasons = cls.objects.filter(state__isnull=True).order_by('priority')
        
        # Check defined seasons
        for season in seasons:
            if season.contains_month(month):
                return season.season
        
        # Fallback to default seasons
        if month in [12, 1, 2]:
            return SeasonName.WINTER
        elif month in [3, 4, 5]:
            return SeasonName.SUMMER
        elif month in [6, 7, 8, 9]:
            return SeasonName.MONSOON
        else:
            return SeasonName.POST_MONSOON
    
    @classmethod
    def get_season_object(cls, date, state=None):
        season_name = cls.get_season(date, state)
        
        # Build query
        query = models.Q(season=season_name)
        if state:
            query &= models.Q(state=state) | models.Q(state__isnull=True)
        else:
            query &= models.Q(state__isnull=True)
        
        return cls.objects.filter(query).order_by('state').first()
    
    @classmethod
    def get_by_state(cls, state):
        if state:
            return cls.objects.filter(
                models.Q(state=state) | 
                models.Q(state__isnull=True)
            ).order_by('start_month')
        return cls.objects.filter(state__isnull=True).order_by('start_month')
    
    @classmethod
    def get_by_region(cls, region):
        # Get states in region
        if isinstance(region, str):
            states = State.objects.filter(region=region, status='active')
        else:
            states = State.objects.filter(region=region, status='active')
        
        return cls.objects.filter(
            models.Q(state__in=states) | 
            models.Q(state__isnull=True)
        ).order_by('state', 'start_month')
    
    @classmethod
    def get_current_season(cls, state=None):
        from django.utils import timezone
        return cls.get_season(timezone.now().date(), state)
    
    @classmethod
    def get_current_season_object(cls, state=None):
        return cls.get_season_object(timezone.now().date(), state)
    
    @classmethod
    def get_upcoming_season(cls, state=None):
        current_month = timezone.now().month
        
        seasons = cls.get_by_state(state)
        
        # Find next season
        for season in seasons:
            if season.start_month > current_month:
                return season
        
        # If no next season, return first season (wrap around)
        return seasons.first()
    
    @classmethod
    def get_season_for_month(cls, month, state=None):
        if state:
            seasons = cls.objects.filter(
                models.Q(state=state) | 
                models.Q(state__isnull=True)
            ).order_by('state', 'priority')
        else:
            seasons = cls.objects.filter(state__isnull=True).order_by('priority')
        
        for season in seasons:
            if season.contains_month(month):
                return season
        
        return None
    
    @classmethod
    def bulk_create_seasons(cls, start_year, end_year, state=None, season_definitions=[]):
        """Bulk create season records for a range of years"""
        
        # Prepare objects for bulk create
        seasons_to_create = []
        years_range = range(start_year, end_year + 1)
        
        for year in years_range:
            for season_data in season_definitions:
                # Check if already exists
                if not cls.objects.filter(
                    state=state,
                    season=season_data['season']
                ).exists():
                    seasons_to_create.append(cls(
                        state=state,
                        season=season_data['season'],
                        start_month=season_data['start_month'],
                        end_month=season_data['end_month'],
                        min_temp=season_data.get('min_temp'),
                        max_temp=season_data.get('max_temp'),
                        climate_type=season_data.get('climate_type', ClimateType.TROPICAL),
                        rainfall_intensity=season_data.get('rainfall_intensity'),
                        description=season_data.get('description', ''),
                        priority=season_data.get('priority', 0),
                        is_peak_tourism=season_data.get('is_peak_tourism', False),
                    ))
        
        # Bulk create
        created_count = 0
        if seasons_to_create:
            created_objs = cls.objects.bulk_create(seasons_to_create, ignore_conflicts=True)
            created_count = len(created_objs)
        
        result = {
            'created': created_count,
            'total': len(years_range) * len(season_definitions),
            'start_year': start_year,
            'end_year': end_year,
            'state_code': state.code if state else 'GLOBAL',
            'seasons_per_year': len(season_definitions)
        }
        
        return result
