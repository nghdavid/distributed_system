# Distributed Booking System with UDP

A comprehensive implementation of a distributed facility booking system using UDP, demonstrating the differences between **at-least-once** and **at-most-once** invocation semantics.

## Features

- **Binary Wire Protocol**: Custom protocol with fixed header and variable payload using big-endian encoding
- **Two Invocation Semantics**:
  - **At-Least-Once (ALO)**: Simple retries without duplicate detection
  - **At-Most-Once (AMO)**: Duplicate detection using (client_id, request_id) cache
- **Configurable Packet Loss Simulation**: Test reliability under various network conditions
- **Rich Operations**:
  - Query facility availability
  - Book time slots
  - Change bookings (shift time)
  - Cancel bookings (idempotent)
  - Extend bookings (non-idempotent)
  - Monitor facility changes (server callbacks)
- **Time Model**: Week-based scheduling with minute-of-week granularity (0-10079)
- **Interactive CLI**: User-friendly client interface

## Architecture

### Components

1. **Protocol Layer** (`protocol.py`): Binary marshalling/unmarshalling for all message types
2. **Time Utilities** (`time_utils.py`): Conversion between human-readable times and minute-of-week
3. **Data Model** (`data_model.py`): Facility and booking management with interval operations
4. **Loss Simulator** (`loss_simulator.py`): Configurable packet loss for testing
5. **Server** (`server.py`): Single-process UDP server with duplicate detection
6. **Client** (`client.py`): Interactive CLI client with retry logic
7. **Experiments**: Scripts demonstrating semantic differences

### Wire Protocol

All messages have a 24-byte fixed header:

```
+--------+--------+--------+----------+
| VER(1) | OP(1)  |FLAGS(1)|  RSV(1)  |
+--------+--------+--------+----------+
|         CLIENT_ID (8 bytes)         |
+-----------------+-------------------+
|          REQ_ID (8 bytes)           |
+-----------------+-------------------+
|      PAYLOAD_LEN (4 bytes)          |
+-------------------------------------+
|          PAYLOAD (variable)         |
+-------------------------------------+
```

**Operations**:
- `QUERY_AVAIL (1)`: Query facility availability
- `BOOK (2)`: Create booking
- `CHANGE (3)`: Shift booking time
- `MONITOR_REG (4)`: Register for updates
- `MONITOR_UPD (5)`: Server-to-client update
- `CANCEL (6)`: Cancel booking
- `EXTEND (7)`: Extend booking duration
- `ERROR (254)`: Error response
- `OK (255)`: Success response

## Installation & Setup

### Requirements

- Python 3.7+
- Standard library only (no external dependencies)

### Quick Start

1. **Start the server**:

```bash
# At-least-once semantics with no loss
python server.py --port 5000 --semantics alo

# At-most-once semantics with 20% response loss
python server.py --port 5000 --semantics amo --loss req=0,resp=0.2
```

2. **Start the client**:

```bash
# Basic client
python client.py --server-ip 127.0.0.1 --server-port 5000 --semantics alo

# Client with packet loss simulation
python client.py --server-ip 127.0.0.1 --server-port 5000 --semantics amo --loss req=0.1,resp=0.1
```

## Usage Examples

### Server Options

```bash
python server.py \
  --port 5000 \
  --semantics amo \
  --loss "req=0.1,resp=0.2" \
  --seed 42
```

- `--port`: Server port (default: 5000)
- `--semantics`: `alo` (at-least-once) or `amo` (at-most-once)
- `--loss`: Loss probabilities (formats: "req=0.1,resp=0.2" or "0.1,0.2" or "0.1")
- `--seed`: Random seed for reproducibility

### Client Options

```bash
python client.py \
  --server-ip 127.0.0.1 \
  --server-port 5000 \
  --semantics amo \
  --loss "req=0.1,resp=0.1" \
  --timeout 2.0 \
  --max-retries 5
```

- `--server-ip`: Server IP address
- `--server-port`: Server port
- `--semantics`: `alo` or `amo`
- `--loss`: Client-side loss simulation
- `--timeout`: Request timeout in seconds
- `--max-retries`: Maximum retry attempts

### Interactive Client Menu

Once the client starts, you'll see an interactive menu:

```
1. Query availability
2. Book facility
3. Change booking
4. Cancel booking
5. Extend booking
6. Monitor facility
7. Show statistics
0. Exit
```

### Example Session

