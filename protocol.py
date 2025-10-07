"""
Wire protocol for UDP booking system.
All messages use big-endian (network order) binary encoding.
"""

import struct
from enum import IntEnum
from typing import List, Tuple, Optional


class OpCode(IntEnum):
    """Operation codes for the protocol."""
    QUERY_AVAIL = 1
    BOOK = 2
    CHANGE = 3
    MONITOR_REG = 4
    MONITOR_UPD = 5
    CANCEL = 6
    EXTEND = 7
    ERROR = 254
    OK = 255


class ErrorCode(IntEnum):
    """Error codes for ERROR responses."""
    BAD_REQUEST = 1
    NOT_FOUND = 2
    CONFLICT = 3
    UNAVAILABLE = 4
    INVALID_TIME = 5
    MONITOR_EXPIRED = 6


class Semantics(IntEnum):
    """Invocation semantics flags."""
    AT_LEAST_ONCE = 0
    AT_MOST_ONCE = 1


# Protocol constants
VERSION = 1
HEADER_SIZE = 24
MAX_FACILITY_NAME_LEN = 64
MAX_PAYLOAD_SIZE = 65000  # Leave room for header within UDP datagram limit


class ProtocolError(Exception):
    """Raised when protocol validation fails."""
    pass


class Message:
    """Base class for protocol messages."""

    def __init__(self, op: OpCode, client_id: int, req_id: int, semantics: Semantics):
        self.version = VERSION
        self.op = op
        self.semantics = semantics
        self.client_id = client_id
        self.req_id = req_id
        self.payload = b''

    def pack_header(self) -> bytes:
        """Pack the fixed 24-byte header."""
        flags = 1 << self.semantics  # Set bit based on semantics
        return struct.pack(
            '!BBBBQQL',  # network byte order
            self.version,
            self.op,
            flags,
            0,  # reserved byte
            self.client_id,
            self.req_id,
            len(self.payload)
        )

    def pack(self) -> bytes:
        """Pack complete message (header + payload)."""
        return self.pack_header() + self.payload

    @staticmethod
    def unpack_header(data: bytes) -> Tuple[int, OpCode, Semantics, int, int, int]:
        """Unpack header and return (version, op, semantics, client_id, req_id, payload_len)."""
        if len(data) < HEADER_SIZE:
            raise ProtocolError(f"Data too short for header: {len(data)} < {HEADER_SIZE}")

        version, op, flags, reserved, client_id, req_id, payload_len = struct.unpack('!BBBBQQL', data[:HEADER_SIZE])

        if version != VERSION:
            raise ProtocolError(f"Unsupported version: {version}")

        # Extract semantics from flags
        if flags & (1 << Semantics.AT_MOST_ONCE):
            semantics = Semantics.AT_MOST_ONCE
        else:
            semantics = Semantics.AT_LEAST_ONCE

        return version, OpCode(op), semantics, client_id, req_id, payload_len

    @staticmethod
    def unpack(data: bytes) -> Tuple['Message', bytes]:
        """Unpack a complete message and return (Message, payload_bytes)."""
        version, op, semantics, client_id, req_id, payload_len = Message.unpack_header(data)

        if len(data) < HEADER_SIZE + payload_len:
            raise ProtocolError(f"Incomplete message: expected {HEADER_SIZE + payload_len}, got {len(data)}")

        payload = data[HEADER_SIZE:HEADER_SIZE + payload_len]

        msg = Message(op, client_id, req_id, semantics)
        return msg, payload


# Helper functions for packing/unpacking common types

def pack_string(s: str) -> bytes:
    """Pack string as uint16 length + UTF-8 bytes."""
    encoded = s.encode('utf-8')
    if len(encoded) > MAX_FACILITY_NAME_LEN:
        raise ProtocolError(f"String too long: {len(encoded)} > {MAX_FACILITY_NAME_LEN}")
    return struct.pack('!H', len(encoded)) + encoded


def unpack_string(data: bytes, offset: int = 0) -> Tuple[str, int]:
    """Unpack string and return (string, new_offset)."""
    if len(data) < offset + 2:
        raise ProtocolError("Not enough data for string length")

    str_len, = struct.unpack('!H', data[offset:offset + 2])
    offset += 2

    if len(data) < offset + str_len:
        raise ProtocolError("Not enough data for string content")

    s = data[offset:offset + str_len].decode('utf-8')
    return s, offset + str_len


# Request builders

def build_query_request(client_id: int, req_id: int, semantics: Semantics,
                       facility: str, days: List[int]) -> bytes:
    """Build QUERY_AVAIL request."""
    msg = Message(OpCode.QUERY_AVAIL, client_id, req_id, semantics)

    payload = pack_string(facility)
    payload += struct.pack('!B', len(days))
    for day in days:
        if not 0 <= day <= 6:
            raise ProtocolError(f"Invalid day: {day}")
        payload += struct.pack('!B', day)

    msg.payload = payload
    return msg.pack()


