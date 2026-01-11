"""
Timezone handling utilities
All timestamps stored in UTC, display in configurable timezone
"""
from datetime import datetime, timezone
from typing import Optional
import pytz


def now_utc() -> datetime:
    """Get current UTC time"""
    return datetime.now(timezone.utc)


def to_utc(dt: datetime) -> datetime:
    """Convert datetime to UTC"""
    if dt.tzinfo is None:
        # Assume UTC if no timezone
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def from_utc(dt: datetime, tz_name: str = 'UTC') -> datetime:
    """Convert UTC datetime to specified timezone"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    
    target_tz = pytz.timezone(tz_name)
    return dt.astimezone(target_tz)


def parse_time_string(time_str: str, tz_name: str = 'UTC') -> datetime:
    """Parse time string (HH:MM) to today's datetime in specified timezone"""
    tz = pytz.timezone(tz_name)
    now = datetime.now(tz)
    
    hour, minute = map(int, time_str.split(':'))
    
    return tz.localize(datetime(
        now.year, now.month, now.day,
        hour, minute, 0
    ))


def should_run_daily_task(
    last_run: Optional[datetime],
    scheduled_time: str,  # "HH:MM" format
    tz_name: str = 'UTC'
) -> bool:
    """Check if daily task should run based on scheduled time"""
    now = now_utc()
    scheduled_dt = parse_time_string(scheduled_time, tz_name)
    scheduled_utc = to_utc(scheduled_dt)
    
    # If never run, check if we're past scheduled time today
    if last_run is None:
        return now >= scheduled_utc
    
    # Convert last run to UTC
    last_run_utc = to_utc(last_run)
    
    # Check if we've crossed the scheduled time since last run
    # and haven't run today yet
    return (
        now >= scheduled_utc and
        last_run_utc < scheduled_utc and
        now.date() > last_run_utc.date()
    )
