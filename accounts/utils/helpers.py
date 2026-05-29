from datetime import datetime, timedelta
from django.utils import timezone

def get_expiry_date(days: int = 7) -> datetime:
    return timezone.now() + timedelta(days=days)

def is_expired(expiry_date: datetime) -> bool:
    return timezone.now() > expiry_date