```
Enter choice: 1
Enter facility name: ConferenceRoomA
Enter days (0-6, comma-separated, or 'all'): 0,1,2

Availability for ConferenceRoomA:
  Mon:
    Mon 00:00 - Mon 14:00
    Mon 16:00 - Tue 00:00
  Tue:
    Tue 00:00 - Wed 00:00
  Wed:
    Wed 00:00 - Thu 00:00

Enter choice: 2
Enter facility name: ConferenceRoomA
Enter start time (e.g., 'Mon 13:30' or '0 13:30'): Mon 14:00
Enter end time (e.g., 'Mon 15:00' or '0 15:00'): Mon 15:30

Booking created successfully!
  Booking ID: 1
  Facility: ConferenceRoomA
  Time: Mon 14:00 - Mon 15:30

Enter choice: 5
Enter booking ID: 1
Enter minutes to extend (must be positive): 30

Booking extended successfully!
  Booking ID: 1
  New end time: Mon 16:00
  Extended by: 30 minutes
```

## Time Format

The system uses a **minute-of-week** model:
- Monday 00:00 = 0
- Sunday 23:59 = 10079
- Total: 7 days × 24 hours × 60 minutes = 10,080 minutes

**Supported time input formats**:
- Day name: `Mon 13:30`, `Tue 09:00`
- Day number: `0 13:30` (0=Mon, 6=Sun)

## Experiments

### Running Automated Experiments

```bash
./run_experiments.sh
```

This script runs a series of experiments demonstrating the key differences between at-least-once and at-most-once semantics.

### Manual Experiments

#### Experiment 1: Non-Idempotent EXTEND with At-Least-Once

```bash
# Terminal 1: Start server with response loss
python server.py --port 5000 --semantics alo --loss req=0,resp=0.3

# Terminal 2: Run experiment
python experiment_extend_alo.py
```

**Expected Result**: ❌ Anomaly - booking extended multiple times due to retries

#### Experiment 2: Non-Idempotent EXTEND with At-Most-Once

```bash
# Terminal 1: Start server with response loss
python server.py --port 5000 --semantics amo --loss req=0,resp=0.3

# Terminal 2: Run experiment
python experiment_extend_amo.py
```

**Expected Result**: ✓ Correct - booking extended exactly once despite retries

#### Experiment 3: Idempotent CANCEL

```bash
# Terminal 1: Start server
python server.py --port 5000 --semantics alo

# Terminal 2: Run experiment
python experiment_cancel_idempotent.py alo
```

**Expected Result**: ✓ Correct - idempotent operations work correctly with both semantics

## Key Findings

### At-Least-Once Semantics

**Pros**:
- Simple implementation
- No server state required for duplicate detection
- Works well for idempotent operations

**Cons**:
- **Non-idempotent operations are unsafe** (e.g., EXTEND)
- Duplicate requests cause repeated side effects
- Unsuitable for operations like "add money" or "extend time"

### At-Most-Once Semantics

**Pros**:
- **Safe for non-idempotent operations**
- Duplicate detection via (client_id, request_id) cache
- Cached responses ensure consistent results

**Cons**:
- Requires server memory for cache
- Cache management (TTL, LRU eviction)
- Slightly more complex implementation

### Operation Idempotency

| Operation | Idempotent? | Safe with ALO? |
|-----------|-------------|----------------|
| QUERY     | ✓ Yes       | ✓ Yes          |
| BOOK      | ✗ No*       | ⚠️ Depends     |
| CHANGE    | ✗ No*       | ⚠️ Depends     |
| CANCEL    | ✓ Yes       | ✓ Yes          |
| EXTEND    | ✗ No        | ❌ No          |
| MONITOR   | ✓ Yes       | ✓ Yes          |

\* BOOK and CHANGE may be safe if they check for conflicts, but EXTEND accumulates changes.

## Implementation Details

### Duplicate Detection (At-Most-Once)

The server maintains a cache mapping `(client_id, req_id) -> response_bytes`:

1. Client sends request with unique (client_id, req_id)
2. Server checks cache for this key
3. If **cache hit**: re-send cached response (no execution)
4. If **cache miss**: execute operation, cache response, send response
5. Client retries use **same** (client_id, req_id)

**Cache Management**:
- LRU eviction with configurable max size (default: 10,000 entries)
- TTL-based expiration (default: 600 seconds)
- Periodic pruning of expired entries

### Monitor Functionality

