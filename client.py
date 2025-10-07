"""
UDP client for booking system.
Interactive CLI with support for all operations.
"""

import socket
import argparse
import sys
import time
import os
from datetime import datetime
from typing import Optional, List, Tuple

from protocol import (
    Message, OpCode, ErrorCode, Semantics, ProtocolError,
    build_query_request, build_book_request, build_change_request,
    build_cancel_request, build_extend_request, build_monitor_request,
    parse_error_response, parse_query_response, parse_book_response,
    parse_change_response, parse_extend_response, parse_monitor_update
)
from loss_simulator import LossSimulator, parse_loss_config
from time_utils import (
    parse_time_string, format_time, format_interval,
    to_minute_of_week, TimeError
)


class BookingClient:
    """UDP booking client."""

    def __init__(self, server_ip: str, server_port: int, semantics: Semantics,
                 loss_sim: LossSimulator, timeout: float = 2.0, max_retries: int = 5):
        self.server_ip = server_ip
        self.server_port = server_port
        self.server_addr = (server_ip, server_port)
        self.semantics = semantics
        self.loss_sim = loss_sim
        self.timeout = timeout
        self.max_retries = max_retries

        # Generate client ID
        self.client_id = int.from_bytes(os.urandom(8), 'big')
        self.next_req_id = 1

        # Create socket
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        self.stats = {
            'requests': 0,
            'retries': 0,
            'timeouts': 0,
            'errors': 0,
        }

    def log(self, message: str):
        """Log with timestamp."""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        print(f"[{timestamp}] {message}", flush=True)

    def get_next_req_id(self) -> int:
        """Get next request ID."""
        req_id = self.next_req_id
        self.next_req_id += 1
        return req_id

    def send_request(self, request: bytes) -> Optional[bytes]:
        """
        Send request with retries and return response.

        Returns:
            Response bytes, or None on timeout after all retries
        """
        self.stats['requests'] += 1

        current_timeout = self.timeout
        max_timeout = 10.0

        for attempt in range(self.max_retries):
            # Apply send loss simulation
            if self.loss_sim.should_drop_request():
                self.log(f"  [LOSS] Simulating request drop (attempt {attempt + 1})")
                # Still count as an attempt and wait for timeout
            else:
                # Send request
                self.sock.sendto(request, self.server_addr)

            # Wait for response
            self.sock.settimeout(current_timeout)

            try:
                data, addr = self.sock.recvfrom(65536)

                # Apply receive loss simulation
                if self.loss_sim.should_drop_response():
                    self.log(f"  [LOSS] Simulating response drop (attempt {attempt + 1})")
                    raise socket.timeout()

                return data

            except socket.timeout:
                self.stats['timeouts'] += 1

                if attempt < self.max_retries - 1:
                    self.stats['retries'] += 1
                    self.log(f"  [TIMEOUT] Retrying... (attempt {attempt + 2}/{self.max_retries})")
                    # Exponential backoff
                    current_timeout = min(current_timeout * 1.5, max_timeout)
                else:
                    self.log(f"  [TIMEOUT] Max retries reached")

        return None

    def query_availability(self, facility: str, days: List[int]):
        """Query facility availability."""
        req_id = self.get_next_req_id()
        self.log(f"[QUERY] facility={facility} days={days} req_id={req_id}")

        request = build_query_request(self.client_id, req_id, self.semantics, facility, days)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            availability = parse_query_response(payload)

            print(f"\nAvailability for {facility}:")
            for day in sorted(availability.keys()):
                intervals = availability[day]
                day_name = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][day]

                if intervals:
                    print(f"  {day_name}:")
                    for start_mow, end_mow in intervals:
                        print(f"    {format_interval(start_mow, end_mow)}")
                else:
                    print(f"  {day_name}: Fully booked")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def book(self, facility: str, start_mow: int, end_mow: int):
        """Book a facility."""
        req_id = self.get_next_req_id()
        self.log(f"[BOOK] facility={facility} interval={format_interval(start_mow, end_mow)} req_id={req_id}")

        request = build_book_request(self.client_id, req_id, self.semantics, facility, start_mow, end_mow)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            booking_id = parse_book_response(payload)
            print(f"\nBooking created successfully!")
            print(f"  Booking ID: {booking_id}")
            print(f"  Facility: {facility}")
            print(f"  Time: {format_interval(start_mow, end_mow)}")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def change(self, booking_id: int, offset_minutes: int):
        """Change a booking."""
        req_id = self.get_next_req_id()
        self.log(f"[CHANGE] booking_id={booking_id} offset={offset_minutes} req_id={req_id}")

        request = build_change_request(self.client_id, req_id, self.semantics, booking_id, offset_minutes)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            new_start, new_end = parse_change_response(payload)
            print(f"\nBooking changed successfully!")
            print(f"  Booking ID: {booking_id}")
            print(f"  New time: {format_interval(new_start, new_end)}")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def cancel(self, booking_id: int):
        """Cancel a booking."""
        req_id = self.get_next_req_id()
        self.log(f"[CANCEL] booking_id={booking_id} req_id={req_id}")

        request = build_cancel_request(self.client_id, req_id, self.semantics, booking_id)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            print(f"\nBooking {booking_id} cancelled successfully!")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def extend(self, booking_id: int, delta_minutes: int):
        """Extend a booking."""
        req_id = self.get_next_req_id()
        self.log(f"[EXTEND] booking_id={booking_id} delta={delta_minutes} req_id={req_id}")

        request = build_extend_request(self.client_id, req_id, self.semantics, booking_id, delta_minutes)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            new_end = parse_extend_response(payload)
            print(f"\nBooking extended successfully!")
            print(f"  Booking ID: {booking_id}")
            print(f"  New end time: {format_time(new_end)}")
            print(f"  Extended by: {delta_minutes} minutes")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def monitor(self, facility: str, interval_seconds: int):
        """Monitor a facility for changes."""
        req_id = self.get_next_req_id()
        self.log(f"[MONITOR] facility={facility} interval={interval_seconds}s req_id={req_id}")

        request = build_monitor_request(self.client_id, req_id, self.semantics, facility, interval_seconds)
        response_data = self.send_request(request)

        if not response_data:
            print("ERROR: Request timeout")
            return

        try:
            msg, payload = Message.unpack(response_data)

            if msg.op == OpCode.ERROR:
                error_code, error_msg = parse_error_response(payload)
                print(f"ERROR: {ErrorCode(error_code).name} - {error_msg}")
                self.stats['errors'] += 1
                return

            print(f"\nMonitoring {facility} for {interval_seconds} seconds...")
            print("Waiting for updates (press Ctrl+C to stop early)...\n")

            # Block and wait for monitor updates
            start_time = time.time()
            update_count = 0

            self.sock.settimeout(1.0)

            try:
                while time.time() - start_time < interval_seconds:
                    try:
                        data, addr = self.sock.recvfrom(65536)

                        # Apply receive loss simulation
                        if self.loss_sim.should_drop_response():
                            continue

                        update_msg, update_payload = Message.unpack(data)

                        if update_msg.op == OpCode.MONITOR_UPD:
                            update_count += 1
                            facility_name, availability = parse_monitor_update(update_payload)

                            timestamp = datetime.now().strftime('%H:%M:%S')
                            print(f"[{timestamp}] Update #{update_count} for {facility_name}:")

                            # Show summary of bookings per day
                            for day in range(7):
                                intervals = availability.get(day, [])
                                day_name = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][day]

                                if intervals:
                                    print(f"  {day_name}: {len(intervals)} free intervals")
                                else:
                                    print(f"  {day_name}: Fully booked")

                            print()

                    except socket.timeout:
                        continue

            except KeyboardInterrupt:
                print("\nMonitoring stopped by user")

            elapsed = time.time() - start_time
            print(f"\nMonitoring complete. Received {update_count} updates in {elapsed:.1f}s")

        except ProtocolError as e:
            print(f"ERROR: Protocol error - {e}")
            self.stats['errors'] += 1

    def print_menu(self):
        """Print interactive menu."""
        print("\n" + "=" * 60)
        print("UDP Booking System Client")
        print("=" * 60)
        print(f"Client ID: {self.client_id:016x}")
        print(f"Server: {self.server_ip}:{self.server_port}")
        print(f"Semantics: {Semantics(self.semantics).name}")
        print(f"Loss config: req={self.loss_sim.request_drop_prob:.2f}, resp={self.loss_sim.response_drop_prob:.2f}")
        print("-" * 60)
        print("1. Query availability")
        print("2. Book facility")
        print("3. Change booking")
        print("4. Cancel booking")
        print("5. Extend booking")
        print("6. Monitor facility")
        print("7. Show statistics")
        print("0. Exit")
        print("=" * 60)

    def run_interactive(self):
        """Run interactive CLI."""
        print("\nWelcome to the UDP Booking System!")

        try:
            while True:
                self.print_menu()
                choice = input("\nEnter choice: ").strip()

                if choice == '0':
                    print("\nGoodbye!")
                    break

                elif choice == '1':
                    # Query availability
                    facility = input("Enter facility name: ").strip()
                    days_str = input("Enter days (0-6, comma-separated, or 'all'): ").strip()

                    if days_str.lower() == 'all':
                        days = list(range(7))
                    else:
                        try:
                            days = [int(d.strip()) for d in days_str.split(',')]
                        except ValueError:
                            print("ERROR: Invalid day format")
                            continue

                    self.query_availability(facility, days)

                elif choice == '2':
                    # Book facility
                    facility = input("Enter facility name: ").strip()
                    start_str = input("Enter start time (e.g., 'Mon 13:30' or '0 13:30'): ").strip()
                    end_str = input("Enter end time (e.g., 'Mon 15:00' or '0 15:00'): ").strip()

                    try:
                        start_mow = parse_time_string(start_str)
                        end_mow = parse_time_string(end_str)
                        self.book(facility, start_mow, end_mow)
                    except TimeError as e:
                        print(f"ERROR: {e}")

                elif choice == '3':
                    # Change booking
                    try:
                        booking_id = int(input("Enter booking ID: ").strip())
                        offset = int(input("Enter offset in minutes (can be negative): ").strip())
                        self.change(booking_id, offset)
                    except ValueError:
                        print("ERROR: Invalid input")

                elif choice == '4':
                    # Cancel booking
                    try:
                        booking_id = int(input("Enter booking ID: ").strip())
                        self.cancel(booking_id)
                    except ValueError:
                        print("ERROR: Invalid booking ID")

                elif choice == '5':
                    # Extend booking
                    try:
                        booking_id = int(input("Enter booking ID: ").strip())
                        delta = int(input("Enter minutes to extend (must be positive): ").strip())
                        if delta <= 0:
                            print("ERROR: Delta must be positive")
                            continue
                        self.extend(booking_id, delta)
                    except ValueError:
                        print("ERROR: Invalid input")

                elif choice == '6':
                    # Monitor facility
                    facility = input("Enter facility name: ").strip()
                    try:
                        interval = int(input("Enter monitoring interval in seconds: ").strip())
                        self.monitor(facility, interval)
                    except ValueError:
                        print("ERROR: Invalid interval")

                elif choice == '7':
                    # Show statistics
                    print("\nClient Statistics:")
                    print(f"  Requests sent: {self.stats['requests']}")
                    print(f"  Retries: {self.stats['retries']}")
                    print(f"  Timeouts: {self.stats['timeouts']}")
                    print(f"  Errors: {self.stats['errors']}")
                    print("\nLoss Simulator:")
                    loss_stats = self.loss_sim.get_stats()
                    print(f"  Requests: {loss_stats['request_drops']}/{loss_stats['request_count']} dropped ({loss_stats['request_drop_rate']:.1%})")
                    print(f"  Responses: {loss_stats['response_drops']}/{loss_stats['response_count']} dropped ({loss_stats['response_drop_rate']:.1%})")

                else:
                    print("ERROR: Invalid choice")

        except KeyboardInterrupt:
            print("\n\nInterrupted. Goodbye!")

        except Exception as e:
            print(f"\nERROR: Unexpected error - {e}")
            import traceback
            traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(description='UDP Booking Client')
    parser.add_argument('--server-ip', type=str, default='127.0.0.1', help='Server IP address')
    parser.add_argument('--server-port', type=int, default=5000, help='Server port')
    parser.add_argument('--semantics', choices=['alo', 'amo'], default='alo',
                       help='Invocation semantics (alo=at-least-once, amo=at-most-once)')
    parser.add_argument('--loss', type=str, default='0,0',
                       help='Loss probabilities (e.g., "req=0.1,resp=0.2" or "0.1,0.2")')
    parser.add_argument('--timeout', type=float, default=2.0, help='Request timeout in seconds')
    parser.add_argument('--max-retries', type=int, default=5, help='Maximum retry attempts')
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

    # Create and run client
    client = BookingClient(args.server_ip, args.server_port, semantics, loss_sim, args.timeout, args.max_retries)
    client.run_interactive()


if __name__ == '__main__':
    main()