def build_book_request(client_id: int, req_id: int, semantics: Semantics,
                      facility: str, start_mow: int, end_mow: int) -> bytes:
    """Build BOOK request."""
    msg = Message(OpCode.BOOK, client_id, req_id, semantics)

    payload = pack_string(facility)
    payload += struct.pack('!LL', start_mow, end_mow)

    msg.payload = payload
    return msg.pack()


def build_change_request(client_id: int, req_id: int, semantics: Semantics,
                        booking_id: int, offset_minutes: int) -> bytes:
    """Build CHANGE request."""
    msg = Message(OpCode.CHANGE, client_id, req_id, semantics)
    msg.payload = struct.pack('!Qi', booking_id, offset_minutes)
    return msg.pack()


def build_cancel_request(client_id: int, req_id: int, semantics: Semantics,
                        booking_id: int) -> bytes:
    """Build CANCEL request."""
    msg = Message(OpCode.CANCEL, client_id, req_id, semantics)
    msg.payload = struct.pack('!Q', booking_id)
    return msg.pack()


def build_extend_request(client_id: int, req_id: int, semantics: Semantics,
                        booking_id: int, delta_minutes: int) -> bytes:
    """Build EXTEND request."""
    msg = Message(OpCode.EXTEND, client_id, req_id, semantics)

    if delta_minutes <= 0:
        raise ProtocolError(f"Delta minutes must be positive: {delta_minutes}")

    msg.payload = struct.pack('!QL', booking_id, delta_minutes)
    return msg.pack()


def build_monitor_request(client_id: int, req_id: int, semantics: Semantics,
                         facility: str, interval_seconds: int) -> bytes:
    """Build MONITOR_REG request."""
    msg = Message(OpCode.MONITOR_REG, client_id, req_id, semantics)

    payload = pack_string(facility)
    payload += struct.pack('!L', interval_seconds)

    msg.payload = payload
    return msg.pack()


# Response builders

def build_ok_response(client_id: int, req_id: int, semantics: Semantics) -> bytes:
    """Build OK response with no payload."""
    msg = Message(OpCode.OK, client_id, req_id, semantics)
    return msg.pack()


def build_error_response(client_id: int, req_id: int, semantics: Semantics,
                        error_code: ErrorCode, error_msg: str) -> bytes:
    """Build ERROR response."""
    msg = Message(OpCode.ERROR, client_id, req_id, semantics)

    encoded_msg = error_msg.encode('utf-8')[:1000]  # Limit error message size
    msg.payload = struct.pack('!HH', error_code, len(encoded_msg)) + encoded_msg

    return msg.pack()


def build_query_response(client_id: int, req_id: int, semantics: Semantics,
                        availability: dict) -> bytes:
    """
    Build QUERY_AVAIL response.
    availability: {day: [(start_mow, end_mow), ...]}
    """
    msg = Message(OpCode.QUERY_AVAIL, client_id, req_id, semantics)

    payload = struct.pack('!B', len(availability))

    for day in sorted(availability.keys()):
        intervals = availability[day]
        payload += struct.pack('!BH', day, len(intervals))

        for start_mow, end_mow in intervals:
            payload += struct.pack('!LL', start_mow, end_mow)

    msg.payload = payload
    return msg.pack()


def build_book_response(client_id: int, req_id: int, semantics: Semantics,
                       booking_id: int) -> bytes:
    """Build BOOK response."""
    msg = Message(OpCode.BOOK, client_id, req_id, semantics)
    msg.payload = struct.pack('!Q', booking_id)
    return msg.pack()


def build_change_response(client_id: int, req_id: int, semantics: Semantics,
                         start_mow: int, end_mow: int) -> bytes:
    """Build CHANGE response."""
    msg = Message(OpCode.CHANGE, client_id, req_id, semantics)
    msg.payload = struct.pack('!LL', start_mow, end_mow)
    return msg.pack()


def build_extend_response(client_id: int, req_id: int, semantics: Semantics,
                         new_end_mow: int) -> bytes:
    """Build EXTEND response."""
    msg = Message(OpCode.EXTEND, client_id, req_id, semantics)
    msg.payload = struct.pack('!L', new_end_mow)
    return msg.pack()


def build_monitor_update(client_id: int, req_id: int, semantics: Semantics,
                        facility: str, full_week_availability: dict) -> bytes:
    """
    Build MONITOR_UPD response (server -> client).
    full_week_availability: {day: [(start_mow, end_mow), ...]} for all 7 days
    """
    msg = Message(OpCode.MONITOR_UPD, client_id, req_id, semantics)

    payload = pack_string(facility)

    # Send availability for all 7 days
    for day in range(7):
        intervals = full_week_availability.get(day, [])
        payload += struct.pack('!H', len(intervals))

        for start_mow, end_mow in intervals:
            payload += struct.pack('!LL', start_mow, end_mow)

    msg.payload = payload
    return msg.pack()


# Request parsers

