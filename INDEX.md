# Distributed Booking System - File Index

Complete index of all files in the project.

---

## 📖 Documentation Files (6 files, ~48 KB)

Start here based on your goal:

| File | Size | Purpose | Start Here If... |
|------|------|---------|------------------|
| **QUICKSTART.md** | 3.8K | 5-minute quick start | You want to run demos quickly |
| **VISUAL_COMPARISON.md** | 10K | Visual explanation with diagrams | You want to understand ALO vs AMO visually |
| **EXPERIMENT_RESULTS.md** | 6.3K | Detailed experiment analysis | You want to see the research findings |
| **COMMANDS.md** | 7.8K | Complete command reference | You need specific command syntax |
| **README.md** | 12K | Complete documentation | You want comprehensive information |
| **PROJECT_SUMMARY.md** | 8.5K | High-level overview | You want to understand the architecture |
| **INDEX.md** | - | This file | You want to navigate the project |

### Quick Navigation

```
Want to...                          → Read this
─────────────────────────────────────────────────────────────
Run a quick demo (5 min)            → QUICKSTART.md
Understand the problem visually     → VISUAL_COMPARISON.md
See experiment results              → EXPERIMENT_RESULTS.md
Find specific commands              → COMMANDS.md
Learn everything                    → README.md
Understand architecture             → PROJECT_SUMMARY.md
```

---

## 🔧 Core System Files (6 files, ~70 KB)

Implementation of the booking system:

| File | Size | Lines | Description |
|------|------|-------|-------------|
| **protocol.py** | 14K | ~450 | Binary wire protocol (24-byte header + payload) |
| **time_utils.py** | 4.9K | ~160 | Minute-of-week time model (0-10079) |
| **data_model.py** | 11K | ~300 | Booking system with interval operations |
| **loss_simulator.py** | 4.7K | ~130 | Configurable packet loss for testing |
| **server.py** | 16K | ~420 | UDP server with ALO/AMO + duplicate cache |
| **client.py** | 19K | ~550 | Interactive CLI client with retry logic |

### Component Dependencies

```
client.py ──┐
            ├──> protocol.py ──> time_utils.py
server.py ──┤
            └──> data_model.py ──> time_utils.py

server.py ──> loss_simulator.py
client.py ──> loss_simulator.py
```

---

## 🧪 Experiment Files (4 files, ~22 KB)

Scripts to demonstrate ALO vs AMO:

| File | Size | Purpose | Best For |
|------|------|---------|----------|
| **experiment_extend_comparison.py** | 5.5K | ⭐ Forces duplicates | **Clearest demo** |
| **experiment_extend_alo.py** | 5.8K | ALO with packet loss | Seeing anomalies |
| **experiment_extend_amo.py** | 5.9K | AMO with packet loss | Seeing correctness |
| **experiment_cancel_idempotent.py** | 4.4K | Idempotent operation | Understanding idempotency |
| **run_experiments.sh** | 4.5K | Automated runner | Running all tests |

### Recommended Experiment Order

1. **experiment_extend_comparison.py** - Clearest demonstration
2. **experiment_cancel_idempotent.py** - Understand idempotency
3. **experiment_extend_alo.py** - See random packet loss
4. **experiment_extend_amo.py** - See AMO handling loss

Or just run: `./run_experiments.sh` to run all automatically!

---

## 📊 File Statistics

```
Total Files:    17
Code Files:     7  (Python + Shell)
Documentation:  6  (Markdown)
Experiments:    4  (Python)

Total Size:     ~144 KB
Code:           ~70 KB
Documentation:  ~48 KB
Experiments:    ~22 KB

Lines of Code:  ~2010
Python:         ~1960
Shell:          ~50
```

---

## 🗂️ File Organization

