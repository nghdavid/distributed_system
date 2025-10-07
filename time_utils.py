"""
Time conversion utilities for the booking system.
Week model: Monday 00:00 = 0, Sunday 23:59 = 10079 (minute-of-week).
"""

from enum import IntEnum
from typing import Tuple


class Day(IntEnum):
    """Day of week enumeration."""
    MON = 0
    TUE = 1
    WED = 2
    THU = 3
    FRI = 4
    SAT = 5
    SUN = 6


DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 24 * 60  # 1440
MINUTES_PER_WEEK = 7 * MINUTES_PER_DAY  # 10080


class TimeError(Exception):
    """Raised when time validation fails."""
    pass


def to_minute_of_week(day: int, hour: int, minute: int) -> int:
    """
    Convert day/hour/minute to minute-of-week.

    Args:
        day: 0-6 (Mon-Sun)
        hour: 0-23
        minute: 0-59

    Returns:
        Minute-of-week (0-10079)

    Raises:
        TimeError: If inputs are out of range
    """
    if not 0 <= day <= 6:
        raise TimeError(f"Invalid day: {day} (must be 0-6)")
    if not 0 <= hour <= 23:
        raise TimeError(f"Invalid hour: {hour} (must be 0-23)")
    if not 0 <= minute <= 59:
        raise TimeError(f"Invalid minute: {minute} (must be 0-59)")

    mow = day * MINUTES_PER_DAY + hour * MINUTES_PER_HOUR + minute

    if not 0 <= mow < MINUTES_PER_WEEK:
        raise TimeError(f"Calculated minute-of-week out of range: {mow}")

    return mow


def from_minute_of_week(mow: int) -> Tuple[int, int, int]:
    """
    Convert minute-of-week to (day, hour, minute).

    Args:
        mow: Minute-of-week (0-10079)

    Returns:
        Tuple of (day, hour, minute)

    Raises:
        TimeError: If mow is out of range
    """
    if not 0 <= mow < MINUTES_PER_WEEK:
        raise TimeError(f"Invalid minute-of-week: {mow} (must be 0-{MINUTES_PER_WEEK-1})")

    day = mow // MINUTES_PER_DAY
    remaining = mow % MINUTES_PER_DAY
    hour = remaining // MINUTES_PER_HOUR
    minute = remaining % MINUTES_PER_HOUR

    return day, hour, minute


def validate_minute_of_week(mow: int) -> bool:
    """Check if minute-of-week is valid."""
    return 0 <= mow < MINUTES_PER_WEEK


def format_time(mow: int) -> str:
    """
    Format minute-of-week as human-readable string.

    Example: "Mon 13:30"
    """
    day, hour, minute = from_minute_of_week(mow)
    return f"{DAY_NAMES[day]} {hour:02d}:{minute:02d}"


def format_interval(start_mow: int, end_mow: int) -> str:
    """
    Format interval as human-readable string.

    Example: "Mon 13:30 - Mon 15:00"
    """
    return f"{format_time(start_mow)} - {format_time(end_mow)}"


def parse_time_string(time_str: str) -> int:
    """
    Parse time string to minute-of-week.

    Supported formats:
    - "Mon 13:30"
    - "0 13:30" (day as number)

    Returns:
        Minute-of-week

    Raises:
        TimeError: If format is invalid
    """
    parts = time_str.strip().split()
    if len(parts) != 2:
        raise TimeError(f"Invalid time format: '{time_str}' (expected 'Day HH:MM')")

    day_part, time_part = parts

    # Parse day
    if day_part.isdigit():
        day = int(day_part)
    else:
        # Try to match day name
        day_part_upper = day_part.upper()[:3]
        day_map = {
            "MON": 0, "TUE": 1, "WED": 2, "THU": 3,
            "FRI": 4, "SAT": 5, "SUN": 6
        }
        if day_part_upper not in day_map:
            raise TimeError(f"Invalid day: '{day_part}'")
        day = day_map[day_part_upper]

    # Parse time
    time_parts = time_part.split(':')
    if len(time_parts) != 2:
        raise TimeError(f"Invalid time format: '{time_part}' (expected HH:MM)")

    try:
        hour = int(time_parts[0])
        minute = int(time_parts[1])
    except ValueError:
        raise TimeError(f"Invalid time values: '{time_part}'")

    return to_minute_of_week(day, hour, minute)


def get_day_bounds(day: int) -> Tuple[int, int]:
    """
    Get the start and end minute-of-week for a given day.

    Args:
        day: 0-6 (Mon-Sun)

    Returns:
        Tuple of (start_mow, end_mow) for the day
        Note: end_mow is exclusive (first minute of next day)
    """
    if not 0 <= day <= 6:
        raise TimeError(f"Invalid day: {day}")

    start_mow = day * MINUTES_PER_DAY
    end_mow = (day + 1) * MINUTES_PER_DAY if day < 6 else MINUTES_PER_WEEK

    return start_mow, end_mow


def get_day_from_mow(mow: int) -> int:
    """Get the day (0-6) from minute-of-week."""
    if not validate_minute_of_week(mow):
        raise TimeError(f"Invalid minute-of-week: {mow}")
    return mow // MINUTES_PER_DAY


def duration_minutes(start_mow: int, end_mow: int) -> int:
    """Calculate duration in minutes between two minute-of-week values."""
    if not validate_minute_of_week(start_mow):
        raise TimeError(f"Invalid start minute-of-week: {start_mow}")
    if not validate_minute_of_week(end_mow):
        raise TimeError(f"Invalid end minute-of-week: {end_mow}")
    if start_mow >= end_mow:
        raise TimeError(f"Start must be before end: {start_mow} >= {end_mow}")

    return end_mow - start_mow
