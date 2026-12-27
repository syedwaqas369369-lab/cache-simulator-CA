"""
Cache Lab — CSV Export & Data Persistence

Automatically writes real experimental simulation results to:
  - Separate CSV files per workload
  - One combined CSV file (all_experiments.csv)

Required columns:
  workload_name, algorithm, input_size, total_memory_accesses,
  cache_capacity, block_size, cache_organization, associativity,
  replacement_policy, cache_hits, cache_misses, hit_rate, miss_rate
"""

import csv
import os
import re
from typing import Dict, List


CSV_FIELDNAMES = [
    "workload_name",
    "algorithm",
    "input_size",
    "total_memory_accesses",
    "cache_capacity",
    "block_size",
    "cache_organization",
    "associativity",
    "replacement_policy",
    "cache_hits",
    "cache_misses",
    "hit_rate",
    "miss_rate",
]

COMBINED_CSV_NAME = "all_experiments.csv"


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def workload_csv_filename(workload_name: str) -> str:
    return f"{_slugify(workload_name)}_results.csv"


def _write_rows(filepath: str, rows: List[Dict], overwrite: bool = True) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    mode = "w" if overwrite or not os.path.exists(filepath) else "a"
    write_header = (mode == "w") or (os.path.getsize(filepath) == 0)

    with open(filepath, mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in CSV_FIELDNAMES})


def _deduplicate_rows(existing: List[Dict], incoming: List[Dict]) -> List[Dict]:
    """Keep unique experiment configurations so re-runs update values cleanly."""
    key_cols = (
        "workload_name",
        "algorithm",
        "input_size",
        "cache_capacity",
        "block_size",
        "cache_organization",
        "associativity",
        "replacement_policy",
    )
    index_map = {}
    ordered: List[Dict] = []

    for row in existing + incoming:
        key = tuple(str(row.get(c, "")) for c in key_cols)
        if key in index_map:
            ordered[index_map[key]] = row
        else:
            index_map[key] = len(ordered)
            ordered.append(row)
    return ordered


def _read_existing_rows(filepath: str) -> List[Dict]:
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_experiment_results(rows: List[Dict], results_dir: str, merge: bool = True) -> Dict[str, str]:
    """
    Save rows to per-workload CSV files AND update the combined all_experiments.csv.
    Returns a dict mapping logical names to written file names.
    """
    os.makedirs(results_dir, exist_ok=True)
    saved_files: Dict[str, str] = {}

    # 1. Group rows by workload and save individual CSV files
    by_workload: Dict[str, List[Dict]] = {}
    for row in rows:
        wname = row.get("workload_name", "Unknown")
        by_workload.setdefault(wname, []).append(row)

    for wname, wrows in by_workload.items():
        fname = workload_csv_filename(wname)
        fpath = os.path.join(results_dir, fname)
        if merge:
            final_rows = _deduplicate_rows(_read_existing_rows(fpath), wrows)
        else:
            final_rows = wrows
        _write_rows(fpath, final_rows, overwrite=True)
        saved_files[wname] = fname

    # 2. Update combined CSV
    combined_path = os.path.join(results_dir, COMBINED_CSV_NAME)
    if merge:
        combined_rows = _deduplicate_rows(_read_existing_rows(combined_path), rows)
    else:
        combined_rows = rows
    _write_rows(combined_path, combined_rows, overwrite=True)
    saved_files["combined"] = COMBINED_CSV_NAME

    return saved_files
