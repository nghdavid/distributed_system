# Command Reference

Quick reference for all commands in the distributed booking system.

---

## Server Commands

### Basic Server

```bash
# Default: at-least-once, no loss, port 5000
python server.py

# Specify port
python server.py --port 5001

# At-most-once semantics
python server.py --semantics amo

# With packet loss (30% response loss)
python server.py --loss req=0,resp=0.3

# Complete example
python server.py --port 5001 --semantics amo --loss req=0.1,resp=0.2 --seed 42
```

### Server Options

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--port` | 1-65535 | 5000 | Server port |
| `--semantics` | alo, amo | alo | Invocation semantics |
| `--loss` | See below | 0,0 | Packet loss probabilities |
| `--seed` | integer | None | Random seed |

**Loss Format**:
- `req=0.1,resp=0.2` - 10% request, 20% response
- `0.1,0.2` - Same as above
- `0.3` - 30% for both

---

## Client Commands

### Interactive Client

```bash
# Default: connect to localhost:5000, at-least-once
python client.py

# Connect to specific server
python client.py --server-ip 192.168.1.100 --server-port 5001

# Use at-most-once semantics
python client.py --semantics amo

# With client-side packet loss simulation
python client.py --loss req=0.1,resp=0.1

# Complete example
python client.py --server-ip 127.0.0.1 --server-port 5001 --semantics amo --timeout 5.0 --max-retries 10
```

### Client Options

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--server-ip` | IP address | 127.0.0.1 | Server IP |
| `--server-port` | 1-65535 | 5000 | Server port |
| `--semantics` | alo, amo | alo | Invocation semantics |
| `--loss` | See above | 0,0 | Client-side loss simulation |
| `--timeout` | seconds | 2.0 | Request timeout |
| `--max-retries` | integer | 5 | Max retry attempts |
| `--seed` | integer | None | Random seed |

### Client Menu

Once client starts, interactive menu:

```
1. Query availability       - Check free time slots
2. Book facility           - Create new booking
3. Change booking          - Shift booking time
4. Cancel booking          - Remove booking (idempotent)
5. Extend booking          - Add time to end (non-idempotent)
6. Monitor facility        - Subscribe to updates
7. Show statistics         - Display client stats
0. Exit                    - Quit client
```

---

## Experiment Commands

### Automated Suite

```bash
# Run all experiments automatically
./run_experiments.sh
```

This runs:
1. ALO + EXTEND (shows anomaly)
2. AMO + EXTEND (shows correctness)
3. ALO + CANCEL (idempotent, works)
4. AMO + CANCEL (idempotent, works)

### Individual Experiments

#### Forced Duplicate Test (Best Demo)

```bash
# Start server
python server.py --port 5001 --semantics alo

# Run experiment (new terminal)
python experiment_extend_comparison.py alo

# Stop server, start AMO server
python server.py --port 5001 --semantics amo

# Run experiment
python experiment_extend_comparison.py amo
```

#### EXTEND with Packet Loss

```bash
# Start server with 30% response loss
python server.py --port 5001 --semantics alo --loss req=0,resp=0.3

# Run experiment
python experiment_extend_alo.py

# Or with AMO
python server.py --port 5001 --semantics amo --loss req=0,resp=0.3
python experiment_extend_amo.py
```

#### Idempotent CANCEL Test

```bash
# Start server
python server.py --port 5001 --semantics alo

# Run experiment
python experiment_cancel_idempotent.py alo

# Or with AMO
python server.py --port 5001 --semantics amo
python experiment_cancel_idempotent.py amo
```

---

## Utility Commands

### Check Port Availability

```bash
# Check if port is in use
lsof -i :5000

# Check specific port
lsof -i :5001

# Kill process using port
lsof -ti:5001 | xargs kill -9
```

### Server Management

```bash
# Start server in background
python server.py --port 5001 &

# Save PID
SERVER_PID=$!

# Stop server
kill $SERVER_PID

# Force kill
kill -9 $SERVER_PID

# Kill all Python servers
pkill -f "python server.py"
```

### View Logs

```bash
# Run server with log file
python server.py > server.log 2>&1 &

# Tail logs
tail -f server.log

# Filter for errors
grep ERROR server.log

# Filter for duplicates (AMO only)
grep DUPLICATE server.log
```

