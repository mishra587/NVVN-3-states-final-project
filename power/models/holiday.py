from django.db import models
from .base import BaseModel





# Separate choices class (reusable)
class HolidayType(models.TextChoices):
    NATIONAL = 'national', 'National Holiday'
    STATE = 'state', 'State Holiday'
    FESTIVAL = 'festival', 'Religious Festival'
    OPTIONAL = 'optional', 'Optional Holiday'
    SPECIAL = 'special', 'Special Declaration'
    BANK = 'bank', 'Bank Holiday'
    SCHOOL = 'school', 'School Holiday'
    RESTRICTED = 'restricted', 'Restricted Holiday'







class Holiday(BaseModel):
    """Dynamic holiday management"""
    
    date = models.DateField(
        unique=True,
        db_index=True,
        help_text="Date of holiday"
    )
    
    name = models.CharField(
        max_length=200,
        help_text="Name of the holiday"
    )
    
    state = models.ForeignKey(
        'State',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        db_index=True,
        related_name='holidays',
        help_text="State for state holidays (null = national)"
    )
    
    is_recurring_yearly = models.BooleanField(
        default=False,
        help_text="Does this repeat every year?"
    )
    
    # Using separate choices class
    holiday_type = models.CharField(
        max_length=20,
        choices=HolidayType.choices,
        default=HolidayType.NATIONAL,
        db_index=True,
        help_text="Type of holiday"
    )
    
    # For recurring holidays
    recurring_month = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Month for recurring holiday (1-12)"
    )
    
    recurring_day = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Day for recurring holiday (1-31)"
    )
    
    # Additional useful fields
    description = models.TextField(
        blank=True,
        help_text="Additional details about the holiday"
    )
    
    is_optional = models.BooleanField(
        default=False,
        help_text="Is this an optional holiday?"
    )
    
    class Meta:
        db_table = 'holiday'
        ordering = ['date']
        indexes = [
            models.Index(fields=['date', 'state']),
            models.Index(fields=['is_recurring_yearly']),
            models.Index(fields=['holiday_type']),
        ]
        verbose_name = 'Holiday'
        verbose_name_plural = 'Holidays'
    
    def __str__(self):
        state_name = self.state.code if self.state else 'NATIONAL'
        return f"{self.date} - {self.name} ({state_name})"
    
    @classmethod
    def get_by_type(cls, holiday_type, year=None, state=None):
        """Get holidays by type (accepts state object)"""
        query = {'holiday_type': holiday_type}
        if year:
            query['date__year'] = year
        if state:
            query['state'] = state
        return cls.objects.filter(**query)
    
    @classmethod
    def get_by_state(cls, state):
        """
        Get all holidays for a specific state (including national holidays)
        
        Args:
            state: State object
        
        Returns:
            QuerySet: Holidays for the state and national holidays
        """
        return cls.objects.filter(
            models.Q(state=state) | models.Q(state__isnull=True)
        ).order_by('date')
    
    @classmethod
    def get_national_holidays(cls, year=None):
        """Get all national holidays"""
        query = {'state__isnull': True}
        if year:
            query['date__year'] = year
        return cls.objects.filter(**query).order_by('date')
    
    @classmethod
    def get_for_date(cls, date, state=None):
        """Get holiday for a specific date"""
        if state:
            return cls.objects.filter(
                models.Q(state=state) | models.Q(state__isnull=True),
                date=date
            ).first()
        return cls.objects.filter(state__isnull=True, date=date).first()
    
    @classmethod
    def get_for_year(cls, year, state=None):
        """Get all holidays for a specific year"""
        if state:
            return cls.objects.filter(
                models.Q(state=state) | models.Q(state__isnull=True),
                date__year=year
            ).order_by('date')
        return cls.objects.filter(state__isnull=True, date__year=year).order_by('date')
    
    @classmethod
    def _get_holiday_type(cls, name):
        """Determine holiday type from name"""
        name_lower = name.lower()
        
        if any(word in name_lower for word in ['republic', 'independence', 'gandhi', 'constitution']):
            return HolidayType.NATIONAL
        elif any(word in name_lower for word in ['diwali', 'holi', 'eid', 'christmas', 'dussehra', 'navratri']):
            return HolidayType.FESTIVAL
        elif 'bank' in name_lower:
            return HolidayType.BANK
        elif 'school' in name_lower:
            return HolidayType.SCHOOL
        elif 'optional' in name_lower:
            return HolidayType.OPTIONAL
        elif 'restricted' in name_lower:
            return HolidayType.RESTRICTED
        else:
            return HolidayType.STATE
    
    @classmethod
    def bulk_create_holidays(cls, holidays, state=None, chunk_size=100):
        all_created = []
        total_skipped = 0
        total_possible = 0
        
        # Get existing holidays for this state
        existing_holidays = set()
        if state:
            existing = cls.objects.filter(state=state).values_list('date', flat=True)
        else:
            existing = cls.objects.filter(state__isnull=True).values_list('date', flat=True)
        
        existing_holidays = set(existing)
        
        # Process each holiday from the holidays object
        for date, name in holidays.items():
            if date in existing_holidays:
                total_skipped += 1
                continue
            
            total_possible += 1
            
            # Prepare holiday data
            holiday_data = {
                'date': date,
                'name': name,
                'state': state,
                'is_recurring_yearly': True,
                'holiday_type': cls._get_holiday_type(name),
                'recurring_month': date.month,
                'recurring_day': date.day,
                'description': f"{name} from holidays library",
            }
            
            # Create single record (will be batched later)
            all_created.append(cls(**holiday_data))
        
        # Bulk create in chunks
        created_objects = []
        for chunk_start in range(0, len(all_created), chunk_size):
            chunk = all_created[chunk_start:chunk_start + chunk_size]
            created = cls.objects.bulk_create(chunk, ignore_conflicts=True)
            created_objects.extend(created)
        
        result = {
            'created': created_objects,
            'total_created': len(created_objects),
            'total_skipped': total_skipped,
            'total_possible': total_possible,
            'state_code': state.code if state else 'NATIONAL'
        }
        
        return result
