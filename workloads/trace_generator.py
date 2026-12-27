"""
Cache Lab — Memory Trace Generator & File Persistence

Runs real workloads, formats traces in hexadecimal notation, saves them as
human-readable .txt files, and loads saved traces back so multiple cache
configurations always reuse the exact same trace for fair comparison.
"""

import os
import re
from typing import Dict, List, Tuple

from .matrix_mult import run_matrix_multiplication
from .sorting import run_sorting_workload
from .traversal import run_traversal_workload


WORKLOAD_CATALOG = {
    "Matrix Multiplication": {
        "algorithms": ["IJK", "IKJ"],
        "input_sizes": [
            {"value": "8", "label": "8 x 8"},
            {"value": "16", "label": "16 x 16"},
            {"value": "32", "label": "32 x 32"},
        ],
    },
    "Sorting Algorithms": {
        "algorithms": ["Merge Sort", "Quick Sort"],
        "input_sizes": [
            {"value": "64", "label": "64 elements"},
            {"value": "128", "label": "128 elements"},
            {"value": "256", "label": "256 elements"},
        ],
    },
    "Array vs Linked List": {
        "algorithms": ["Array Traversal", "Linked List Traversal"],
        "input_sizes": [
            {"value": "64", "label": "64 elements"},
            {"value": "256", "label": "256 elements"},
            {"value": "512", "label": "512 elements"},
        ],
    },
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def make_trace_filename(workload_name: str, algorithm: str, input_size: str) -> str:
    return f"{_slugify(workload_name)}__{_slugify(algorithm)}__{_slugify(input_size)}.txt"


def generate_trace(
    workload_name: str,
    algorithm: str,
    input_size: str,
    traces_dir: str,
    seed: int = 42,
) -> Dict:
    """
    Execute the specified workload, save the resulting memory trace to a .txt file,
    and return metadata + sample entries + full trace list.
    """
    os.makedirs(traces_dir, exist_ok=True)
    size_int = int(str(input_size).lower().split("x")[0].strip())

    if workload_name == "Matrix Multiplication":
        result = run_matrix_multiplication(size_int, algorithm=algorithm, seed=seed)
    elif workload_name == "Sorting Algorithms":
        result = run_sorting_workload(size_int, algorithm=algorithm, seed=seed)
    elif workload_name == "Array vs Linked List":
        result = run_traversal_workload(size_int, algorithm=algorithm, seed=seed)
    else:
        raise ValueError(f"Unknown workload '{workload_name}'.")

    trace: List[Tuple[str, int]] = result["trace"]
    filename = make_trace_filename(result["workload_name"], result["algorithm"], result["input_size"])
    filepath = os.path.join(traces_dir, filename)

    read_count = sum(1 for op, _ in trace if op == "R")
    write_count = sum(1 for op, _ in trace if op == "W")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"# Workload: {result['workload_name']}\n")
        f.write(f"# Algorithm: {result['algorithm']}\n")
        f.write(f"# Input Size: {result['input_size']}\n")
        f.write(f"# Element Size: {result['element_size']} bytes\n")
        f.write(f"# Trace Length: {len(trace)}\n")
        f.write(f"# Reads: {read_count} | Writes: {write_count}\n")
        for label, rng_text in result["address_ranges"].items():
            f.write(f"# Range ({label}): {rng_text}\n")
        f.write("# Format: <OP> <HEX_ADDRESS>\n")
        for op, addr in trace:
            f.write(f"{op} 0x{addr:08X}\n")

    return {
        "workload_name": result["workload_name"],
        "algorithm": result["algorithm"],
        "input_size": result["input_size"],
        "element_size": result["element_size"],
        "address_ranges": result["address_ranges"],
        "trace_length": len(trace),
        "reads": read_count,
        "writes": write_count,
        "trace_filename": filename,
        "trace_filepath": filepath,
        "sample": [
            {"index": i, "op": op, "address_hex": f"0x{addr:08X}"}
            for i, (op, addr) in enumerate(trace[:100])
        ],
        "trace": trace,
    }


def load_trace_file(filepath: str) -> Dict:
    """
    Read a previously saved .txt trace file back into memory.
    Ensures fair reuse of the exact same trace across multiple simulations.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Trace file not found: {filepath}")

    metadata = {
        "workload_name": "Unknown",
        "algorithm": "Unknown",
        "input_size": "Unknown",
        "element_size": 4,
    }
    trace: List[Tuple[str, int]] = []

    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                if stripped.startswith("# Workload:"):
                    metadata["workload_name"] = stripped.split(":", 1)[1].strip()
                elif stripped.startswith("# Algorithm:"):
                    metadata["algorithm"] = stripped.split(":", 1)[1].strip()
                elif stripped.startswith("# Input Size:"):
                    metadata["input_size"] = stripped.split(":", 1)[1].strip()
                elif stripped.startswith("# Element Size:"):
                    val = stripped.split(":", 1)[1].strip().split()[0]
                    metadata["element_size"] = int(val)
                continue

            parts = stripped.split()
            if len(parts) >= 2:
                op = parts[0].upper()
                addr = int(parts[1], 16)
                trace.append((op, addr))

    read_count = sum(1 for op, _ in trace if op == "R")
    write_count = sum(1 for op, _ in trace if op == "W")

    return {
        **metadata,
        "trace_length": len(trace),
        "reads": read_count,
        "writes": write_count,
        "trace_filename": os.path.basename(filepath),
        "trace_filepath": filepath,
        "trace": trace,
    }