---

## Time Format

When entering times in the client:

```bash
# Day name + time (case insensitive)
Mon 14:30
Tuesday 09:00
WED 17:45

# Day number (0-6) + time
0 14:30   # Monday 14:30
1 09:00   # Tuesday 09:00
6 17:45   # Sunday 17:45
```

Days:
- 0 = Monday
- 1 = Tuesday
- 2 = Wednesday
- 3 = Thursday
- 4 = Friday
- 5 = Saturday
- 6 = Sunday

---

## Example Workflows

### Basic Booking Flow

```bash
# Terminal 1: Start server
python server.py --port 5001 --semantics amo

# Terminal 2: Start client
python client.py --server-port 5001 --semantics amo

# In client:
# 1. Choose option 2 (Book)
#    Facility: ConferenceRoom
#    Start: Mon 14:00
#    End: Mon 16:00
#    -> Note the booking ID (e.g., 1)
#
# 2. Choose option 5 (Extend)
#    Booking ID: 1
#    Minutes: 30
#    -> Booking now ends at 16:30
#
# 3. Choose option 1 (Query)
#    Facility: ConferenceRoom
#    Days: 0
#    -> See booking is now 14:00-16:30
```

### Testing Packet Loss

```bash
# Terminal 1: Server with heavy loss
python server.py --port 5001 --semantics amo --loss req=0.2,resp=0.3

# Terminal 2: Client (watch retries)
python client.py --server-port 5001 --semantics amo --timeout 3.0

# Try booking - you'll see retry messages
# Check statistics (option 7) to see retry counts
```

### Monitor Facility Changes

```bash
# Terminal 1: Server
python server.py --port 5001 --semantics amo

# Terminal 2: Client 1 (monitoring)
python client.py --server-port 5001 --semantics amo
# Choose option 6 (Monitor)
# Facility: TestRoom
# Interval: 60 (seconds)
# -> Client will block and wait for updates

# Terminal 3: Client 2 (making changes)
python client.py --server-port 5001 --semantics amo
# Book TestRoom -> Client 1 receives update!
# Extend booking -> Client 1 receives update!
# Cancel booking -> Client 1 receives update!
```

---

## Troubleshooting Commands

### Port Already in Use

```bash
# Find what's using the port
lsof -i :5000

# If it's Control Center (macOS), use different port
python server.py --port 5001

# Or kill the process
lsof -ti:5000 | xargs kill -9
```

### Test Basic Connectivity

```bash
# Start server
python server.py --port 5001 --semantics alo --loss 0,0

# Quick test (Python)
python -c "
import socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)
from protocol import build_query_request, Semantics
req = build_query_request(12345, 1, Semantics.AT_LEAST_ONCE, 'Test', [0])
sock.sendto(req, ('127.0.0.1', 5001))
data, _ = sock.recvfrom(65536)
print('✓ Server is responding')
"
```

### Check System

```bash
# Verify all Python files are present
ls *.py

# Quick import test
python -c "
import protocol
import time_utils
import data_model
import loss_simulator
import server
import client
print('✓ All modules import successfully')
"

# Run verification tests
python -c "exec(open('PROJECT_SUMMARY.md').read().split('```python')[1].split('```')[0])"
```

---

## Environment Variables

Used by experiments:

```bash
# Set port for experiments
export EXPERIMENT_PORT=5001

# Run experiment (will use port 5001)
python experiment_extend_comparison.py alo
```

---

## Quick Commands Summary

```bash
# Most common commands

# Start AMO server (recommended)
python server.py --port 5001 --semantics amo

# Start client
python client.py --server-port 5001 --semantics amo

# Best experiment (forced duplicates)
python experiment_extend_comparison.py alo  # See anomaly
python experiment_extend_comparison.py amo  # See correct behavior

# Run all experiments
./run_experiments.sh

# Clean up
lsof -ti:5001 | xargs kill -9
```

---

For more details, see:
- **QUICKSTART.md** - 5-minute quick start
- **README.md** - Full documentation
- **VISUAL_COMPARISON.md** - Visual explanation of ALO vs AMO
