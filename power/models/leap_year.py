from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from .base import BaseModel





class CalendarSystem(models.TextChoices):
    GREGORIAN = 'gregorian', 'Gregorian Calendar'
    HIJRI = 'hijri', 'Hijri Calendar'
    VIKRAMI = 'vikrami', 'Vikrami Samvat'
    SAKA = 'saka', 'Saka Calendar'
    BENGALI = 'bengali', 'Bengali Calendar'
    TAMIL = 'tamil', 'Tamil Calendar'









class LeapYear(BaseModel):
    """Leap year uration"""
    year = models.IntegerField(
        unique=True,
        db_index=True,
        validators=[
            MinValueValidator(1900),
            MaxValueValidator(2100)
        ],
        help_text="Year (e.g., 2024)"
    )
    
    is_leap = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Is this a leap year?"
    )
    
    calendar_system = models.CharField(
        max_length=20,
        choices=CalendarSystem.choices,
        default=CalendarSystem.GREGORIAN,
        db_index=True,
        help_text="Calendar system"
    )
    
    # Special cases (historical changes)
    reason = models.TextField(
        blank=True,
        help_text="Reason if special case or exception"
    )
    
    # Additional metadata
    feb_days = models.IntegerField(
        default=28,
        help_text="Number of days in February"
    )
    
    total_days = models.IntegerField(
        default=365,
        help_text="Total days in the year"
    )
    
    class Meta:
        db_table = 'leap_year_'
        ordering = ['-year']  # Latest year first
        unique_together = [['year', 'calendar_system']]  # Year + calendar unique
        indexes = [
            models.Index(fields=['year', 'calendar_system']),
            models.Index(fields=['is_leap', 'calendar_system']),
        ]
        verbose_name = 'Leap Year'
        verbose_name_plural = 'Leap Years'
    
    def __str__(self):
        return f"{self.year} ({self.get_calendar_system_display()}) - {'Leap' if self.is_leap else 'Non-Leap'}"
    
    def save(self, *args, **kwargs):
        """Auto-calculate feb_days and total_days"""
        if self.is_leap:
            self.feb_days = 29
            self.total_days = 366
        else:
            self.feb_days = 28
            self.total_days = 365
        super().save(*args, **kwargs)
    
    @classmethod
    def is_leap_year(cls, year, calendar='gregorian'):
        """Check if year is leap year"""
        try:
            obj = cls.objects.get(
                year=year,
                calendar_system=calendar
            )
            return obj.is_leap
        except cls.DoesNotExist:
            # Fallback to standard logic
            return cls._calculate_leap_year(year, calendar)
    
    @classmethod
    def _calculate_leap_year(cls, year, calendar):
        """Calculate leap year based on calendar system"""
        
        if calendar == CalendarSystem.GREGORIAN:
            # Gregorian leap year rule
            return (year % 4 == 0) and (year % 100 != 0 or year % 400 == 0)
        
        elif calendar == CalendarSystem.HIJRI:
            # Hijri calendar - 30 year cycle
            # Approximately 11 leap years in 30-year cycle
            return (year * 11 + 14) % 30 < 11
        
        elif calendar == CalendarSystem.VIKRAMI:
            # Vikrami Samvat - similar to Gregorian but different epoch
            return (year % 4 == 0)  # Simplified
            
        elif calendar == CalendarSystem.SAKA:
            # Saka calendar - 78 AD epoch
            # Leap year rule similar to Gregorian
            saka_year = year - 78
            return (saka_year % 4 == 0)
        
        return False
    
    @classmethod
    def bulk_create_years(cls, start_year, end_year, calendar='gregorian', chunk_size=100):
        all_created = []
        total_skipped = 0
        
        # Process in chunks
        for chunk_start in range(start_year, end_year + 1, chunk_size):
            chunk_end = min(chunk_start + chunk_size - 1, end_year)
 
            # Get existing years in this chunk
            existing = set(cls.objects.filter(
                year__range=(chunk_start, chunk_end),
                calendar_system=calendar
            ).values_list('year', flat=True))
            
            total_skipped += len(existing)
            
            # Prepare new years
            to_create = []
            for year in range(chunk_start, chunk_end + 1):
                if year not in existing:
                    is_leap = cls._calculate_leap_year(year, calendar)
                    to_create.append(cls(
                        year=year,
                        is_leap=is_leap,
                        calendar_system=calendar
                    ))
            
            if to_create:
                created = cls.objects.bulk_create(to_create, ignore_conflicts=True)
                all_created.extend(created)
 
        result = {
            'created': all_created,
            'total_created': len(all_created),
            'total_skipped': total_skipped,
            'total_range': end_year - start_year + 1
        }
        return result
        
    @classmethod
    def get_feb_days(cls, year, calendar='gregorian'):
        """Get number of days in February"""
        try:
            obj = cls.objects.get(year=year, calendar_system=calendar)
            return obj.feb_days
        except cls.DoesNotExist:
            return 29 if cls._calculate_leap_year(year, calendar) else 28
    
    @classmethod
    def get_year_info(cls, year, calendar='gregorian'):
        """Get complete year information"""
        try:
            return cls.objects.get(year=year, calendar_system=calendar)
        except cls.DoesNotExist:
            is_leap = cls._calculate_leap_year(year, calendar)
            return {
                'year': year,
                'is_leap': is_leap,
                'feb_days': 29 if is_leap else 28,
                'total_days': 366 if is_leap else 365,
                'calendar_system': calendar
            }
