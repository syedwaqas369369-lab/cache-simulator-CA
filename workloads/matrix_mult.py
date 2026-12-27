"""
Cache Lab — Workload 1: Matrix Multiplication (IJK vs IKJ)

Uses separate, non-overlapping 32-bit byte address ranges for A, B, and C:
  - Matrix A: 0x00100000
  - Matrix B: 0x00200000
  - Matrix C: 0x00300000

Row-major address formula:
  Address = Base Address + ((row * N + col) * ELEMENT_SIZE)
"""

import random
from typing import Dict, List, Tuple


ELEMENT_SIZE = 4  # 4-byte integers / floats
BASE_A = 0x00100000
BASE_B = 0x00200000
BASE_C = 0x00300000


def _build_matrices(n: int, seed: int = 42):
    rng = random.Random(seed)
    A = [[rng.randint(1, 9) for _ in range(n)] for _ in range(n)]
    B = [[rng.randint(1, 9) for _ in range(n)] for _ in range(n)]
    C = [[0 for _ in range(n)] for _ in range(n)]
    return A, B, C


def _addr(base: int, row: int, col: int, n: int) -> int:
    index = row * n + col
    return base + (index * ELEMENT_SIZE)


def run_matrix_multiplication(n: int, algorithm: str = "IJK", seed: int = 42) -> Dict:
    """
    Execute N x N matrix multiplication using IJK or IKJ loop ordering
    and return the generated memory-access trace.
    """
    algo = algorithm.strip().upper()
    if algo not in ("IJK", "IKJ"):
        raise ValueError(f"Unsupported matrix multiplication algorithm '{algorithm}'. Use 'IJK' or 'IKJ'.")

    if n < 2 or n > 64:
        raise ValueError("Matrix dimension N must be between 2 and 64.")

    A, B, C = _build_matrices(n, seed=seed)
    trace: List[Tuple[str, int]] = []

    if algo == "IJK":
        for i in range(n):
            for j in range(n):
                acc = 0
                for k in range(n):
                    # Read A[i][k], Read B[k][j]
                    trace.append(("R", _addr(BASE_A, i, k, n)))
                    trace.append(("R", _addr(BASE_B, k, j, n)))
                    acc += A[i][k] * B[k][j]
                C[i][j] = acc
                # Write C[i][j]
                trace.append(("W", _addr(BASE_C, i, j, n)))
    else:  # IKJ (cache-friendly row-major traversal of B and C)
        for i in range(n):
            for k in range(n):
                a_ik = A[i][k]
                trace.append(("R", _addr(BASE_A, i, k, n)))
                for j in range(n):
                    # Read B[k][j], Read C[i][j], Write C[i][j]
                    trace.append(("R", _addr(BASE_B, k, j, n)))
                    trace.append(("R", _addr(BASE_C, i, j, n)))
                    C[i][j] += a_ik * B[k][j]
                    trace.append(("W", _addr(BASE_C, i, j, n)))

    return {
        "workload_name": "Matrix Multiplication",
        "algorithm": algo,
        "input_size": f"{n}x{n}",
        "element_size": ELEMENT_SIZE,
        "address_ranges": {
            "Matrix A": f"0x{BASE_A:08X} - 0x{BASE_A + n * n * ELEMENT_SIZE - 1:08X}",
            "Matrix B": f"0x{BASE_B:08X} - 0x{BASE_B + n * n * ELEMENT_SIZE - 1:08X}",
            "Matrix C": f"0x{BASE_C:08X} - 0x{BASE_C + n * n * ELEMENT_SIZE - 1:08X}",
        },
        "trace": trace,
    }
