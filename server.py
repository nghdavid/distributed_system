"""
UDP server for booking system.
Supports both at-least-once and at-most-once semantics.
"""

import socket
import argparse
import time
import sys
from datetime import datetime
from collections import OrderedDict
from typing import Dict, Tuple, List, Optional

from protocol import (
    Message, OpCode, ErrorCode, Semantics, ProtocolError,
    parse_query_request, parse_book_request, parse_change_request,
    parse_cancel_request, parse_extend_request, parse_monitor_request,
    build_ok_response, build_error_response, build_query_response,
    build_book_response, build_change_response, build_extend_response,
    build_monitor_update
)
from data_model import BookingSystem, BookingError
from loss_simulator import LossSimulator, parse_loss_config
from time_utils import TimeError


class DuplicateCache:
    """LRU cache for at-most-once duplicate detection."""

    def __init__(self, max_size: int = 10000, ttl_seconds: int = 600):
        """
        Initialize duplicate cache.

        Args:
            max_size: Maximum number of entries
            ttl_seconds: Time-to-live for entries
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache: OrderedDict[Tuple[int, int], Tuple[bytes, float]] = OrderedDict()

    def get(self, client_id: int, req_id: int) -> Optional[bytes]:
        """
        Get cached response for a request.

        Returns:
            Cached response bytes, or None if not found or expired
        """
        key = (client_id, req_id)

        if key in self.cache:
            response, timestamp = self.cache[key]

            # Check if expired
            if time.time() - timestamp > self.ttl_seconds:
                del self.cache[key]
                return None

            # Move to end (most recently used)
            self.cache.move_to_end(key)
            return response

        return None

    def put(self, client_id: int, req_id: int, response: bytes):
        """Cache a response."""
        key = (client_id, req_id)

        # Remove oldest if at capacity
        if len(self.cache) >= self.max_size:
            self.cache.popitem(last=False)

        self.cache[key] = (response, time.time())

    def prune_expired(self):
        """Remove expired entries."""
        now = time.time()
        expired_keys = [
            key for key, (_, timestamp) in self.cache.items()
            if now - timestamp > self.ttl_seconds
        ]
        for key in expired_keys:
            del self.cache[key]


class MonitorRegistry:
    """Registry for monitoring clients."""

    def __init__(self):
        self.watchers: Dict[str, List[Tuple[tuple, int, int, float]]] = {}
        # facility -> [(client_addr, client_id, req_id, expiry_time)]

    def register(self, facility: str, client_addr: tuple, client_id: int, req_id: int, interval_seconds: int):
        """Register a client to monitor a facility."""
        if facility not in self.watchers:
            self.watchers[facility] = []

        expiry_time = time.time() + interval_seconds
        self.watchers[facility].append((client_addr, client_id, req_id, expiry_time))

    def get_watchers(self, facility: str) -> List[Tuple[tuple, int, int]]:
        """
        Get active watchers for a facility.

        Returns:
            List of (client_addr, client_id, req_id) tuples
        """
        if facility not in self.watchers:
            return []

        now = time.time()
        active = []
        expired = []

        for i, (client_addr, client_id, req_id, expiry_time) in enumerate(self.watchers[facility]):
            if now < expiry_time:
                active.append((client_addr, client_id, req_id))
            else:
                expired.append(i)

        # Remove expired (in reverse to maintain indices)
        for i in reversed(expired):
            del self.watchers[facility][i]

        return active

    def prune_expired(self):
        """Remove all expired watchers."""
        now = time.time()
        for facility in list(self.watchers.keys()):
            self.watchers[facility] = [
                entry for entry in self.watchers[facility]
                if entry[3] > now
            ]
            if not self.watchers[facility]:
                del self.watchers[facility]


class BookingServer:
    """UDP booking server."""

    def __init__(self, port: int, semantics: Semantics, loss_sim: LossSimulator):
        self.port = port
        self.semantics = semantics
        self.loss_sim = loss_sim

        self.booking_system = BookingSystem()
        self.duplicate_cache = DuplicateCache()
        self.monitor_registry = MonitorRegistry()

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('', port))

        self.stats = {
            'requests': 0,
            'duplicates': 0,
            'errors': 0,
        }

    def log(self, message: str):
        """Log with timestamp."""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        print(f"[{timestamp}] {message}", flush=True)

    def send_response(self, response: bytes, client_addr: tuple):
        """Send response with loss simulation."""
        if self.loss_sim.should_drop_response():
            self.log(f"  [LOSS] Dropping response to {client_addr}")
            return

        self.sock.sendto(response, client_addr)

    def broadcast_monitor_update(self, facility: str):
        """Send monitor updates to all watchers of a facility."""
        watchers = self.monitor_registry.get_watchers(facility)
        if not watchers:
            return

        # Get full week availability
        availability = self.booking_system.get_facility_availability(facility)

        self.log(f"  Broadcasting update to {len(watchers)} watchers of {facility}")

        for client_addr, client_id, req_id in watchers:
            response = build_monitor_update(client_id, req_id, self.semantics, facility, availability)
            self.send_response(response, client_addr)

    def handle_query(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle QUERY_AVAIL request."""
        facility, days = parse_query_request(payload)
        self.log(f"  QUERY {facility} days={days}")

        availability = self.booking_system.query_availability(facility, days)
        return build_query_response(msg.client_id, msg.req_id, msg.semantics, availability)

    def handle_book(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle BOOK request."""
        facility, start_mow, end_mow = parse_book_request(payload)

        from time_utils import format_interval
        self.log(f"  BOOK {facility} {format_interval(start_mow, end_mow)}")

        booking_id = self.booking_system.book(facility, start_mow, end_mow)
        self.log(f"    -> booking_id={booking_id}")

        # Broadcast to monitors
        self.broadcast_monitor_update(facility)

        return build_book_response(msg.client_id, msg.req_id, msg.semantics, booking_id)

    def handle_change(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle CHANGE request."""
        booking_id, offset_minutes = parse_change_request(payload)
        self.log(f"  CHANGE booking_id={booking_id} offset={offset_minutes}")

        new_start, new_end = self.booking_system.change(booking_id, offset_minutes)

        # Get facility for monitor update
        booking = self.booking_system.get_booking(booking_id)
        if booking:
            self.broadcast_monitor_update(booking.facility)

        from time_utils import format_interval
        self.log(f"    -> {format_interval(new_start, new_end)}")

        return build_change_response(msg.client_id, msg.req_id, msg.semantics, new_start, new_end)

    def handle_cancel(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle CANCEL request (idempotent)."""
        booking_id = parse_cancel_request(payload)
        self.log(f"  CANCEL booking_id={booking_id}")

        # Get facility before cancelling
        booking = self.booking_system.get_booking(booking_id)
        facility = booking.facility if booking else None

        cancelled = self.booking_system.cancel(booking_id)
        self.log(f"    -> {'cancelled' if cancelled else 'already cancelled'}")

        # Broadcast to monitors if booking existed
        if facility:
            self.broadcast_monitor_update(facility)

        return build_ok_response(msg.client_id, msg.req_id, msg.semantics)

    def handle_extend(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle EXTEND request (non-idempotent)."""
        booking_id, delta_minutes = parse_extend_request(payload)
        self.log(f"  EXTEND booking_id={booking_id} delta={delta_minutes}")

        new_end = self.booking_system.extend(booking_id, delta_minutes)

        # Get facility for monitor update
        booking = self.booking_system.get_booking(booking_id)
        if booking:
            self.broadcast_monitor_update(booking.facility)

        from time_utils import format_time
        self.log(f"    -> new_end={format_time(new_end)}")

        return build_extend_response(msg.client_id, msg.req_id, msg.semantics, new_end)

    def handle_monitor_register(self, msg: Message, payload: bytes, client_addr: tuple) -> bytes:
        """Handle MONITOR_REG request."""
        facility, interval_seconds = parse_monitor_request(payload)
        self.log(f"  MONITOR_REG {facility} interval={interval_seconds}s")

        # Register watcher
        self.monitor_registry.register(facility, client_addr, msg.client_id, msg.req_id, interval_seconds)

        # Send immediate update
        availability = self.booking_system.get_facility_availability(facility)
        update = build_monitor_update(msg.client_id, msg.req_id, msg.semantics, facility, availability)
        self.send_response(update, client_addr)

        return build_ok_response(msg.client_id, msg.req_id, msg.semantics)

    def handle_request(self, data: bytes, client_addr: tuple):
        """Handle incoming request."""
        self.stats['requests'] += 1

        try:
            # Apply receive loss simulation
            if self.loss_sim.should_drop_request():
                self.log(f"[LOSS] Dropping request from {client_addr}")
                return

            # Parse message
            msg, payload = Message.unpack(data)

            self.log(f"[REQ] op={OpCode(msg.op).name} client_id={msg.client_id:016x} req_id={msg.req_id} from {client_addr}")

            # At-most-once: check duplicate cache
            if self.semantics == Semantics.AT_MOST_ONCE:
                cached_response = self.duplicate_cache.get(msg.client_id, msg.req_id)
                if cached_response is not None:
                    self.stats['duplicates'] += 1
                    self.log(f"  [DUPLICATE] Re-sending cached response")
                    self.send_response(cached_response, client_addr)
                    return

            # Execute operation
            response = None

            try:
                if msg.op == OpCode.QUERY_AVAIL:
                    response = self.handle_query(msg, payload, client_addr)
                elif msg.op == OpCode.BOOK:
                    response = self.handle_book(msg, payload, client_addr)
                elif msg.op == OpCode.CHANGE:
                    response = self.handle_change(msg, payload, client_addr)
                elif msg.op == OpCode.CANCEL:
                    response = self.handle_cancel(msg, payload, client_addr)
                elif msg.op == OpCode.EXTEND:
                    response = self.handle_extend(msg, payload, client_addr)
                elif msg.op == OpCode.MONITOR_REG:
                    response = self.handle_monitor_register(msg, payload, client_addr)
                else:
                    raise ProtocolError(f"Unknown operation: {msg.op}")

            except BookingError as e:
                self.stats['errors'] += 1
                self.log(f"  [ERROR] BookingError: {e}")
                response = build_error_response(
                    msg.client_id, msg.req_id, msg.semantics,
                    ErrorCode.CONFLICT, str(e)
                )
            except TimeError as e:
                self.stats['errors'] += 1
                self.log(f"  [ERROR] TimeError: {e}")
                response = build_error_response(
                    msg.client_id, msg.req_id, msg.semantics,
                    ErrorCode.INVALID_TIME, str(e)
                )
            except ProtocolError as e:
                self.stats['errors'] += 1
                self.log(f"  [ERROR] ProtocolError: {e}")
                response = build_error_response(
                    msg.client_id, msg.req_id, msg.semantics,
                    ErrorCode.BAD_REQUEST, str(e)
                )

            # Cache response for at-most-once
            if self.semantics == Semantics.AT_MOST_ONCE and response:
                self.duplicate_cache.put(msg.client_id, msg.req_id, response)

            # Send response
            if response:
                self.send_response(response, client_addr)

        except ProtocolError as e:
            self.stats['errors'] += 1
            self.log(f"[ERROR] Protocol error from {client_addr}: {e}")
        except Exception as e:
            self.stats['errors'] += 1
            self.log(f"[ERROR] Unexpected error from {client_addr}: {e}")
            import traceback
            traceback.print_exc()

    def run(self):
        """Main server loop."""
        self.log(f"Server started on port {self.port}")
        self.log(f"Semantics: {Semantics(self.semantics).name}")
        self.log(f"Loss simulator: {self.loss_sim}")
        self.log("Ready to accept requests\n")

        last_prune = time.time()
        prune_interval = 60  # Prune every 60 seconds

        try:
            while True:
                # Prune expired entries periodically
                now = time.time()
                if now - last_prune > prune_interval:
                    self.duplicate_cache.prune_expired()
                    self.monitor_registry.prune_expired()
                    last_prune = now

                # Receive request
                self.sock.settimeout(1.0)  # Allow periodic pruning
                try:
                    data, client_addr = self.sock.recvfrom(65536)
                    self.handle_request(data, client_addr)
                except socket.timeout:
                    continue

        except KeyboardInterrupt:
            self.log("\nShutting down...")
            self.log(f"Stats: {self.stats}")
            self.log(f"Loss stats: {self.loss_sim.get_stats()}")


def main():
    parser = argparse.ArgumentParser(description='UDP Booking Server')
    parser.add_argument('--port', type=int, default=5000, help='Server port')
    parser.add_argument('--semantics', choices=['alo', 'amo'], default='alo',
                       help='Invocation semantics (alo=at-least-once, amo=at-most-once)')
    parser.add_argument('--loss', type=str, default='0,0',
                       help='Loss probabilities (e.g., "req=0.1,resp=0.2" or "0.1,0.2")')
    parser.add_argument('--seed', type=int, default=None, help='Random seed for loss simulator')

    args = parser.parse_args()

    # Parse semantics
    semantics = Semantics.AT_LEAST_ONCE if args.semantics == 'alo' else Semantics.AT_MOST_ONCE

    # Parse loss configuration
    try:
        req_prob, resp_prob = parse_loss_config(args.loss)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Create loss simulator
    loss_sim = LossSimulator(req_prob, resp_prob, args.seed)

    # Create and run server
    server = BookingServer(args.port, semantics, loss_sim)
    server.run()


if __name__ == '__main__':
    main()
