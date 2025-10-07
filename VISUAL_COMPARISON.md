# Visual Comparison: At-Least-Once vs At-Most-Once

## The Problem: Duplicate Requests

In distributed systems, network failures cause clients to retry requests. Without proper handling, the same request may be processed multiple times.

```
Client                          Server
   |                               |
   |---- EXTEND +30min (req#1) --->| Execute: End = 11:00 + 30 = 11:30
   |                               | Send response...
   |   X <---- Response dropped    |
   |  (timeout)                    |
   |---- EXTEND +30min (req#1) --->| ??? What happens now?
   |                               |
```

**Question**: Should the server execute the request again?

---

## Scenario: Extend Booking by 30 Minutes

### Initial State
```
Booking: Mon 10:00 - Mon 11:00 (60 minutes)
Operation: EXTEND +30 minutes
Expected Result: Mon 10:00 - Mon 11:30 (90 minutes)
```

---

## At-Least-Once Semantics

### How It Works
```
Client                          Server (No Duplicate Detection)
   |                               |
   |---- EXTEND +30min (req#2) --->| Cache? NO
   |                               | Execute: end = 11:00 + 30 = 11:30
   |<--- Response: end=11:30 ------|
   |  X  (packet lost)             |
   |                               |
   |---- EXTEND +30min (req#2) --->| Cache? NO
   |                               | Execute AGAIN: end = 11:30 + 30 = 12:00
   |<--- Response: end=12:00 ------|
   |                               |
```

### Result
```
❌ WRONG!

Initial:  Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━ Mon 11:00

Expected: Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━━━━━━━ Mon 11:30
                                            ↑ +30 min

Actual:   Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ Mon 12:00
                                                   ↑ +60 min (WRONG!)

Booking extended TWICE: 60 minutes instead of 30
```

### Server Log
```
[REQ] op=EXTEND client_id=abc123 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=abc123 req_id=2    <-- Same req_id!
  EXTEND booking_id=1 delta=30                <-- Executed again!
    -> new_end=Mon 12:00                      <-- Wrong!
```

---

## At-Most-Once Semantics

### How It Works
```
Client                          Server (With Duplicate Detection)
   |                               |
   |---- EXTEND +30min (req#2) --->| Cache[abc123,2]? MISS
   |                               | Execute: end = 11:00 + 30 = 11:30
   |                               | Cache[(abc123,2)] = response
   |<--- Response: end=11:30 ------|
   |  X  (packet lost)             |
   |                               |
   |---- EXTEND +30min (req#2) --->| Cache[abc123,2]? HIT!
   |                               | [DUPLICATE] Re-send cached response
   |<--- Response: end=11:30 ------| (NO re-execution)
   |                               |
```

### Result
```
✓ CORRECT!

Initial:  Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━ Mon 11:00

Expected: Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━━━━━━━ Mon 11:30
                                            ↑ +30 min

Actual:   Mon 10:00 ━━━━━━━━━━━━━━━━━━━━━━━━━━━ Mon 11:30
                                            ↑ +30 min (CORRECT!)

Booking extended ONCE: exactly 30 minutes
```

### Server Log
```
[REQ] op=EXTEND client_id=abc123 req_id=2
  EXTEND booking_id=1 delta=30
    -> new_end=Mon 11:30

[REQ] op=EXTEND client_id=abc123 req_id=2    <-- Same req_id!
  [DUPLICATE] Re-sending cached response      <-- Detected!
                                              <-- NOT executed again!
```

---

## Side-by-Side Comparison

```
┌─────────────────────────────────────────────────────────────────────┐
│                       AT-LEAST-ONCE                                 │
├─────────────────────────────────────────────────────────────────────┤
│ Request 1: EXTEND +30 min                                           │
│   Server: 11:00 + 30 = 11:30 ✓                                     │
│   Response: 11:30 (lost)                                            │
│                                                                     │
│ Request 2: EXTEND +30 min (same req_id)                            │
│   Server: 11:30 + 30 = 12:00 ✗ DUPLICATE EXECUTION                │
│   Response: 12:00                                                   │
│                                                                     │
│ Final State: 12:00 (60 min extension) ❌ WRONG                     │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                       AT-MOST-ONCE                                  │
├─────────────────────────────────────────────────────────────────────┤
│ Request 1: EXTEND +30 min                                           │
│   Server: 11:00 + 30 = 11:30 ✓                                     │
│   Cache: (client_id=abc, req_id=2) -> 11:30                        │
│   Response: 11:30 (lost)                                            │
│                                                                     │
│ Request 2: EXTEND +30 min (same req_id)                            │
│   Server: [DUPLICATE DETECTED] Re-send cached response ✓           │
│   Response: 11:30 (from cache, no re-execution)                    │
│                                                                     │
│ Final State: 11:30 (30 min extension) ✅ CORRECT                   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Real-World Examples

### Example 1: Bank Transfer

```
Operation: Transfer $100 from Account A to Account B

