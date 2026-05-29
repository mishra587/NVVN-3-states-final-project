from django.db import models
from .base import BaseModel







# Class-based choices for region
class Region(models.TextChoices):
    NR = 'NR', 'Northern Region'
    WR = 'WR', 'Western Region'
    SR = 'SR', 'Southern Region'
    ER = 'ER', 'Eastern Region'
    NER = 'NER', 'North-Eastern Region'
    
# Class-based choices for state zone
class Zone(models.TextChoices):
    NORTH = 'north', 'North Zone'
    SOUTH = 'south', 'South Zone'
    EAST = 'east', 'East Zone'
    WEST = 'west', 'West Zone'
    CENTRAL = 'central', 'Central Zone'
    NORTH_EAST = 'north_east', 'North-East Zone'
    
# Class-based choices for state status
class Status(models.TextChoices):
    ACTIVE = 'active', 'Active'
    INACTIVE = 'inactive', 'Inactive'
    SUSPENDED = 'suspended', 'Suspended'
    UPCOMING = 'upcoming', 'Upcoming'
    






class State(BaseModel):
    """State master data"""
    
    code = models.CharField(
        max_length=10, 
        unique=True,
        db_index=True, 
        help_text="Internal code (DL, MH, TN)"
    )
    
    merit_code = models.CharField(
        max_length=10, 
        null=True, 
        blank=True,
        db_index=True,
        help_text="MERIT India code (MHA, TND, BGL)"
    )
    
    name = models.CharField(
        max_length=100,
        help_text="Full state name"
    )
    
    # Using class-based choices for region
    region = models.CharField(
        max_length=5,
        choices=Region.choices,
        db_index=True,
        help_text="Region code"
    )
    
    # Using class-based choices for zone
    zone = models.CharField(
        max_length=20,
        choices=Zone.choices,
        default=Zone.NORTH,
        help_text="Geographical zone"
    )
    
    # Capital city
    capital = models.CharField(
        max_length=100,
        blank=True,
        help_text="Capital city"
    )
    
    # Statehood day
    statehood_day = models.DateField(
        null=True,
        blank=True,
        help_text="State formation day"
    )
    
    # Area in sq km
    area_sq_km = models.FloatField(
        null=True,
        blank=True,
        help_text="Area in square kilometers"
    )
    
    # Population (approx)
    population = models.BigIntegerField(
        null=True,
        blank=True,
        help_text="Approximate population"
    )
    
    # Official language
    official_language = models.CharField(
        max_length=100,
        blank=True,
        help_text="Official language(s)"
    )
    
    # Additional languages
    additional_languages = models.JSONField(
        default=list,
        blank=True,
        help_text="Additional languages spoken"
    )
    
    # Timezone
    timezone = models.CharField(
        max_length=50,
        default='Asia/Kolkata',
        help_text="Timezone"
    )
    
    latitude = models.FloatField(
        help_text="Decimal degrees"
    )
    
    longitude = models.FloatField(
        help_text="Decimal degrees"
    )
    
    # Using class-based choices for status
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UPCOMING,
        db_index=True,
        help_text="State status"
    )
    
    block_minutes = models.IntegerField(
        choices=[(5, '5 Minutes'), (15, '15 Minutes')],
        default=5,
        help_text="Data block interval for this state (5 or 15 minutes)"
    )
    
    # Keep is_active for backward compatibility
    is_active = models.BooleanField(
        default=True,
        help_text="Is this state active? (use status instead)"
    )
    
    # Metadata
    gst_code = models.CharField(
        max_length=2,
        blank=True,
        help_text="GST state code"
    )
    
    vehicle_code = models.CharField(
        max_length=2,
        blank=True,
        help_text="Vehicle registration code"
    )
    
    # Additional info as JSON
    additional_info = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional state information"
    )
    
    def has_valid_load_data(self) -> bool:
        """Return True if the state has any valid HistoricalData rows.
        Used by the nightly dispatcher to decide eligibility.
        """
        from .historical_data import HistoricalData
        return HistoricalData.objects.filter(state=self, is_valid=True).exists()
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    @property
    def region_display(self):
        """Get region display name"""
        return self.get_region_display()
    
    @property
    def zone_display(self):
        """Get zone display name"""
        return self.get_zone_display()
    
    @property
    def status_display(self):
        """Get status display name"""
        return self.get_status_display()
    
    @property
    def is_northern(self):
        """Check if state is in northern region"""
        return self.region == Region.NR
    
    @property
    def is_southern(self):
        """Check if state is in southern region"""
        return self.region == Region.SR
    
    @property
    def is_western(self):
        """Check if state is in western region"""
        return self.region == Region.WR
    
    @property
    def is_eastern(self):
        """Check if state is in eastern region"""
        return self.region == Region.ER
    
    @property
    def is_north_eastern(self):
        """Check if state is in north-eastern region"""
        return self.region == Region.NER
    
    def get_merit_code(self):
        """Return merit_code or fallback to code"""
        return self.merit_code or self.code
    
    def get_coordinates(self):
        """Get coordinates as tuple"""
        return (self.latitude, self.longitude)
    
    def get_neighbouring_states(self):
        """Get neighbouring states (can be populated via additional_info)"""
        return self.additional_info.get('neighbours', [])
    
    @classmethod
    def get_active_states(cls):
        """Get all active states"""
        return cls.objects.filter(status=Status.ACTIVE)
    
    @classmethod
    def get_by_code(cls, code):
        """Get state by code (case insensitive)"""
        return cls.objects.filter(code__iexact=code, status=Status.ACTIVE).first()
    
    @classmethod
    def get_by_merit_code(cls, merit_code):
        """Get state by merit code"""
        return cls.objects.filter(merit_code__iexact=merit_code, status=Status.ACTIVE).first()
    
    @classmethod
    def get_by_region(cls, region_code):
        """Get all states in a region"""
        return cls.objects.filter(region=region_code, status=Status.ACTIVE)
    
    @classmethod
    def get_by_zone(cls, zone):
        """Get all states in a zone"""
        return cls.objects.filter(zone=zone, status=Status.ACTIVE)
    
    @classmethod
    def get_by_name(cls, name):
        """Get state by name (partial match)"""
        return cls.objects.filter(name__icontains=name, status=Status.ACTIVE)
    
    @classmethod
    def get_stats_by_region(cls):
        """Get state count by region"""
        from django.db.models import Count
        return cls.objects.filter(status=Status.ACTIVE).values( 'region' ).annotate( count=Count('id') ).order_by('region')
