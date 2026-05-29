from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from .base import BaseModel
from .state import State
from django.db import transaction
import pandas as pd

class HistoricalData(BaseModel):
    state = models.ForeignKey(
        State,
        on_delete=models.CASCADE,
        db_index=True,
        related_name='historical_data',
        help_text="State for which load data belongs"
    )
    
    datetime = models.DateTimeField(
        db_index=True,
        help_text="Timestamp (5-minute interval)"
    )
    
    load_mw = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Total state load in MW"
    )
    
    is_valid = models.BooleanField(
        default=True,
        help_text="Is this data valid?"
    )
    
    data_source = models.CharField(
        max_length=50,
        blank=True,
        help_text="Source of this data (e.g., SCADA, Excel, Manual)"
    )
    
    uploaded_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="User who uploaded this data"
    )
    
    notes = models.TextField(
        blank=True,
        help_text="Additional notes about this data"
    )
    
    class Meta:
        db_table = 'historical_data'
        ordering = ['-datetime', 'state']
        constraints = [
            models.UniqueConstraint(
                fields=["state", "datetime"],
                name="unique_state_datetime_historical"
            )
        ]
        indexes = [
            models.Index(fields=['state', 'datetime']),
            models.Index(fields=['datetime']),
            models.Index(fields=['state', 'is_valid']),
        ]
        verbose_name = 'Historical Data'
        verbose_name_plural = 'Historical Data'
    
    def __str__(self):
        return f"{self.state.code} @ {self.datetime} - {self.load_mw} MW"
    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            from core.utils.logger import get_logger
            logger = get_logger(__name__)
            logger.info(f"Inserted HistoricalData -> State: {self.state.code}, DateTime: {self.datetime}, Load: {self.load_mw} MW")
    
    @classmethod
    def get_for_date(cls, state, date):
        return cls.objects.filter(
            state=state,
            datetime__date=date
        ).order_by('datetime')
    
    @classmethod
    def get_for_day_month(cls, state, date):
        return cls.objects.filter(
            state=state,
            datetime__month=date.month,
            datetime__day=date.day
        )
    
    @classmethod
    def get_for_range(cls, state, start_date, end_date):
        return cls.objects.filter(
            state=state,
            datetime__date__gte=start_date,
            datetime__date__lte=end_date
        ).order_by('datetime')
    
    @classmethod
    def get_latest(cls, state):
        return cls.objects.filter(
            state=state,
            is_valid=True
        ).order_by('-datetime').first()
    
    @classmethod
    def get_by_source(cls, source, state=None):
        query = {'data_source__icontains': source}
        if state:
            query['state'] = state
        return cls.objects.filter(**query)
    
    @classmethod
    def _round_to_3_decimal(cls, value):
        if value is None:
            return None
        if isinstance(value, float):
            return round(value, 3)
        if isinstance(value, Decimal):
            return value.quantize(Decimal('0.001'))
        return value
    
    @classmethod
    def upsert_single(cls, state, dt, load_mw, source='', uploaded_by=None):
        from core.utils.helper import make_ist
        
        try:
            if dt is None:
                raise ValueError("Datetime is required")

            # Normalize datetime to standard python aware datetime
            dt = make_ist(dt)

            # Round value
            load_mw = cls._round_to_3_decimal(load_mw)

            obj, created = cls.objects.update_or_create(
                state=state,
                datetime=dt,
                defaults={
                    "load_mw": load_mw,
                    "data_source": source,
                    "uploaded_by": uploaded_by
                }
            )

            return {
                "created": created,
                "updated": not created,
                "id": obj.id,
                "datetime": obj.datetime,
                "load_mw": obj.load_mw
            }

        except Exception as e:
            raise ValueError(f"Single upsert failed: {str(e)}")
        
        
    @classmethod
    def bulk_upsert_from_dataframe(cls, df, state, source='', uploaded_by=None):
        from core.utils.helper import make_ist
        from core.utils.logger import get_logger
        logger = get_logger(__name__)
        
        if 'datetime' in df.columns and not pd.api.types.is_datetime64_any_dtype(df['datetime']):
            df['datetime'] = pd.to_datetime(df['datetime'])
        
        if 'load_mw' in df.columns:
            df['load_mw'] = df['load_mw'].apply(cls._round_to_3_decimal)
        
        datetimes = df['datetime'].tolist()
        min_dt = make_ist(min(datetimes))
        max_dt = make_ist(max(datetimes))
        
        existing_qs = cls.objects.filter(
            state=state,
            datetime__gte=min_dt,
            datetime__lte=max_dt
        )
        
        existing_dict = {make_ist(record.datetime): record for record in existing_qs}
        
        to_create = []
        to_update = []
        unchanged_count = 0
        changes_log = []
        
        for _, row in df.iterrows():
            dt = make_ist(row['datetime'])
            new_value = cls._round_to_3_decimal(row.get('load_mw'))
            
            if dt in existing_dict:
                existing = existing_dict[dt]
                if existing.load_mw != new_value:
                    changes_log.append({
                        'datetime': dt,
                        'old': existing.load_mw,
                        'new': new_value
                    })
                    existing.load_mw = new_value
                    existing.data_source = source
                    existing.uploaded_by = uploaded_by
                    to_update.append(existing)
                else:
                    unchanged_count += 1
            else:
                new_record = cls(
                    state=state,
                    datetime=dt,
                    load_mw=new_value,
                    data_source=source,
                    uploaded_by=uploaded_by
                )
                to_create.append(new_record)
        
        created_count = 0
        updated_count = 0
        batch_size = 500
        
        with transaction.atomic():
            # Process Creation in batches
            if to_create:
                for i in range(0, len(to_create), batch_size):
                    batch = to_create[i : i + batch_size]
                    logger.info(f"Processing CREATE batch for {state.code}: items {i} to {min(i + batch_size, len(to_create))}")
                    created_objects = cls.objects.bulk_create(batch)
                    created_count += len(created_objects)
                    logger.info(f"Successfully created {len(created_objects)} records for {state.code}")
            
            # Process Updates in batches
            if to_update:
                for i in range(0, len(to_update), batch_size):
                    batch = to_update[i : i + batch_size]
                    logger.info(f"Processing UPDATE batch for {state.code}: items {i} to {min(i + batch_size, len(to_update))}")
                    cls.objects.bulk_update(
                        batch,
                        ["load_mw", "data_source", "uploaded_by"]
                    )
                    updated_count += len(batch)
                    logger.info(f"Successfully updated {len(batch)} records for {state.code}")

        return {
            'created': created_count,
            'updated': updated_count,
            'unchanged': unchanged_count,
            'total': len(df),
            'state_code': state.code,
            'changes': changes_log if changes_log else None
        }
