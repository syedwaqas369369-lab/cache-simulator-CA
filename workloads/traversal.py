"""
Cache Lab — Workload 3: Array vs Linked List Traversal

Compares spatial locality of:
  - Sequential Array Traversal (contiguous elements)
  - Linked List Traversal (non-contiguous simulated node addresses)

Separate, non-overlapping address ranges:
  - Array:       0x00600000  (contiguous, ELEMENT_SIZE = 4 bytes)
  - Linked List: 0x00700000  (non-contiguous scattered heap-like node addresses)

Address formula:
  Array:       Address = BASE_ARRAY + (index * ELEMENT_SIZE)
  Linked List: Address = BASE_LIST  + (shuffled_slot * NODE_STRIDE)
"""

import random
from typing import Dict, List, Optional, Tuple


ELEMENT_SIZE = 4
BASE_ARRAY = 0x00600000
BASE_LIST = 0x00700000
NODE_SIZE = 16      # value + next pointer + padding
NODE_STRIDE = 128   # spaced across different cache blocks to simulate fragmented heap allocation


class _Node:
    def __init__(self, value: int, address: int):
        self.value = value
        self.address = address
        self.next: Optional["_Node"] = None


def run_traversal_workload(size: int, algorithm: str = "Array Traversal", seed: int = 42, passes: int = 2) -> Dict:
    """
    Execute sequential array traversal or linked list traversal and record
    all memory accesses (reads during traversal, plus initial writes during setup
    only if desired — here we measure pure traversal passes so locality differences stand out clearly).
    """
    algo = algorithm.strip()
    if algo not in ("Array Traversal", "Linked List Traversal"):
        raise ValueError(
            f"Unsupported traversal algorithm '{algorithm}'. Use 'Array Traversal' or 'Linked List Traversal'."
        )

    if size < 4 or size > 4096:
        raise ValueError("Traversal input size must be between 4 and 4096.")

    rng = random.Random(seed)
    values = [rng.randint(1, 100) for _ in range(size)]
    trace: List[Tuple[str, int]] = []

    if algo == "Array Traversal":
        # Address = Base Address + (Index * Element Size)
        total = 0
        for _ in range(passes):
            for idx in range(size):
                addr = BASE_ARRAY + (idx * ELEMENT_SIZE)
                trace.append(("R", addr))
                total += values[idx]
        # Write final checksum at end of array region
        trace.append(("W", BASE_ARRAY + (size * ELEMENT_SIZE)))
        ranges = {
            "Contiguous Array": f"0x{BASE_ARRAY:08X} - 0x{BASE_ARRAY + (size + 1) * ELEMENT_SIZE - 1:08X}",
        }
        elem_size = ELEMENT_SIZE
    else:
        # Build a linked list whose nodes live at non-contiguous scattered addresses
        slots = list(range(size))
        rng.shuffle(slots)

        head = _Node(values[0], BASE_LIST + (slots[0] * NODE_STRIDE))
        current = head
        for i in range(1, size):
            node = _Node(values[i], BASE_LIST + (slots[i] * NODE_STRIDE))
            current.next = node
            current = node

        total = 0
        for _ in range(passes):
            node = head
            while node is not None:
                # Read node->value and node->next pointer
                trace.append(("R", node.address))
                trace.append(("R", node.address + 4))
                total += node.value
                node = node.next
        # Write final checksum outside node slots
        trace.append(("W", BASE_LIST + (size * NODE_STRIDE)))
        ranges = {
            "Linked List Nodes (Non-contiguous)": f"0x{BASE_LIST:08X} - 0x{BASE_LIST + size * NODE_STRIDE:08X}",
        }
        elem_size = NODE_SIZE

    return {
        "workload_name": "Array vs Linked List",
        "algorithm": algo,
        "input_size": str(size),
        "element_size": elem_size,
        "address_ranges": ranges,
        "trace": trace,
    }