def parse_query_request(payload: bytes) -> Tuple[str, List[int]]:
    """Parse QUERY_AVAIL request payload."""
    facility, offset = unpack_string(payload, 0)

    if len(payload) < offset + 1:
        raise ProtocolError("Missing day count")

    day_count, = struct.unpack('!B', payload[offset:offset + 1])
    offset += 1

    if len(payload) < offset + day_count:
        raise ProtocolError("Not enough data for days")

    days = []
    for i in range(day_count):
        day, = struct.unpack('!B', payload[offset:offset + 1])
        if not 0 <= day <= 6:
            raise ProtocolError(f"Invalid day: {day}")
        days.append(day)
        offset += 1

    return facility, days


def parse_book_request(payload: bytes) -> Tuple[str, int, int]:
    """Parse BOOK request payload."""
    facility, offset = unpack_string(payload, 0)

    if len(payload) < offset + 8:
        raise ProtocolError("Missing start/end times")

    start_mow, end_mow = struct.unpack('!LL', payload[offset:offset + 8])
    return facility, start_mow, end_mow


def parse_change_request(payload: bytes) -> Tuple[int, int]:
    """Parse CHANGE request payload."""
    if len(payload) < 12:
        raise ProtocolError("Invalid CHANGE payload")

    booking_id, offset_minutes = struct.unpack('!Qi', payload[:12])
    return booking_id, offset_minutes


def parse_cancel_request(payload: bytes) -> int:
    """Parse CANCEL request payload."""
    if len(payload) < 8:
        raise ProtocolError("Invalid CANCEL payload")

    booking_id, = struct.unpack('!Q', payload[:8])
    return booking_id


def parse_extend_request(payload: bytes) -> Tuple[int, int]:
    """Parse EXTEND request payload."""
    if len(payload) < 12:
        raise ProtocolError("Invalid EXTEND payload")

    booking_id, delta_minutes = struct.unpack('!QL', payload[:12])
    return booking_id, delta_minutes


def parse_monitor_request(payload: bytes) -> Tuple[str, int]:
    """Parse MONITOR_REG request payload."""
    facility, offset = unpack_string(payload, 0)

    if len(payload) < offset + 4:
        raise ProtocolError("Missing interval")

    interval_seconds, = struct.unpack('!L', payload[offset:offset + 4])
    return facility, interval_seconds


# Response parsers

def parse_error_response(payload: bytes) -> Tuple[ErrorCode, str]:
    """Parse ERROR response payload."""
    if len(payload) < 4:
        raise ProtocolError("Invalid ERROR payload")

    error_code, msg_len = struct.unpack('!HH', payload[:4])

    if len(payload) < 4 + msg_len:
        raise ProtocolError("Incomplete error message")

    error_msg = payload[4:4 + msg_len].decode('utf-8')
    return ErrorCode(error_code), error_msg


def parse_query_response(payload: bytes) -> dict:
    """Parse QUERY_AVAIL response payload."""
    if len(payload) < 1:
        raise ProtocolError("Missing day count")

    day_count, = struct.unpack('!B', payload[:1])
    offset = 1

    availability = {}

    for _ in range(day_count):
        if len(payload) < offset + 3:
            raise ProtocolError("Missing day data")

        day, interval_count = struct.unpack('!BH', payload[offset:offset + 3])
        offset += 3

        intervals = []
        for _ in range(interval_count):
            if len(payload) < offset + 8:
                raise ProtocolError("Missing interval data")

            start_mow, end_mow = struct.unpack('!LL', payload[offset:offset + 8])
            intervals.append((start_mow, end_mow))
            offset += 8

        availability[day] = intervals

    return availability


def parse_book_response(payload: bytes) -> int:
    """Parse BOOK response payload."""
    if len(payload) < 8:
        raise ProtocolError("Invalid BOOK response")

    booking_id, = struct.unpack('!Q', payload[:8])
    return booking_id


def parse_change_response(payload: bytes) -> Tuple[int, int]:
    """Parse CHANGE response payload."""
    if len(payload) < 8:
        raise ProtocolError("Invalid CHANGE response")

    start_mow, end_mow = struct.unpack('!LL', payload[:8])
    return start_mow, end_mow


def parse_extend_response(payload: bytes) -> int:
    """Parse EXTEND response payload."""
    if len(payload) < 4:
        raise ProtocolError("Invalid EXTEND response")

    new_end_mow, = struct.unpack('!L', payload[:4])
    return new_end_mow


def parse_monitor_update(payload: bytes) -> Tuple[str, dict]:
    """Parse MONITOR_UPD payload."""
    facility, offset = unpack_string(payload, 0)

    full_week_availability = {}

    for day in range(7):
        if len(payload) < offset + 2:
            raise ProtocolError("Missing interval count for day")

        interval_count, = struct.unpack('!H', payload[offset:offset + 2])
        offset += 2

        intervals = []
        for _ in range(interval_count):
            if len(payload) < offset + 8:
                raise ProtocolError("Missing interval data")

            start_mow, end_mow = struct.unpack('!LL', payload[offset:offset + 8])
            intervals.append((start_mow, end_mow))
            offset += 8

        full_week_availability[day] = intervals

    return facility, full_week_availability