Clients can register to receive automatic updates when a facility changes:

1. Client sends `MONITOR_REG(facility, interval_seconds)`
2. Server registers client with expiry time
3. Server immediately sends current availability
4. On any change (BOOK/CHANGE/CANCEL/EXTEND), server broadcasts update to all active watchers
5. Client blocks and receives `MONITOR_UPD` messages until interval expires

### Loss Simulation

Both client and server can simulate packet loss independently:

```python
# Drop 10% of outgoing requests, 20% of incoming responses
loss_sim = LossSimulator(request_drop_prob=0.1, response_drop_prob=0.2, seed=42)
```

This enables testing of:
- Retry behavior
- Timeout handling
- Duplicate request scenarios
- Cache effectiveness

## Project Structure

```
distributed_system/
├── README.md
├── protocol.py                      # Wire protocol definitions
├── time_utils.py                    # Time conversion utilities
├── data_model.py                    # Booking system data model
├── loss_simulator.py                # Packet loss simulation
├── server.py                        # UDP server
├── client.py                        # Interactive UDP client
├── experiment_extend_alo.py         # Experiment: ALO + EXTEND
├── experiment_extend_amo.py         # Experiment: AMO + EXTEND
├── experiment_cancel_idempotent.py  # Experiment: Idempotent CANCEL
└── run_experiments.sh               # Automated experiment runner
```

## Testing

### Unit Tests

Run basic functionality tests:

```python
# Test time conversions
from time_utils import to_minute_of_week, from_minute_of_week, format_time

mow = to_minute_of_week(0, 14, 30)  # Mon 14:30
print(f"Minute of week: {mow}")      # 870
print(f"Formatted: {format_time(mow)}")  # Mon 14:30

# Test interval operations
from data_model import BookingSystem

bs = BookingSystem()
booking_id = bs.book("RoomA", 0, 60)  # Book first hour of week
print(f"Booking ID: {booking_id}")

# Test extend
new_end = bs.extend(booking_id, 30)
print(f"Extended to minute {new_end}")
```

### Integration Tests

1. Start server with known semantics
2. Send operations via client
3. Verify correct behavior with/without packet loss
4. Check duplicate detection (AMO) vs duplicate execution (ALO)

## Troubleshooting

### Server won't start

```
OSError: [Errno 48] Address already in use
```

**Solution**: Another process is using the port. Kill it or use a different port:

```bash
lsof -ti:5000 | xargs kill -9
# or
python server.py --port 5001
```

### Client timeouts

**Symptoms**: All requests timeout

**Solutions**:
1. Check server is running: `lsof -i :5000`
2. Check firewall settings
3. Reduce loss probabilities
4. Increase client timeout: `--timeout 5.0`
5. Check server IP/port configuration

### Experiments show no anomalies

**Cause**: Packet loss probability too low or unlucky randomness

**Solutions**:
1. Increase response loss: `--loss req=0,resp=0.5`
2. Run experiment multiple times
3. Use fixed seed for reproducibility: `--seed 42`

## Performance Considerations

### Server Capacity

- Single-threaded event loop
- Can handle ~10,000 requests/second (local)
- Memory usage scales with:
  - Number of bookings: O(N)
  - Duplicate cache: O(C) where C ≤ max_cache_size
  - Monitor registry: O(W) where W = active watchers

### Network Limits

- UDP datagram max size: 65,535 bytes
- Protocol max payload: 65,000 bytes
- Large QUERY responses may exceed limits (use day filtering)

### Scalability

Current limitations for production:
- Single server (no replication)
- No persistent storage
- No authentication
- No rate limiting

## Future Enhancements

- [ ] Persistent storage (SQLite/PostgreSQL)
- [ ] Multi-server with consensus (Raft/Paxos)
- [ ] Authentication and authorization
- [ ] Encryption (DTLS)
- [ ] Rate limiting per client
- [ ] Metrics and monitoring (Prometheus)
- [ ] Recurring bookings
- [ ] Booking conflicts with partial overlap resolution
- [ ] REST API gateway for HTTP clients

## License

MIT License - See individual files for details.

## References

- [UDP Protocol (RFC 768)](https://tools.ietf.org/html/rfc768)
- [RPC Semantics](https://en.wikipedia.org/wiki/Remote_procedure_call#Semantics)
- [Distributed Systems Course Notes](https://www.distributedsystemscourse.com/)

## Contact

For questions or issues, please open an issue on GitHub.
