"""
CACHE LAB — Configurable Cache Simulator (Flask Backend)
All cache simulation, trace generation, experimental evaluation, and CSV exports
are executed in Python on the backend. JavaScript handles UI & Chart.js rendering.

Run locally:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000 in your browser.
"""

import os
from flask import Flask, jsonify, render_template, request, send_from_directory

from experiments.csv_exporter import COMBINED_CSV_NAME, save_experiment_results, workload_csv_filename
from experiments.evaluator import run_all_workload_comparisons, run_comparison_suite
from simulator.cache_engine import CacheSimulator
from workloads.trace_generator import WORKLOAD_CATALOG, generate_trace, load_trace_file

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRACES_DIR = os.path.join(BASE_DIR, "data", "traces")
RESULTS_DIR = os.path.join(BASE_DIR, "data", "results")

os.makedirs(TRACES_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

app = Flask(__name__)


def _safe_filename(filename: str) -> str:
    """Prevent directory traversal when serving downloadable trace/CSV files."""
    return os.path.basename(filename or "")


def _parse_cache_params(data: dict) -> dict:
    capacity = int(data.get("capacity", 1024))
    block_size = int(data.get("block_size", 32))
    organization = str(data.get("organization", "Set Associative")).strip()
    associativity = int(data.get("associativity", 4))
    replacement_policy = str(data.get("replacement_policy", "LRU")).strip()
    return {
        "capacity_bytes": capacity,
        "block_size_bytes": block_size,
        "organization": organization,
        "associativity": associativity,
        "replacement_policy": replacement_policy,
    }


def _resolve_trace(data: dict) -> dict:
    """
    Load an existing saved trace file if provided (ensuring exact trace reuse
    across comparisons), otherwise generate a new trace from the real workload.
    """
    trace_filename = _safe_filename(data.get("trace_filename", ""))
    if trace_filename:
        fpath = os.path.join(TRACES_DIR, trace_filename)
        if os.path.exists(fpath):
            return load_trace_file(fpath)

    workload_name = data.get("workload_name", "Matrix Multiplication")
    algorithm = data.get("algorithm", "IJK")
    input_size = str(data.get("input_size", "16"))
    return generate_trace(workload_name, algorithm, input_size, TRACES_DIR)


@app.route("/")
def index():
    return render_template("index.html", workload_catalog=WORKLOAD_CATALOG)


@app.route("/api/catalog", methods=["GET"])
def api_catalog():
    return jsonify({
        "workloads": WORKLOAD_CATALOG,
        "capacities": [256, 512, 1024, 2048, 4096],
        "block_sizes": [16, 32, 64, 128],
        "organizations": ["Direct Mapped", "Set Associative", "Fully Associative"],
        "associativities": [2, 4, 8],
        "policies": ["LRU", "FIFO", "Random"],
    })


@app.route("/api/generate-trace", methods=["POST"])
def api_generate_trace():
    try:
        data = request.get_json(force=True) or {}
        workload_name = data.get("workload_name", "Matrix Multiplication")
        algorithm = data.get("algorithm", "IJK")
        input_size = str(data.get("input_size", "16"))

        t_info = generate_trace(workload_name, algorithm, input_size, TRACES_DIR)
        return jsonify({
            "ok": True,
            "workload_name": t_info["workload_name"],
            "algorithm": t_info["algorithm"],
            "input_size": t_info["input_size"],
            "element_size": t_info["element_size"],
            "address_ranges": t_info["address_ranges"],
            "trace_length": t_info["trace_length"],
            "reads": t_info["reads"],
            "writes": t_info["writes"],
            "trace_filename": t_info["trace_filename"],
            "sample": t_info["sample"],
        })
    except (ValueError, KeyError, FileNotFoundError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/simulate", methods=["POST"])
def api_simulate():
    try:
        data = request.get_json(force=True) or {}
        params = _parse_cache_params(data)
        trace_info = _resolve_trace(data)
        record_steps = bool(data.get("record_steps", True))
        max_steps = min(int(data.get("max_steps", 200)), 500)

        sim = CacheSimulator(**params)
        result = sim.run_trace(trace_info["trace"], record_steps=record_steps, max_steps=max_steps)
        stats = result["stats"]

        # Persist this actual run to the workload CSV and combined CSV
        row = {
            "workload_name": trace_info["workload_name"],
            "algorithm": trace_info["algorithm"],
            "input_size": trace_info["input_size"],
            "total_memory_accesses": stats["total_accesses"],
            "cache_capacity": sim.capacity_bytes,
            "block_size": sim.block_size_bytes,
            "cache_organization": sim.organization,
            "associativity": sim.ways,
            "replacement_policy": sim.replacement_policy_name,
            "cache_hits": stats["hits"],
            "cache_misses": stats["misses"],
            "hit_rate": stats["hit_rate"],
            "miss_rate": stats["miss_rate"],
        }
        saved_files = save_experiment_results([row], RESULTS_DIR, merge=True)

        return jsonify({
            "ok": True,
            "stats": stats,
            "geometry": result["geometry"],
            "replacement_policy": result["replacement_policy"],
            "cache_state": result["cache_state"],
            "steps": result["steps"],
            "trace_meta": {
                "workload_name": trace_info["workload_name"],
                "algorithm": trace_info["algorithm"],
                "input_size": trace_info["input_size"],
                "trace_length": trace_info["trace_length"],
                "trace_filename": trace_info["trace_filename"],
            },
            "saved_csv_files": saved_files,
        })
    except (ValueError, KeyError, FileNotFoundError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/compare", methods=["POST"])
def api_compare():
    try:
        data = request.get_json(force=True) or {}
        params = _parse_cache_params(data)
        trace_info = _resolve_trace(data)

        suite = run_comparison_suite(
            trace_info=trace_info,
            results_dir=RESULTS_DIR,
            base_capacity=params["capacity_bytes"],
            base_block_size=params["block_size_bytes"],
            base_organization=params["organization"],
            base_associativity=params["associativity"],
            base_policy=params["replacement_policy"],
        )

        workload_comp = run_all_workload_comparisons(
            traces_dir=TRACES_DIR,
            results_dir=RESULTS_DIR,
            capacity=params["capacity_bytes"],
            block_size=params["block_size_bytes"],
            organization=params["organization"],
            associativity=params["associativity"],
            policy=params["replacement_policy"],
        )

        return jsonify({
            "ok": True,
            "trace_meta": {
                "workload_name": trace_info["workload_name"],
                "algorithm": trace_info["algorithm"],
                "input_size": trace_info["input_size"],
                "trace_length": trace_info["trace_length"],
                "trace_filename": trace_info["trace_filename"],
            },
            "capacity_sweep": suite["capacity_sweep"],
            "block_size_sweep": suite["block_size_sweep"],
            "associativity_sweep": suite["associativity_sweep"],
            "policy_sweep": suite["policy_sweep"],
            "workload_comparison": workload_comp["rows"],
            "non_monotonic_insight": suite["non_monotonic_insight"],
            "all_rows": suite["all_rows"],
            "saved_files": {**suite["saved_files"], **workload_comp["saved_files"]},
        })
    except (ValueError, KeyError, FileNotFoundError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/results-files", methods=["GET"])
def api_results_files():
    files = sorted(f for f in os.listdir(RESULTS_DIR) if f.endswith(".csv"))
    traces = sorted(f for f in os.listdir(TRACES_DIR) if f.endswith(".txt"))
    return jsonify({"csv_files": files, "trace_files": traces})


@app.route("/download/trace/<path:filename>", methods=["GET"])
def download_trace(filename: str):
    safe = _safe_filename(filename)
    return send_from_directory(TRACES_DIR, safe, as_attachment=True)


@app.route("/download/csv/<path:filename>", methods=["GET"])
def download_csv(filename: str):
    safe = _safe_filename(filename)
    return send_from_directory(RESULTS_DIR, safe, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
