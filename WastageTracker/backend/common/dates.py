"""Timezone-safe datetime range helpers (works on Windows MySQL without zoneinfo tables)."""
from datetime import datetime, time, timedelta
from django.utils import timezone


def local_day_bounds(start_date, end_date=None):
    """Return timezone-aware [start_dt, end_dt) boundaries for local calendar dates."""
    tz = timezone.get_current_timezone()
    end = end_date or start_date
    start_dt = timezone.make_aware(datetime.combine(start_date, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz)
    return start_dt, end_dt
