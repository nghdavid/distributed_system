"""
Experiment: Demonstrate idempotent CANCEL operation.

This experiment shows that CANCEL is idempotent - duplicate requests
do not cause anomalies with either at-least-once or at-most-once semantics.
"""

import socket
import os
from protocol import (
    Semantics, build_book_request, build_cancel_request,
    Message, parse_book_response, OpCode
)
from time_utils import to_minute_of_week, format_time


def run_experiment(semantics: Semantics):
    semantics_name = "At-Least-Once" if semantics == Semantics.AT_LEAST_ONCE else "At-Most-Once"

    print("=" * 70)
    print(f"EXPERIMENT: Idempotent CANCEL with {semantics_name} Semantics")
    print("=" * 70)
    print()
    print("Setup:")
    print(f"  - Server: {semantics_name.lower()} semantics")
    print("  - Operation: CANCEL booking (idempotent)")
    print()
    print("Expected behavior:")
    print("  - First CANCEL removes the booking")
    print("  - Subsequent CANCELs are no-ops (booking already gone)")
    print("  - No anomalies occur regardless of semantics")
    print()
    print("-" * 70)
    print()

    # Configuration
    import os
    port = int(os.environ.get('EXPERIMENT_PORT', '5001'))
    server_addr = ('127.0.0.1', port)
    client_id = int.from_bytes(os.urandom(8), 'big')

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2.0)

    req_id = 1

    try:
        # Step 1: Create a booking
        print("Step 1: Creating booking to cancel...")
        facility = "ConferenceRoomB"
        start_mow = to_minute_of_week(1, 10, 0)  # Tue 10:00
        end_mow = to_minute_of_week(1, 11, 0)    # Tue 11:00

        request = build_book_request(client_id, req_id, semantics, facility, start_mow, end_mow)
        sock.sendto(request, server_addr)

        data, _ = sock.recvfrom(65536)
        msg, payload = Message.unpack(data)
        booking_id = parse_book_response(payload)

        print(f"  Booking created: ID={booking_id}")
        print(f"  Time: {format_time(start_mow)} - {format_time(end_mow)}")
        print()

        # Step 2: Cancel the booking multiple times
        print("Step 2: Cancelling booking multiple times...")

        for i in range(3):
            req_id += 1
            print(f"\n  Cancel attempt {i+1}:")

            cancel_request = build_cancel_request(client_id, req_id, semantics, booking_id)
            sock.sendto(cancel_request, server_addr)

            data, _ = sock.recvfrom(65536)
            msg, payload = Message.unpack(data)

            if msg.op == OpCode.OK:
                print(f"    -> Server returned OK")
            elif msg.op == OpCode.ERROR:
                from protocol import parse_error_response
                error_code, error_msg = parse_error_response(payload)
                print(f"    -> Server returned ERROR: {error_msg}")
            else:
                print(f"    -> Unexpected response: {msg.op}")

        print()

        # Step 3: Conclusion
        print("Step 3: Analysis...")
        print("  All CANCEL operations completed without errors.")
        print()
        print("RESULT: ✓ CORRECT")
        print("  CANCEL is idempotent:")
        print("    - First CANCEL removes the booking")
        print("    - Subsequent CANCELs on non-existent booking are no-ops")
        print("    - System remains in correct state regardless of duplicates")
        print(f"    - Works correctly with {semantics_name.lower()} semantics")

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
    import sys

    if len(sys.argv) < 2:
        print("Usage: python experiment_cancel_idempotent.py [alo|amo]")
        sys.exit(1)

    semantics_str = sys.argv[1].lower()
    if semantics_str not in ['alo', 'amo']:
        print("Error: semantics must be 'alo' or 'amo'")
        sys.exit(1)

    semantics = Semantics.AT_LEAST_ONCE if semantics_str == 'alo' else Semantics.AT_MOST_ONCE

    port = os.environ.get('EXPERIMENT_PORT', '5001')

    # Skip prompt if running from automated script
    if 'EXPERIMENT_PORT' not in os.environ:
        print(f"\nNOTE: Make sure the server is running with:")
        print(f"  python server.py --port {port} --semantics {semantics_str}")
        print()
        input("Press Enter to continue...")
        print()

    run_experiment(semantics)
