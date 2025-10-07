"""
Server data model for facilities and bookings.
Includes interval operations for overlap detection.
"""

from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass, field
from time_utils import validate_minute_of_week, format_interval, MINUTES_PER_WEEK


class BookingError(Exception):
    """Raised when booking operations fail."""
    pass


@dataclass
class Booking:
    """Represents a booking with time interval."""
    id: int
    facility: str
    start_mow: int
    end_mow: int

    def __post_init__(self):
        """Validate booking on creation."""
        if not validate_minute_of_week(self.start_mow):
            raise BookingError(f"Invalid start minute-of-week: {self.start_mow}")
        if not validate_minute_of_week(self.end_mow):
            raise BookingError(f"Invalid end minute-of-week: {self.end_mow}")
        if self.start_mow >= self.end_mow:
            raise BookingError(f"Start must be before end: {self.start_mow} >= {self.end_mow}")

    def overlaps(self, other_start: int, other_end: int) -> bool:
        """Check if this booking overlaps with another interval."""
        # Half-open interval [start, end)
        # No overlap if: other_end <= self.start_mow or other_start >= self.end_mow
        return not (other_end <= self.start_mow or other_start >= self.end_mow)

    def shift(self, offset_minutes: int) -> Tuple[int, int]:
        """
        Calculate new start/end after shifting by offset.
        Returns (new_start, new_end).
        Raises BookingError if result is out of bounds.
        """
        new_start = self.start_mow + offset_minutes
        new_end = self.end_mow + offset_minutes

        if not validate_minute_of_week(new_start):
            raise BookingError(f"Shifted start out of bounds: {new_start}")
        if not validate_minute_of_week(new_end):
            raise BookingError(f"Shifted end out of bounds: {new_end}")

        return new_start, new_end

    def extend(self, delta_minutes: int) -> int:
        """
        Calculate new end after extending by delta.
        Returns new_end.
        Raises BookingError if result is out of bounds.
        """
        if delta_minutes <= 0:
            raise BookingError(f"Delta must be positive: {delta_minutes}")

        new_end = self.end_mow + delta_minutes

        if not validate_minute_of_week(new_end):
            raise BookingError(f"Extended end out of bounds: {new_end}")

        return new_end

    def __str__(self) -> str:
        return f"Booking#{self.id} {self.facility} {format_interval(self.start_mow, self.end_mow)}"


@dataclass
class Facility:
    """Represents a facility with its bookings."""
    name: str
    bookings: List[Booking] = field(default_factory=list)

    def __post_init__(self):
        """Sort bookings on creation."""
        self.bookings.sort(key=lambda b: b.start_mow)

    def check_overlap(self, start_mow: int, end_mow: int, exclude_id: Optional[int] = None) -> bool:
        """
        Check if a time interval overlaps with any existing booking.

        Args:
            start_mow: Start minute-of-week
            end_mow: End minute-of-week
            exclude_id: Optional booking ID to exclude from check (for change/extend)

        Returns:
            True if overlap detected, False otherwise
        """
        for booking in self.bookings:
            if exclude_id is not None and booking.id == exclude_id:
                continue
            if booking.overlaps(start_mow, end_mow):
                return True
        return False

    def add_booking(self, booking: Booking):
        """
        Add a booking and maintain sorted order.
        Does NOT check for overlaps - caller must do that.
        """
        self.bookings.append(booking)
        self.bookings.sort(key=lambda b: b.start_mow)

    def remove_booking(self, booking_id: int) -> bool:
        """
        Remove a booking by ID.

        Returns:
            True if booking was found and removed, False otherwise
        """
        for i, booking in enumerate(self.bookings):
            if booking.id == booking_id:
                del self.bookings[i]
                return True
        return False

    def get_free_intervals(self, day: int) -> List[Tuple[int, int]]:
        """
        Get all free intervals for a specific day.

        Args:
            day: 0-6 (Mon-Sun)

        Returns:
            List of (start_mow, end_mow) tuples representing free intervals
        """
        from time_utils import get_day_bounds

        day_start, day_end = get_day_bounds(day)

        # Collect all bookings that overlap with this day
        day_bookings = []
        for booking in self.bookings:
            if booking.overlaps(day_start, day_end):
                # Clip booking to day boundaries
                clipped_start = max(booking.start_mow, day_start)
                clipped_end = min(booking.end_mow, day_end)
                day_bookings.append((clipped_start, clipped_end))

        # Sort by start time
        day_bookings.sort()

        # Build free intervals
        free_intervals = []
        current_pos = day_start

        for booked_start, booked_end in day_bookings:
            if current_pos < booked_start:
                # There's a free interval before this booking
                free_intervals.append((current_pos, booked_start))
            # Move current position to end of this booking
            current_pos = max(current_pos, booked_end)

        # Add final free interval if any
        if current_pos < day_end:
            free_intervals.append((current_pos, day_end))

        return free_intervals

    def get_full_week_availability(self) -> Dict[int, List[Tuple[int, int]]]:
        """
        Get availability for all 7 days of the week.

        Returns:
            Dict mapping day (0-6) to list of free intervals
        """
        return {day: self.get_free_intervals(day) for day in range(7)}

    def __str__(self) -> str:
        return f"Facility({self.name}, {len(self.bookings)} bookings)"


