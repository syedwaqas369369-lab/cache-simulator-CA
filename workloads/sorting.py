"""
Cache Lab — Workload 2: Sorting Algorithms (Merge Sort vs Quick Sort)

Uses identical seeded input data for fair comparison between algorithms.
Separate, non-overlapping address ranges:
  - Main array `arr`:   0x00400000
  - Temp buffer `temp`: 0x00500000

Address formula:
  Address = Base Address + (index * ELEMENT_SIZE)
"""

import random
from typing import Dict, List, Tuple


ELEMENT_SIZE = 4  # 4-byte integers
BASE_ARR = 0x00400000
BASE_TEMP = 0x00500000


def _addr(base: int, index: int) -> int:
    return base + (index * ELEMENT_SIZE)


def _generate_input_array(size: int, seed: int = 42) -> List[int]:
    rng = random.Random(seed)
    return [rng.randint(0, size * 10) for _ in range(size)]


def _merge_sort(arr: List[int], temp: List[int], left: int, right: int, trace: List[Tuple[str, int]]) -> None:
    if left >= right:
        return
    mid = (left + right) // 2
    _merge_sort(arr, temp, left, mid, trace)
    _merge_sort(arr, temp, mid + 1, right, trace)

    i, j, k = left, mid + 1, left
    while i <= mid and j <= right:
        trace.append(("R", _addr(BASE_ARR, i)))
        trace.append(("R", _addr(BASE_ARR, j)))
        if arr[i] <= arr[j]:
            temp[k] = arr[i]
            trace.append(("W", _addr(BASE_TEMP, k)))
            i += 1
        else:
            temp[k] = arr[j]
            trace.append(("W", _addr(BASE_TEMP, k)))
            j += 1
        k += 1

    while i <= mid:
        trace.append(("R", _addr(BASE_ARR, i)))
        temp[k] = arr[i]
        trace.append(("W", _addr(BASE_TEMP, k)))
        i += 1
        k += 1

    while j <= right:
        trace.append(("R", _addr(BASE_ARR, j)))
        temp[k] = arr[j]
        trace.append(("W", _addr(BASE_TEMP, k)))
        j += 1
        k += 1

    for idx in range(left, right + 1):
        trace.append(("R", _addr(BASE_TEMP, idx)))
        arr[idx] = temp[idx]
        trace.append(("W", _addr(BASE_ARR, idx)))


def _quick_sort(arr: List[int], low: int, high: int, trace: List[Tuple[str, int]]) -> None:
    if low >= high:
        return
    pivot_idx = _partition(arr, low, high, trace)
    _quick_sort(arr, low, pivot_idx - 1, trace)
    _quick_sort(arr, pivot_idx + 1, high, trace)


def _partition(arr: List[int], low: int, high: int, trace: List[Tuple[str, int]]) -> int:
    # Lomuto partition with middle-element pivot swapped to end to avoid worst-case on sorted data
    mid = (low + high) // 2
    trace.append(("R", _addr(BASE_ARR, mid)))
    trace.append(("R", _addr(BASE_ARR, high)))
    arr[mid], arr[high] = arr[high], arr[mid]
    trace.append(("W", _addr(BASE_ARR, mid)))
    trace.append(("W", _addr(BASE_ARR, high)))

    trace.append(("R", _addr(BASE_ARR, high)))
    pivot = arr[high]
    i = low - 1

    for j in range(low, high):
        trace.append(("R", _addr(BASE_ARR, j)))
        if arr[j] <= pivot:
            i += 1
            if i != j:
                trace.append(("R", _addr(BASE_ARR, i)))
                trace.append(("R", _addr(BASE_ARR, j)))
                arr[i], arr[j] = arr[j], arr[i]
                trace.append(("W", _addr(BASE_ARR, i)))
                trace.append(("W", _addr(BASE_ARR, j)))

    i += 1
    if i != high:
        trace.append(("R", _addr(BASE_ARR, i)))
        trace.append(("R", _addr(BASE_ARR, high)))
        arr[i], arr[high] = arr[high], arr[i]
        trace.append(("W", _addr(BASE_ARR, i)))
        trace.append(("W", _addr(BASE_ARR, high)))
    return i


def run_sorting_workload(size: int, algorithm: str = "Merge Sort", seed: int = 42) -> Dict:
    """
    Execute Merge Sort or Quick Sort on identical seeded input data
    and return the generated memory-access trace.
    """
    algo = algorithm.strip()
    if algo not in ("Merge Sort", "Quick Sort"):
        raise ValueError(f"Unsupported sorting algorithm '{algorithm}'. Use 'Merge Sort' or 'Quick Sort'.")

    if size < 4 or size > 4096:
        raise ValueError("Sorting input size must be between 4 and 4096.")

    arr = _generate_input_array(size, seed=seed)
    trace: List[Tuple[str, int]] = []

    if algo == "Merge Sort":
        temp = [0] * size
        _merge_sort(arr, temp, 0, size - 1, trace)
        ranges = {
            "Array": f"0x{BASE_ARR:08X} - 0x{BASE_ARR + size * ELEMENT_SIZE - 1:08X}",
            "Temp Buffer": f"0x{BASE_TEMP:08X} - 0x{BASE_TEMP + size * ELEMENT_SIZE - 1:08X}",
        }
    else:
        _quick_sort(arr, 0, size - 1, trace)
        ranges = {
            "Array": f"0x{BASE_ARR:08X} - 0x{BASE_ARR + size * ELEMENT_SIZE - 1:08X}",
        }

    # Verify correctness (actual sorting happened!)
    assert arr == sorted(arr), f"{algo} failed to sort input correctly."

    return {
        "workload_name": "Sorting Algorithms",
        "algorithm": algo,
        "input_size": str(size),
        "element_size": ELEMENT_SIZE,
        "address_ranges": ranges,
        "trace": trace,
    }
