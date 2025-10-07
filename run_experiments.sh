#!/bin/bash

# Automated experiment runner
# This script runs all experiments to demonstrate the differences between
# at-least-once and at-most-once semantics

set -e

echo "=========================================================================="
echo "Distributed Booking System - Automated Experiments"
echo "=========================================================================="
echo ""
echo "This script will run a series of experiments to demonstrate:"
echo "  1. At-Least-Once with non-idempotent EXTEND (shows anomalies)"
echo "  2. At-Most-Once with non-idempotent EXTEND (correct behavior)"
echo "  3. Idempotent CANCEL with both semantics (always correct)"
echo ""
echo "=========================================================================="
echo ""

# Use alternative port if 5000 is taken
PORT=5000
if lsof -Pi :5000 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "WARNING: Port 5000 is already in use (likely macOS Control Center)."
    echo "Using alternative port 5001 instead..."
    PORT=5001
fi
echo "Using port: $PORT"
echo ""

# Export port for experiment scripts
export EXPERIMENT_PORT=$PORT

# Experiment 1: At-Least-Once with EXTEND
echo ""
echo "=========================================================================="
echo "EXPERIMENT 1: At-Least-Once with Non-Idempotent EXTEND"
echo "=========================================================================="
echo ""
echo "Starting server with at-least-once semantics and 30% response loss..."
python server.py --port $PORT --semantics alo --loss req=0,resp=0.3 &
SERVER_PID=$!
sleep 2

echo ""
echo "Running experiment..."
python experiment_extend_alo.py

echo ""
echo "Stopping server..."
kill $SERVER_PID
wait $SERVER_PID 2>/dev/null || true
sleep 2

# Experiment 2: At-Most-Once with EXTEND
echo ""
echo "=========================================================================="
echo "EXPERIMENT 2: At-Most-Once with Non-Idempotent EXTEND"
echo "=========================================================================="
echo ""
echo "Starting server with at-most-once semantics and 30% response loss..."
python server.py --port $PORT --semantics amo --loss req=0,resp=0.3 &
SERVER_PID=$!
sleep 2

echo ""
echo "Running experiment..."
python experiment_extend_amo.py

echo ""
echo "Stopping server..."
kill $SERVER_PID
wait $SERVER_PID 2>/dev/null || true
sleep 2

# Experiment 3: Idempotent CANCEL with At-Least-Once
echo ""
echo "=========================================================================="
echo "EXPERIMENT 3: Idempotent CANCEL with At-Least-Once"
echo "=========================================================================="
echo ""
echo "Starting server with at-least-once semantics..."
python server.py --port $PORT --semantics alo --loss 0,0 &
SERVER_PID=$!
sleep 2

echo ""
echo "Running experiment..."
python experiment_cancel_idempotent.py alo

echo ""
echo "Stopping server..."
kill $SERVER_PID
wait $SERVER_PID 2>/dev/null || true
sleep 2

# Experiment 4: Idempotent CANCEL with At-Most-Once
echo ""
echo "=========================================================================="
echo "EXPERIMENT 4: Idempotent CANCEL with At-Most-Once"
echo "=========================================================================="
echo ""
echo "Starting server with at-most-once semantics..."
python server.py --port $PORT --semantics amo --loss 0,0 &
SERVER_PID=$!
sleep 2

echo ""
echo "Running experiment..."
python experiment_cancel_idempotent.py amo

echo ""
echo "Stopping server..."
kill $SERVER_PID
wait $SERVER_PID 2>/dev/null || true
sleep 2

# Summary
echo ""
echo "=========================================================================="
echo "EXPERIMENTS COMPLETE"
echo "=========================================================================="
echo ""
echo "Summary of Results:"
echo ""
echo "1. At-Least-Once + Non-Idempotent EXTEND:"
echo "   - Duplicate requests cause multiple executions"
echo "   - Booking extended more than intended (ANOMALY)"
echo ""
echo "2. At-Most-Once + Non-Idempotent EXTEND:"
echo "   - Duplicate requests detected via (client_id, req_id) cache"
echo "   - Cached response re-sent without re-execution"
echo "   - Booking extended correctly (CORRECT)"
echo ""
echo "3. Idempotent CANCEL:"
echo "   - Works correctly with both semantics"
echo "   - Subsequent cancels are no-ops"
echo "   - No anomalies observed"
echo ""
echo "Key Takeaway:"
echo "  At-most-once semantics are essential for non-idempotent operations!"
echo ""
echo "=========================================================================="
