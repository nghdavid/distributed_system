# Quick Start Guide

## 5-Minute Demo

### 1. Run the Automated Experiments

```bash
cd /Users/nghdavid/Desktop/distributed_system
./run_experiments.sh
```

This will automatically run all experiments showing the difference between at-least-once and at-most-once semantics.

**Expected output**: Clear demonstration of anomalies with ALO vs correct behavior with AMO.

---

### 2. Manual Demonstration (Clearest Results)

#### Test At-Least-Once (Shows Anomaly)

```bash
# Terminal 1: Start server with ALO
python server.py --port 5001 --semantics alo

# Terminal 2: Run forced duplicate test
python experiment_extend_comparison.py alo
```

**Result**: Booking extended by **60 minutes** instead of 30 (ANOMALY) ❌

#### Test At-Most-Once (Shows Correctness)

```bash
# Terminal 1: Stop old server (Ctrl+C), start new server with AMO
python server.py --port 5001 --semantics amo

# Terminal 2: Run forced duplicate test
python experiment_extend_comparison.py amo
```

**Result**: Booking extended by exactly **30 minutes** (CORRECT) ✓

Look for `[DUPLICATE] Re-sending cached response` in server output!

---

### 3. Interactive Client Demo

```bash
# Terminal 1: Start server
python server.py --port 5001 --semantics amo

# Terminal 2: Start interactive client
python client.py --server-ip 127.0.0.1 --server-port 5001 --semantics amo
```

Try these operations:
1. **Query availability**: Check what's free
2. **Book**: Create a booking (note the ID)
3. **Extend**: Extend the booking
4. **Query again**: See the change
5. **Cancel**: Remove the booking

---

### 4. Test with Packet Loss

```bash
# Server with 30% response loss
python server.py --port 5001 --semantics amo --loss req=0,resp=0.3

# Client (will retry on timeout)
python client.py --server-ip 127.0.0.1 --server-port 5001 --semantics amo --loss 0,0
```

Watch the client retry when responses are lost, and observe that with AMO, duplicates are handled correctly!

---

## Understanding the Output

### Server Log - At-Least-Once (ALO)
```
[REQ] op=EXTEND client_id=abc123 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=abc123 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 12:00    <-- Duplicate executed again!
```

### Server Log - At-Most-Once (AMO)
```
[REQ] op=EXTEND client_id=abc123 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=abc123 req_id=2
  [DUPLICATE] Re-sending cached response    <-- Detected and prevented!
```

---

## Key Files

- **server.py** - UDP server (single-threaded, in-memory)
- **client.py** - Interactive CLI client
- **experiment_extend_comparison.py** - Best demo of ALO vs AMO
- **run_experiments.sh** - Automated test suite
- **EXPERIMENT_RESULTS.md** - Detailed analysis
- **README.md** - Full documentation

---

## Troubleshooting

### Port 5000 in use?
macOS Control Center uses port 5000. Scripts automatically use 5001 instead.

### Server won't start?
```bash
# Kill any existing servers
lsof -ti:5001 | xargs kill -9
```

### Client times out?
- Check server is running: `lsof -i:5001`
- Reduce loss probability: `--loss 0,0`
- Increase timeout: `--timeout 5.0`

---

## What to Observe

1. **ALO Anomaly**: Non-idempotent operations execute multiple times
2. **AMO Correctness**: Duplicate detection prevents re-execution
3. **Idempotent Safety**: Operations like CANCEL work correctly with both
4. **Retry Behavior**: Client automatically retries on timeout
5. **Cache Hits**: AMO server logs show `[DUPLICATE]` messages

---

## Next Steps

- Read **EXPERIMENT_RESULTS.md** for detailed analysis
- Read **README.md** for full documentation
- Modify loss probabilities to see different behaviors
- Try implementing new operations (e.g., SHORTEN booking)
- Add your own experiments

Enjoy exploring distributed systems semantics! 🚀
