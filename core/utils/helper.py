from datetime import date, datetime
from typing import Union
import pytz
import pandas as pd

IST = pytz.timezone("Asia/Kolkata")

def make_ist(dt: Union[datetime, pd.Timestamp, str, None]) -> Union[datetime, None]:
    if dt is None or pd.isna(dt):
        return None
        
    if isinstance(dt, str):
        dt = pd.to_datetime(dt)
        
    if isinstance(dt, pd.Timestamp):
        dt = dt.to_pydatetime()
        
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            return IST.localize(dt)
        return dt.astimezone(IST)
        
    return dt

def to_ist_naive(dt_series):
    if getattr(dt_series.dt, "tz", None) is not None:
        return dt_series.apply(make_ist_naive)
    return dt_series

def make_ist_naive(dt: Union[datetime, pd.Timestamp, str, date, None]) -> Union[datetime, date, None]:
    if dt is None or pd.isna(dt):
        return None
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return dt
    aware_dt = make_ist(dt)
    if isinstance(aware_dt, datetime):
        return aware_dt.replace(tzinfo=None)
    return aware_dt
