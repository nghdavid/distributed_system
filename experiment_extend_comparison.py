"""
Direct comparison experiment: Run EXTEND multiple times to force duplicates.

This experiment explicitly forces duplicate execution by:
1. Creating a booking
2. Sending EXTEND request
3. Ignoring the first response
4. Sending EXTEND again (simulating retry after lost response)

This demonstrates the difference between ALO and AMO clearly.
"""

import socket
import os
import sys
from protocol import (
    Semantics, build_book_request, build_extend_request,
    Message, parse_book_response, parse_extend_response
)
from time_utils import to_minute_of_week, format_time


def run_comparison(semantics: Semantics, port: int = 5001):
    semantics_name = "At-Least-Once" if semantics == Semantics.AT_LEAST_ONCE else "At-Most-Once"

    print("=" * 70)
    print(f"FORCED DUPLICATE EXPERIMENT: {semantics_name}")
    print("=" * 70)
    print()
    print("This experiment forces duplicate EXTEND requests by:")
    print("  1. Creating a booking")
    print("  2. Sending EXTEND request")
    print("  3. Sending EXTEND request AGAIN with same (client_id, req_id)")
    print()
    print("-" * 70)
    print()

    # Configuration
    server_addr = ('127.0.0.1', port)
    client_id = int.from_bytes(os.urandom(8), 'big')

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2.0)

    req_id = 1

    try:
        # Step 1: Create a booking
        print("Step 1: Creating initial booking...")
        facility = "TestRoom"
        start_mow = to_minute_of_week(0, 10, 0)  # Mon 10:00
        end_mow = to_minute_of_week(0, 11, 0)    # Mon 11:00

        request = build_book_request(client_id, req_id, semantics, facility, start_mow, end_mow)
        sock.sendto(request, server_addr)

        data, _ = sock.recvfrom(65536)
        msg, payload = Message.unpack(data)
        booking_id = parse_book_response(payload)

        print(f"  Booking created: ID={booking_id}")
        print(f"  Initial time: {format_time(start_mow)} - {format_time(end_mow)}")
        print()

        # Step 2: Send EXTEND request TWICE with same req_id
        print("Step 2: Sending EXTEND request TWICE with same (client_id, req_id)...")
        req_id += 1
        delta_minutes = 30
        extend_request = build_extend_request(client_id, req_id, semantics, booking_id, delta_minutes)

        print(f"  Request: client_id={client_id:016x}, req_id={req_id}")
        print()

        # First send
        print("  Send #1:")
        sock.sendto(extend_request, server_addr)
        data, _ = sock.recvfrom(65536)
        msg, payload = Message.unpack(data)
        end_after_first = parse_extend_response(payload)
        print(f"    Response: new end time = {format_time(end_after_first)}")

        # Second send (simulating retry after timeout)
        print()
        print("  Send #2 (same request - simulating retry after timeout):")
        sock.sendto(extend_request, server_addr)
        data, _ = sock.recvfrom(65536)
        msg, payload = Message.unpack(data)
        end_after_second = parse_extend_response(payload)
        print(f"    Response: new end time = {format_time(end_after_second)}")

        print()
        print("-" * 70)
        print()

        # Step 3: Analyze
        print("Step 3: Analysis")
        print()
        print(f"  Original end time:          {format_time(end_mow)}")
        print(f"  After 1st EXTEND:           {format_time(end_after_first)}")
        print(f"  After 2nd EXTEND (retry):   {format_time(end_after_second)}")
        print()

        total_extension = end_after_second - end_mow
        print(f"  Total extension: {total_extension} minutes")
        print(f"  Expected extension: {delta_minutes} minutes")
        print()

        if end_after_first == end_after_second:
            print("RESULT: ✓ CORRECT")
            print(f"  Second request did NOT cause duplicate execution")
            print(f"  Booking extended by exactly {delta_minutes} minutes")
            if semantics == Semantics.AT_MOST_ONCE:
                print(f"  At-most-once duplicate detection worked correctly!")
            else:
                print(f"  Lucky! This time the duplicate didn't execute (may be due to timing)")
        else:
            print("RESULT: ❌ ANOMALY DETECTED")
            print(f"  Second request CAUSED duplicate execution!")
            print(f"  Booking extended by {total_extension} minutes instead of {delta_minutes}")
            if semantics == Semantics.AT_LEAST_ONCE:
                print(f"  This is expected with at-least-once semantics")
                print(f"  Each request was executed independently")
            else:
                print(f"  This should NOT happen with at-most-once - possible bug!")

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()

    finally:
        sock.close()

    print()
    print("=" * 70)
    print()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python experiment_extend_comparison.py [alo|amo]")
        print()
        print("Make sure server is running first:")
        print("  For ALO: python server.py --port 5001 --semantics alo")
        print("  For AMO: python server.py --port 5001 --semantics amo")
        sys.exit(1)

    semantics_str = sys.argv[1].lower()
    if semantics_str not in ['alo', 'amo']:
        print("Error: semantics must be 'alo' or 'amo'")
        sys.exit(1)

    semantics = Semantics.AT_LEAST_ONCE if semantics_str == 'alo' else Semantics.AT_MOST_ONCE
    port = int(os.environ.get('EXPERIMENT_PORT', '5001'))

    run_comparison(semantics, port)