```
distributed_system/
│
├── 📖 Documentation (Start Here!)
│   ├── INDEX.md                      ← You are here
│   ├── QUICKSTART.md                 ← 5-min quick start
│   ├── VISUAL_COMPARISON.md          ← Best explanation
│   ├── EXPERIMENT_RESULTS.md         ← Research findings
│   ├── COMMANDS.md                   ← Command reference
│   ├── README.md                     ← Full docs
│   └── PROJECT_SUMMARY.md            ← Architecture overview
│
├── 🔧 Core System
│   ├── protocol.py                   ← Wire protocol
│   ├── time_utils.py                 ← Time conversions
│   ├── data_model.py                 ← Booking logic
│   ├── loss_simulator.py             ← Packet loss
│   ├── server.py                     ← UDP server
│   └── client.py                     ← Interactive client
│
└── 🧪 Experiments
    ├── run_experiments.sh            ← Run all tests
    ├── experiment_extend_comparison.py ← ⭐ Best demo
    ├── experiment_extend_alo.py      ← ALO test
    ├── experiment_extend_amo.py      ← AMO test
    └── experiment_cancel_idempotent.py ← Idempotent test
```

---

## 🚀 Getting Started Paths

### Path 1: Quick Demo (5 minutes)
```
1. Read QUICKSTART.md (2 min)
2. Run ./run_experiments.sh (3 min)
3. Done! You've seen ALO vs AMO
```

### Path 2: Understanding (15 minutes)
```
1. Read VISUAL_COMPARISON.md (5 min)
2. Run experiment_extend_comparison.py with ALO (3 min)
3. Run experiment_extend_comparison.py with AMO (3 min)
4. Read EXPERIMENT_RESULTS.md (4 min)
5. Now you understand the problem deeply
```

### Path 3: Interactive Exploration (30 minutes)
```
1. Read QUICKSTART.md (2 min)
2. Start server: python server.py --port 5001 --semantics amo
3. Start client: python client.py --server-port 5001 --semantics amo
4. Try all operations (15 min)
5. Read COMMANDS.md for advanced usage (5 min)
6. Experiment with packet loss (8 min)
```

### Path 4: Deep Dive (2 hours)
```
1. Read README.md (20 min)
2. Read PROJECT_SUMMARY.md (10 min)
3. Study core code files (40 min)
   - protocol.py
   - data_model.py
   - server.py
4. Run all experiments (20 min)
5. Read EXPERIMENT_RESULTS.md (10 min)
6. Modify and extend (20 min)
```

---

## 📝 File Purposes

### Documentation

| File | Contains |
|------|----------|
| **INDEX.md** | File navigation and organization |
| **QUICKSTART.md** | 5-minute tutorial, minimal reading |
| **VISUAL_COMPARISON.md** | Diagrams, timelines, visual explanations |
| **EXPERIMENT_RESULTS.md** | Data, analysis, conclusions |
| **COMMANDS.md** | All CLI commands and options |
| **README.md** | Architecture, usage, examples |
| **PROJECT_SUMMARY.md** | High-level overview and structure |

### Core System

| File | Contains |
|------|----------|
| **protocol.py** | Message formats, marshalling, parsing |
| **time_utils.py** | Day/time conversions, validation |
| **data_model.py** | Facility, Booking, BookingSystem classes |
| **loss_simulator.py** | Packet drop simulation with stats |
| **server.py** | Main server loop, operation handlers |
| **client.py** | CLI interface, retry logic |

### Experiments

| File | Contains |
|------|----------|
| **experiment_extend_comparison.py** | Forced duplicate test (best demo) |
| **experiment_extend_alo.py** | ALO with random packet loss |
| **experiment_extend_amo.py** | AMO with random packet loss |
| **experiment_cancel_idempotent.py** | Idempotent operation test |
| **run_experiments.sh** | Automated test orchestration |

---

## 🎯 Use Cases

### I want to...

**Demonstrate ALO vs AMO to someone**
→ Run `python experiment_extend_comparison.py alo` then `amo`
→ Show them the server logs side-by-side
→ Point out the `[DUPLICATE]` message in AMO