class BookingSystem:
    """Main booking system managing facilities and bookings."""

    def __init__(self):
        self.facilities: Dict[str, Facility] = {}
        self.bookings: Dict[int, Booking] = {}
        self.next_booking_id: int = 1

    def get_or_create_facility(self, name: str) -> Facility:
        """Get facility by name, creating if it doesn't exist."""
        if name not in self.facilities:
            self.facilities[name] = Facility(name)
        return self.facilities[name]

    def query_availability(self, facility_name: str, days: List[int]) -> Dict[int, List[Tuple[int, int]]]:
        """
        Query availability for a facility on specific days.

        Args:
            facility_name: Name of facility
            days: List of days (0-6)

        Returns:
            Dict mapping day to list of free intervals
        """
        facility = self.get_or_create_facility(facility_name)
        return {day: facility.get_free_intervals(day) for day in days}

    def book(self, facility_name: str, start_mow: int, end_mow: int) -> int:
        """
        Create a new booking.

        Args:
            facility_name: Name of facility
            start_mow: Start minute-of-week
            end_mow: End minute-of-week

        Returns:
            Booking ID

        Raises:
            BookingError: If time is invalid or overlaps with existing booking
        """
        facility = self.get_or_create_facility(facility_name)

        # Check for overlap
        if facility.check_overlap(start_mow, end_mow):
            raise BookingError(f"Time slot conflicts with existing booking")

        # Create booking
        booking_id = self.next_booking_id
        self.next_booking_id += 1

        booking = Booking(booking_id, facility_name, start_mow, end_mow)
        facility.add_booking(booking)
        self.bookings[booking_id] = booking

        return booking_id

    def change(self, booking_id: int, offset_minutes: int) -> Tuple[int, int]:
        """
        Change a booking by shifting its time.

        Args:
            booking_id: ID of booking to change
            offset_minutes: Minutes to shift (can be negative)

        Returns:
            Tuple of (new_start_mow, new_end_mow)

        Raises:
            BookingError: If booking not found, shift is invalid, or causes overlap
        """
        if booking_id not in self.bookings:
            raise BookingError(f"Booking {booking_id} not found")

        booking = self.bookings[booking_id]
        new_start, new_end = booking.shift(offset_minutes)

        facility = self.facilities[booking.facility]

        # Check for overlap (excluding this booking)
        if facility.check_overlap(new_start, new_end, exclude_id=booking_id):
            raise BookingError(f"New time slot conflicts with existing booking")

        # Update booking
        booking.start_mow = new_start
        booking.end_mow = new_end

        # Re-sort facility bookings
        facility.bookings.sort(key=lambda b: b.start_mow)

        return new_start, new_end

    def cancel(self, booking_id: int) -> bool:
        """
        Cancel a booking (idempotent).

        Args:
            booking_id: ID of booking to cancel

        Returns:
            True if booking was cancelled, False if already cancelled/not found
        """
        if booking_id not in self.bookings:
            # Idempotent - already cancelled
            return False

        booking = self.bookings[booking_id]
        facility = self.facilities[booking.facility]

        facility.remove_booking(booking_id)
        del self.bookings[booking_id]

        return True

    def extend(self, booking_id: int, delta_minutes: int) -> int:
        """
        Extend a booking (non-idempotent).

        Args:
            booking_id: ID of booking to extend
            delta_minutes: Minutes to add to end time (must be positive)

        Returns:
            New end minute-of-week

        Raises:
            BookingError: If booking not found, delta invalid, or causes overlap
        """
        if booking_id not in self.bookings:
            raise BookingError(f"Booking {booking_id} not found")

        booking = self.bookings[booking_id]
        new_end = booking.extend(delta_minutes)

        facility = self.facilities[booking.facility]

        # Check for overlap with extended interval (excluding this booking)
        if facility.check_overlap(booking.start_mow, new_end, exclude_id=booking_id):
            raise BookingError(f"Extended time slot conflicts with existing booking")

        # Update booking
        booking.end_mow = new_end

        return new_end

    def get_booking(self, booking_id: int) -> Optional[Booking]:
        """Get booking by ID."""
        return self.bookings.get(booking_id)

    def get_facility_availability(self, facility_name: str) -> Dict[int, List[Tuple[int, int]]]:
        """Get full week availability for a facility."""
        facility = self.get_or_create_facility(facility_name)
        return facility.get_full_week_availability()
