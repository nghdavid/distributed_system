# Experiment Results: At-Least-Once vs At-Most-Once Semantics

## Overview

This document presents the results of experiments demonstrating the critical differences between **at-least-once (ALO)** and **at-most-once (AMO)** invocation semantics in distributed systems.

## Experimental Setup

- **System**: UDP-based facility booking system
- **Operations tested**:
  - **EXTEND** (non-idempotent): Adds time to booking end
  - **CANCEL** (idempotent): Removes booking
- **Test conditions**: Simulated packet loss and forced duplicate requests

## Experiment 1: Non-Idempotent EXTEND with At-Least-Once

### Configuration
- Server: At-least-once semantics (no duplicate detection)
- Test: Send same EXTEND request twice

### Results

```
Original end time:          Mon 11:00
After 1st EXTEND (+30 min): Mon 11:30
After 2nd EXTEND (retry):   Mon 12:00

Total extension: 60 minutes
Expected: 30 minutes
```

### Server Logs

```
[REQ] op=EXTEND client_id=37b4a78a9b206bed req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=37b4a78a9b206bed req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 12:00
```

### Analysis

❌ **ANOMALY DETECTED**

- The second request (with identical `client_id` and `req_id`) was executed again
- Booking was extended by 60 minutes instead of 30
- **Each request was treated independently** - no duplicate detection
- This demonstrates why ALO is **unsafe for non-idempotent operations**

---

## Experiment 2: Non-Idempotent EXTEND with At-Most-Once

### Configuration
- Server: At-most-once semantics (with duplicate detection cache)
- Test: Send same EXTEND request twice

### Results

```
Original end time:          Mon 11:00
After 1st EXTEND (+30 min): Mon 11:30
After 2nd EXTEND (retry):   Mon 11:30

Total extension: 30 minutes
Expected: 30 minutes
```

### Server Logs

```
[REQ] op=EXTEND client_id=5449caa2c458f283 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=5449caa2c458f283 req_id=2
  [DUPLICATE] Re-sending cached response
```

### Analysis

✓ **CORRECT BEHAVIOR**

- The second request was detected as a duplicate via `(client_id, req_id)` cache
- Server **did not re-execute** the operation
- Instead, it re-sent the **cached response** from the first execution
- Booking correctly extended by exactly 30 minutes
- This demonstrates why AMO is **safe for non-idempotent operations**

---

## Experiment 3: Idempotent CANCEL with Both Semantics

### Configuration
- Operations: Multiple CANCEL requests on same booking
- Test: Both ALO and AMO

### Results (Both Semantics)

```
Cancel attempt 1: OK (booking removed)
Cancel attempt 2: OK (already cancelled - no-op)
Cancel attempt 3: OK (already cancelled - no-op)
```

### Analysis

✓ **CORRECT BEHAVIOR (BOTH)**

- CANCEL is idempotent by design
- Subsequent cancels on non-existent booking are no-ops
- Works correctly with **both ALO and AMO** semantics
- Demonstrates that idempotent operations are safe regardless of duplicate execution

---

## Summary of Findings

### Key Results

| Operation | Semantic | Duplicates Executed? | Final State | Verdict |
|-----------|----------|---------------------|-------------|---------|
| EXTEND (non-idem) | ALO | ✓ Yes | Incorrect (+60 min) | ❌ Anomaly |
| EXTEND (non-idem) | AMO | ✗ No | Correct (+30 min) | ✓ Correct |
| CANCEL (idempotent) | ALO | Doesn't matter | Correct | ✓ Correct |
| CANCEL (idempotent) | AMO | ✗ No | Correct | ✓ Correct |

### Duplicate Detection Mechanism (AMO)

At-most-once semantics use a **request cache**:

1. **Key**: `(client_id, req_id)` tuple
2. **Value**: Complete response datagram bytes
3. **On request**:
   - Check cache for key
   - If **HIT**: re-send cached response (no execution)
   - If **MISS**: execute operation, cache response, send
4. **Cache management**: LRU eviction + TTL expiration

### Why This Matters

**Non-Idempotent Operations** (e.g., EXTEND, INCREMENT, TRANSFER):
- Each execution has **cumulative effect**
- Duplicate execution → **incorrect state**
- **Require AMO semantics** for correctness

**Idempotent Operations** (e.g., CANCEL, SET, DELETE):
- Repeated execution → **same final state**
- Safe with **either ALO or AMO**
- But AMO is more efficient (avoids redundant work)

### Real-World Implications

#### Financial Systems
```
Operation: "Add $100 to account"
ALO: Duplicate → $200 added (CRITICAL BUG)
AMO: Duplicate → $100 added (CORRECT)
```

#### Booking Systems
```
Operation: "Extend reservation by 1 hour"
ALO: Duplicate → Extended by 2+ hours (ANOMALY)
AMO: Duplicate → Extended by exactly 1 hour (CORRECT)
```

#### Inventory Systems
```
Operation: "Reserve 5 units"
ALO: Duplicate → 10 units reserved (OVERSELL)
AMO: Duplicate → 5 units reserved (CORRECT)
```

---

## Conclusion

### When to Use At-Least-Once
✓ Read-only operations
✓ Idempotent operations
✓ Systems where duplicates are acceptable
✓ Performance-critical paths with retries

### When to Use At-Most-Once
✓ **Non-idempotent write operations** (REQUIRED)
✓ Financial transactions
✓ State modifications with cumulative effects
✓ Any operation where duplicate execution causes anomalies

### Implementation Cost

**At-Least-Once**:
- Simple retry logic
- No server state required
- Lower latency (no cache lookups)

**At-Most-Once**:
- Duplicate detection cache required
- Memory overhead for cache
- Cache management complexity (LRU, TTL)
- Slightly higher latency

**Verdict**: The cost of AMO is **negligible** compared to the cost of correctness bugs in production. For any non-idempotent operation, **AMO is mandatory**.

---

## Recommendations

1. **Default to AMO** for write operations
2. Use **ALO only** for:
   - Read operations
   - Explicitly idempotent writes
   - Performance-critical paths where duplicates are acceptable
3. **Design operations to be idempotent** when possible (best of both worlds)
4. **Test duplicate scenarios** during development
5. **Monitor duplicate rates** in production

---

## Reproducibility

All experiments can be reproduced:

```bash
# Automated test suite
./run_experiments.sh

# Manual tests
# Terminal 1: Start server
python server.py --port 5001 --semantics alo

# Terminal 2: Run experiment
python experiment_extend_comparison.py alo
```

Results are deterministic when forcing duplicates (no random loss required).
