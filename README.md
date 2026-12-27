# CACHE LAB — Configurable Cache Simulator

A complete, accurate, and beginner-friendly **Computer Organization & Assembly Language (COAL)** university project built with **Python (Flask)**, **HTML/CSS/JavaScript**, and **Chart.js**.

All cache math, address decomposition, workload execution, memory-trace generation, experimental comparisons, and CSV exports run in **Python** on the backend. JavaScript handles only the UI, step-by-step playback, and Chart.js rendering.

---

## Features

- **Cache Organizations**: Direct Mapped (fixed mapping, no replacement policy), Fully Associative, and Set Associative (2-Way, 4-Way, 8-Way).
- **Replacement Policies**: LRU (Least Recently Used), FIFO (First-In, First-Out), and Random Replacement.
- **Byte-Addressed Memory**: Exact 32-bit address decomposition (`Tag | Set Index | Block Offset`) and strict validation (powers of 2, capacity >= block size, divisible sets).
- **3 Real Workloads** (traces generated dynamically during real execution using `Address = Base + (Index * Element Size)` with separate, non-overlapping address ranges):
  1. **Matrix Multiplication**: `IJK` vs `IKJ` (`8×8`, `16×16`, `32×32`)
     - Matrix A: `0x00100000`, Matrix B: `0x00200000`, Matrix C: `0x00300000`
  2. **Sorting Algorithms**: `Merge Sort` vs `Quick Sort` on **identical seeded input data** (`64`, `128`, `256`)
     - Array: `0x00400000`, Temp buffer: `0x00500000`
  3. **Array vs Linked List Traversal**: Contiguous array vs non-contiguous scattered nodes (`64`, `256`, `512`)
     - Array: `0x00600000`, Linked List nodes: `0x00700000`
- **Experimental Evaluation**: Multi-configuration sweeps across capacities (`256B`–`2048B`), block sizes (`16B`–`128B`), associativities (`Direct Mapped` → `Fully Associative`), replacement policies (`LRU`, `FIFO`, `Random`), and all 3 workloads using the exact same saved trace for fair comparisons.
- **Automatic Anomaly / Non-Monotonic Insight Detection**: Highlights real cases where increasing capacity, block size, associativity, or changing policy does **not** improve hit rate.
- **Automatic CSV & Trace Persistence**:
  - Individual workload CSVs in `data/results/` (`matrix_multiplication_results.csv`, `sorting_algorithms_results.csv`, `array_vs_linked_list_results.csv`).
  - Combined CSV (`all_experiments.csv`).
  - Downloadable hex trace `.txt` files in `data/traces/`.
- **Interactive Dark-Theme Dashboard**: Single-page layout with dynamic config controls, 5 KPI cards, cache set/block visualization, step-by-step playback (`Prev`, `Next`, `Auto Play`), trace viewer, Chart.js charts, comparison table, and download buttons.

---

## Folder Structure

```text
cache_lab/
├── app.py                     # Flask backend & REST API routes
├── requirements.txt           # Python dependencies (Flask)
├── README.md                  # Setup & usage guide
├── simulator/
│   ├── __init__.py
│   ├── cache_engine.py        # Byte-addressed CacheSimulator & statistics
│   ├── organizations.py       # Geometry & validation (Direct, FA, Set-Assoc)
│   └── replacement.py         # LRU, FIFO, Random replacement policies
├── workloads/
│   ├── __init__.py
│   ├── matrix_mult.py         # Matrix Multiplication (IJK vs IKJ)
│   ├── sorting.py             # Merge Sort vs Quick Sort (identical input)
│   ├── traversal.py           # Array vs non-contiguous Linked List traversal
│   └── trace_generator.py     # Real trace runner, .txt writer & loader
├── experiments/
│   ├── __init__.py
│   ├── evaluator.py           # Multi-configuration sweeps & insight detection
│   └── csv_exporter.py        # Per-workload CSVs & all_experiments.csv
├── tests/
│   └── test_cache.py          # Unit tests (unittest)
├── templates/
│   └── index.html             # Single-page CACHE LAB dashboard
├── static/
│   ├── css/style.css          # Dark navy/cyan developer theme
│   └── js/app.js              # UI controller, step playback, Chart.js
└── data/
    ├── traces/                # Generated memory traces (.txt)
    └── results/               # Generated experimental CSV files
```

---

## Windows / VS Code Setup & Running Locally

1. **Open the folder in VS Code**: Extract `cache_lab.zip` and open the `cache_lab` folder in VS Code.
2. **Open a terminal in VS Code** (`Ctrl + ~`) and create a virtual environment (recommended):
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
4. **Run the unit tests** (optional, verifies cache accuracy):
   ```powershell
   python -m unittest discover -s tests -v
   ```
5. **Start the simulator**:
   ```powershell
   python app.py
   ```
6. Open your browser to **`http://127.0.0.1:5000`**.

---

## Formulas Used

- **Block Offset Bits**: $\log_2(\text{Block Size})$
- **Set Index Bits**: $\log_2(\text{Number of Sets})$ ($0$ for Fully Associative)
- **Tag Bits**: $32 - \text{Index Bits} - \text{Offset Bits}$
- **Memory Address**: $\text{Base Address} + (\text{Index} \times \text{Element Size})$
- **Hit Rate**: $(\text{Cache Hits} / \text{Total Accesses}) \times 100$
- **Miss Rate**: $100 - \text{Hit Rate}$ (ensuring exact 100% sum)

---

## CSV Output Schema

Every generated CSV file includes:
`workload_name, algorithm, input_size, total_memory_accesses, cache_capacity, block_size, cache_organization, associativity, replacement_policy, cache_hits, cache_misses, hit_rate, miss_rate`
