"""
Experiment: Demonstrate non-idempotent EXTEND operation with at-least-once semantics.

This experiment shows that with at-least-once semantics and packet loss,
duplicate requests cause the EXTEND operation to be applied multiple times,
resulting in incorrect final state.
"""

import socket
import time
import os
from protocol import (
    Semantics, build_book_request, build_extend_request,
    Message, parse_book_response, parse_extend_response
)
from time_utils import to_minute_of_week, format_time


def run_experiment():
    print("=" * 70)
    print("EXPERIMENT: Non-Idempotent EXTEND with At-Least-Once Semantics")
    print("=" * 70)
    print()
    print("Setup:")
    print("  - Server: at-least-once semantics with 30% response loss")
    print("  - Client: will retry on timeout")
    print("  - Operation: EXTEND booking by 30 minutes")
    print()
    print("Expected behavior:")
    print("  - Server executes EXTEND on first request")
    print("  - Response is lost (simulated)")
    print("  - Client retries with same request")
    print("  - Server executes EXTEND again (NO duplicate detection)")
    print("  - Final booking is extended by 60 minutes instead of 30")
    print()
    print("-" * 70)
    print()

    # Configuration
    import os
    port = int(os.environ.get('EXPERIMENT_PORT', '5001'))
    server_addr = ('127.0.0.1', port)
    client_id = int.from_bytes(os.urandom(8), 'big')
    semantics = Semantics.AT_LEAST_ONCE

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2.0)

    req_id = 1

    try:
        # Step 1: Create a booking
        print("Step 1: Creating initial booking...")
        facility = "ConferenceRoomA"
        start_mow = to_minute_of_week(0, 14, 0)  # Mon 14:00
        end_mow = to_minute_of_week(0, 15, 0)    # Mon 15:00

        request = build_book_request(client_id, req_id, semantics, facility, start_mow, end_mow)

        # Retry initial BOOK if needed
        booking_id = None
        for attempt in range(5):
            sock.sendto(request, server_addr)
            try:
                data, _ = sock.recvfrom(65536)
                msg, payload = Message.unpack(data)
                booking_id = parse_book_response(payload)
                break
            except socket.timeout:
                if attempt < 4:
                    print(f"  Timeout on BOOK, retrying... (attempt {attempt + 2}/5)")
                    time.sleep(0.5)

        if booking_id is None:
            print("\nERROR: Failed to create initial booking after retries")
            return

        print(f"  Booking created: ID={booking_id}")
        print(f"  Initial time: {format_time(start_mow)} - {format_time(end_mow)} (60 minutes)")
        print()

        # Step 2: Extend booking with retries due to simulated loss
        print("Step 2: Extending booking by 30 minutes...")
        print("  Note: Server has 30% response loss configured")
        print()

        req_id += 1
        delta_minutes = 30
        extend_request = build_extend_request(client_id, req_id, semantics, booking_id, delta_minutes)

        attempt = 1
        max_attempts = 5
        final_end_mow = None

        while attempt <= max_attempts:
            print(f"  Attempt {attempt}: Sending EXTEND request...")

            sock.sendto(extend_request, server_addr)

            try:
                data, _ = sock.recvfrom(65536)
                msg, payload = Message.unpack(data)
                final_end_mow = parse_extend_response(payload)
                print(f"  Attempt {attempt}: Received response - new end time: {format_time(final_end_mow)}")
                break

            except socket.timeout:
                print(f"  Attempt {attempt}: Timeout (response lost or delayed)")
                attempt += 1
                if attempt <= max_attempts:
                    print(f"  Retrying...")
                    time.sleep(0.5)

        if final_end_mow is None:
            print("\nERROR: All attempts failed")
            return

        print()

        # Step 3: Analyze results
        print("Step 3: Analyzing results...")
        expected_end_mow = end_mow + delta_minutes
        actual_extension = final_end_mow - end_mow

        print(f"  Original end time: {format_time(end_mow)}")
        print(f"  Expected end time (after +30 min): {format_time(expected_end_mow)}")
        print(f"  Actual end time: {format_time(final_end_mow)}")
        print(f"  Actual extension: {actual_extension} minutes")
        print()

        if actual_extension > delta_minutes:
            print("RESULT: ❌ ANOMALY DETECTED")
            print(f"  The booking was extended by {actual_extension} minutes instead of {delta_minutes}!")
            print(f"  This happened because:")
            print(f"    1. First EXTEND request was processed by server")
            print(f"    2. Response was lost due to network simulation")
            print(f"    3. Client retried with same request")
            print(f"    4. Server processed EXTEND again (no duplicate detection)")
            print(f"    5. Booking was extended multiple times")
        else:
            print("RESULT: ✓ Correct (no duplicates encountered this run)")
            print("  Try running again - with 30% loss, duplicates may occur")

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
    import os
    port = os.environ.get('EXPERIMENT_PORT', '5001')

    # Skip prompt if running from automated script
    if 'EXPERIMENT_PORT' not in os.environ:
        print("\nNOTE: Make sure the server is running with:")
        print(f"  python server.py --port {port} --semantics alo --loss req=0,resp=0.3")
        print()
        input("Press Enter to continue...")
        print()

    run_experiment()
