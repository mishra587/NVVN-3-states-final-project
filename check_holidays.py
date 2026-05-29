import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from datetime import date
from power.utils.forecast import resolve_holiday
from power.models.state import State

state = State.objects.filter(code="DL").first()
d = date(2026, 5, 28)

is_holiday, holiday_name = resolve_holiday(d, state)

print("Resolution result for DL on 2026-05-28:")
print(f"is_holiday: {is_holiday}")
print(f"holiday_name: {holiday_name}")