**Understand why this matters**
→ Read VISUAL_COMPARISON.md (10 min)
→ Focus on the "Real-World Examples" section

**See the code**
→ Start with protocol.py (message formats)
→ Then data_model.py (business logic)
→ Then server.py (request handling)

**Run a quick test**
→ `./run_experiments.sh` (3 min)
→ Or read QUICKSTART.md and follow along (5 min)

**Build something similar**
→ Read PROJECT_SUMMARY.md (architecture)
→ Study protocol.py (wire format)
→ Study server.py (duplicate detection)

**Contribute or extend**
→ Read COMMANDS.md (how to run)
→ Study the code files
→ Add your experiment to run_experiments.sh

---

## 🔍 Finding Things

### Where is...?

**Time conversion code**
→ time_utils.py

**Duplicate detection**
→ server.py (DuplicateCache class, lines ~30-70)

**Wire protocol format**
→ protocol.py (Message class, lines ~40-100)

**Interval overlap detection**
→ data_model.py (Booking.overlaps, lines ~50-60)

**Retry logic**
→ client.py (send_request method, lines ~100-150)

**Packet loss simulation**
→ loss_simulator.py (LossSimulator class)

**Experiment results**
→ EXPERIMENT_RESULTS.md

**Command examples**
→ COMMANDS.md

**Visual diagrams**
→ VISUAL_COMPARISON.md

---

## 📚 Reading Order

### For Understanding Concepts
1. VISUAL_COMPARISON.md
2. EXPERIMENT_RESULTS.md
3. PROJECT_SUMMARY.md

### For Using the System
1. QUICKSTART.md
2. COMMANDS.md
3. README.md

### For Understanding Implementation
1. PROJECT_SUMMARY.md
2. protocol.py
3. data_model.py
4. server.py

### For Research/Academic Use
1. EXPERIMENT_RESULTS.md
2. VISUAL_COMPARISON.md
3. experiment_*.py (study the code)
4. README.md (cite this)

---

## 🎓 Learning Goals

After completing this project, you will understand:

✅ Difference between at-least-once and at-most-once semantics
✅ Why non-idempotent operations need duplicate detection
✅ How to implement a binary wire protocol
✅ How UDP works and why retries are needed
✅ How to design idempotent operations
✅ Trade-offs between simplicity and correctness
✅ Practical distributed systems challenges

---

## 🏆 Project Highlights

- ⭐ **Clear demonstration** of semantic differences
- 🔬 **Reproducible experiments** with forced duplicates
- 📊 **Real data** showing anomalies vs correctness
- 🎨 **Visual explanations** with diagrams
- 📝 **Comprehensive documentation** (6 docs, ~48 KB)
- 💻 **Clean code** with clear structure
- 🧪 **Automated tests** via shell script
- 🚀 **Ready to run** - no external dependencies

---

## 🤝 Contributing

Want to add something? Potential improvements:

1. **Add more experiments**
   - Concurrent clients test
   - High-load stress test
   - Byzantine failure scenarios

2. **Extend functionality**
   - Persistent storage
   - Multi-server replication
   - Authentication layer

3. **Improve documentation**
   - Video tutorial
   - Web UI for visualization
   - More real-world examples

4. **Code enhancements**
   - Type hints everywhere
   - More comprehensive tests
   - Performance benchmarks

---

## 📞 Getting Help

**Something not working?**
→ See COMMANDS.md "Troubleshooting" section

**Want to understand something?**
→ See VISUAL_COMPARISON.md

**Need specific command?**
→ See COMMANDS.md

**Want full reference?**
→ See README.md

**Want quick start?**
→ See QUICKSTART.md

---

**Last Updated**: 2025-10-07
**Total Files**: 17
**Total Size**: ~144 KB
**Language**: Python 3.7+
**Dependencies**: None (standard library only)
**License**: MIT
