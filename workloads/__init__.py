"""Cache Lab workloads package."""

from .trace_generator import WORKLOAD_CATALOG, generate_trace, load_trace_file, make_trace_filename

__all__ = [
    "WORKLOAD_CATALOG",
    "generate_trace",
    "load_trace_file",
    "make_trace_filename",
]