At-Least-Once:
  Request 1: A -= 100, B += 100  ✓
  (response lost, client retries)
  Request 2: A -= 100, B += 100  ✗ DUPLICATE
  Result: $200 transferred! ❌ CRITICAL BUG

At-Most-Once:
  Request 1: A -= 100, B += 100  ✓
  (response lost, client retries)
  Request 2: [DUPLICATE] Re-send cached response
  Result: $100 transferred ✅ CORRECT
```

### Example 2: Inventory Reservation

```
Operation: Reserve 5 units of product

At-Least-Once:
  Request 1: stock -= 5 (95 left)  ✓
  (response lost, client retries)
  Request 2: stock -= 5 (90 left)  ✗ DUPLICATE
  Result: 10 units reserved, but client thinks 5! ❌ OVERSOLD

At-Most-Once:
  Request 1: stock -= 5 (95 left)  ✓
  (response lost, client retries)
  Request 2: [DUPLICATE] Re-send cached response
  Result: 5 units reserved ✅ CORRECT
```

### Example 3: Like Button (Idempotent)

```
Operation: Like a post (SET operation)

At-Least-Once:
  Request 1: likes = true  ✓
  (response lost, client retries)
  Request 2: likes = true  ✓ (no-op, already true)
  Result: Post is liked ✅ CORRECT

At-Most-Once:
  Request 1: likes = true  ✓
  (response lost, client retries)
  Request 2: [DUPLICATE] Re-send cached response
  Result: Post is liked ✅ CORRECT

Note: Both work because the operation is IDEMPOTENT
```

---

## Decision Tree: Which Semantic to Use?

```
                    Start
                      |
                      ↓
            Is operation idempotent?
            (Same result if executed N times)
                   /     \
                 Yes      No
                  |        |
                  ↓        ↓
        Either works   Use At-Most-Once
        (prefer AMO    (REQUIRED)
        for efficiency)
                  |        |
                  ↓        ↓
              ✅ Safe   ✅ Safe
```

### Idempotent Operations
- ✅ GET (read)
- ✅ DELETE (remove if exists)
- ✅ PUT (set to value)
- ✅ CANCEL (remove booking)

### Non-Idempotent Operations
- ❌ INCREMENT (add N)
- ❌ EXTEND (add time)
- ❌ TRANSFER (move money)
- ❌ RESERVE (allocate units)

---

## Implementation Cost

| Aspect | At-Least-Once | At-Most-Once |
|--------|---------------|--------------|
| Client complexity | Low (simple retry) | Low (include req_id) |
| Server complexity | Low (no state) | Medium (cache required) |
| Memory usage | Minimal | O(active_requests) |
| Latency | Low | Slightly higher (cache lookup) |
| Correctness | ⚠️ Depends on idempotency | ✅ Always correct |

**Conclusion**: The cost of AMO is negligible compared to the cost of correctness bugs.

---

## How to Reproduce

```bash
# Terminal 1: Start ALO server
python server.py --port 5001 --semantics alo

# Terminal 2: Test ALO (shows anomaly)
python experiment_extend_comparison.py alo
# Output: Booking extended by 60 minutes (WRONG!)

# Terminal 1: Stop server (Ctrl+C), start AMO server
python server.py --port 5001 --semantics amo

# Terminal 2: Test AMO (shows correctness)
python experiment_extend_comparison.py amo
# Output: Booking extended by 30 minutes (CORRECT!)
```

Watch the server logs to see duplicate detection in action!

---

## Summary

**At-Least-Once**: Simple but unsafe for non-idempotent operations
- Pros: Low overhead
- Cons: Can cause anomalies (double-charging, overselling, etc.)
- Use: Only for read operations or idempotent writes

**At-Most-Once**: Safe for all operations
- Pros: Correctness guaranteed
- Cons: Requires cache management
- Use: **Always use for non-idempotent writes**

**Rule of Thumb**: When in doubt, use At-Most-Once. The cost is negligible, and the benefit is correctness.
