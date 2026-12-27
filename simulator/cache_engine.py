"""
Cache Lab — Core Byte-Addressed Cache Simulation Engine

Address Decomposition (32-bit byte-addressed memory):
  |  Tag (tag_bits)  |  Set Index (index_bits)  |  Block Offset (offset_bits)  |

  offset_bits = log2(block_size)
  index_bits  = log2(num_sets)   (0 for Fully Associative)
  tag_bits    = 32 - index_bits - offset_bits

Statistics:
  Hit Rate  = (Cache Hits / Total Accesses) * 100
  Miss Rate = (Cache Misses / Total Accesses) * 100
"""

import random
from typing import Any, Dict, List, Optional, Tuple

from .organizations import resolve_cache_geometry
from .replacement import get_replacement_policy


class CacheSimulator:
    """Simulates a configurable byte-addressed cache."""

    def __init__(
        self,
        capacity_bytes: int,
        block_size_bytes: int,
        organization: str,
        associativity: int = 1,
        replacement_policy: str = "LRU",
        address_bits: int = 32,
        random_seed: int = 42,
    ):
        self.geometry = resolve_cache_geometry(
            capacity_bytes=capacity_bytes,
            block_size_bytes=block_size_bytes,
            organization=organization,
            associativity=associativity,
            address_bits=address_bits,
        )

        self.organization = self.geometry["organization"]
        self.capacity_bytes = self.geometry["capacity_bytes"]
        self.block_size_bytes = self.geometry["block_size_bytes"]
        self.num_sets = self.geometry["num_sets"]
        self.ways = self.geometry["ways"]
        self.num_blocks = self.geometry["num_blocks"]
        self.offset_bits = self.geometry["offset_bits"]
        self.index_bits = self.geometry["index_bits"]
        self.tag_bits = self.geometry["tag_bits"]
        self.address_bits = self.geometry["address_bits"]

        # Direct Mapped cache uses fixed mapping (no configurable replacement policy)
        if self.organization == "Direct Mapped":
            self.replacement_policy_name = "Fixed (N/A)"
            self.policy = None
        else:
            self.policy = get_replacement_policy(replacement_policy)
            self.replacement_policy_name = self.policy.name

        self.rng = random.Random(random_seed)
        self.reset()

    def reset(self) -> None:
        """Clear all cache lines and reset counters."""
        self.sets: List[List[Dict[str, Any]]] = [
            [
                {
                    "way": way,
                    "valid": False,
                    "tag": None,
                    "block_addr": None,
                    "last_used": -1,
                    "inserted_at": -1,
                    "last_op": None,
                    "dirty": False,
                }
                for way in range(self.ways)
            ]
            for _ in range(self.num_sets)
        ]
        self.total_accesses = 0
        self.hits = 0
        self.misses = 0
        self.reads = 0
        self.writes = 0
        self.evictions = 0
        self.last_access_info: Optional[Dict[str, Any]] = None

    def decompose_address(self, address: int) -> Tuple[int, int, int]:
        """
        Decompose a byte address into (tag, set_index, block_offset).
        """
        offset_mask = (1 << self.offset_bits) - 1
        offset = address & offset_mask

        if self.index_bits > 0:
            index_mask = (1 << self.index_bits) - 1
            set_index = (address >> self.offset_bits) & index_mask
        else:
            set_index = 0

        tag = address >> (self.offset_bits + self.index_bits)
        return tag, set_index, offset

    def access(self, address: int, op: str = "R") -> Dict[str, Any]:
        """
        Process a single memory access ('R' or 'W') at byte `address`.
        Returns a detailed event dict useful for step-by-step visualization.
        """
        op = (op or "R").strip().upper()
        if op not in ("R", "W"):
            op = "R"

        step = self.total_accesses
        self.total_accesses += 1
        if op == "R":
            self.reads += 1
        else:
            self.writes += 1

        tag, set_index, offset = self.decompose_address(address)
        block_addr = address >> self.offset_bits
        target_set = self.sets[set_index]

        # 1. Check for Cache Hit
        for line in target_set:
            if line["valid"] and line["tag"] == tag:
                self.hits += 1
                line["last_op"] = op
                if op == "W":
                    line["dirty"] = True
                if self.policy is not None:
                    self.policy.on_access(line, step, is_hit=True)
                else:
                    line["last_used"] = step

                event = {
                    "step": step,
                    "address": address,
                    "address_hex": f"0x{address:08X}",
                    "op": op,
                    "tag": tag,
                    "tag_hex": f"0x{tag:X}",
                    "set_index": set_index,
                    "offset": offset,
                    "block_addr": block_addr,
                    "way": line["way"],
                    "result": "HIT",
                    "evicted": False,
                    "evicted_tag_hex": None,
                }
                self.last_access_info = event
                return event

        # 2. Cache Miss — look for an invalid (empty) line first
        self.misses += 1
        evicted = False
        evicted_tag_hex = None

        victim_idx = None
        for idx, line in enumerate(target_set):
            if not line["valid"]:
                victim_idx = idx
                break

        # 3. Set is full — choose a victim using replacement policy (or way 0 for Direct Mapped)
        if victim_idx is None:
            if self.organization == "Direct Mapped":
                victim_idx = 0
            else:
                victim_idx = self.policy.choose_victim(target_set, step, self.rng)
            evicted = True
            self.evictions += 1
            evicted_tag_hex = f"0x{target_set[victim_idx]['tag']:X}"

        victim = target_set[victim_idx]
        victim["valid"] = True
        victim["tag"] = tag
        victim["block_addr"] = block_addr
        victim["last_op"] = op
        victim["dirty"] = (op == "W")

        if self.policy is not None:
            self.policy.on_access(victim, step, is_hit=False)
        else:
            victim["inserted_at"] = step
            victim["last_used"] = step

        event = {
            "step": step,
            "address": address,
            "address_hex": f"0x{address:08X}",
            "op": op,
            "tag": tag,
            "tag_hex": f"0x{tag:X}",
            "set_index": set_index,
            "offset": offset,
            "block_addr": block_addr,
            "way": victim["way"],
            "result": "MISS",
            "evicted": evicted,
            "evicted_tag_hex": evicted_tag_hex,
        }
        self.last_access_info = event
        return event

    def run_trace(
        self,
        trace: List[Tuple[str, int]],
        record_steps: bool = False,
        max_steps: int = 200,
    ) -> Dict[str, Any]:
        """
        Execute a list of (op, address) memory accesses and return statistics
        plus the final cache state snapshot.
        """
        self.reset()
        step_events: List[Dict[str, Any]] = []

        for idx, (op, address) in enumerate(trace):
            event = self.access(address, op)
            if record_steps and idx < max_steps:
                step_events.append(event)

        stats = self.get_stats()
        return {
            "stats": stats,
            "geometry": self.geometry,
            "replacement_policy": self.replacement_policy_name,
            "cache_state": self.get_cache_snapshot(),
            "steps": step_events,
        }

    def get_stats(self) -> Dict[str, Any]:
        """Return exact cache statistics ensuring hit_rate + miss_rate == 100.0."""
        total = self.total_accesses
        if total == 0:
            hit_rate = 0.0
            miss_rate = 0.0
        else:
            hit_rate = round((self.hits / total) * 100.0, 2)
            # Ensure hit_rate + miss_rate always add up to exactly 100.00%
            miss_rate = round(100.0 - hit_rate, 2)

        return {
            "total_accesses": total,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": hit_rate,
            "miss_rate": miss_rate,
            "reads": self.reads,
            "writes": self.writes,
            "evictions": self.evictions,
        }

    def get_cache_snapshot(self, max_sets: int = 64) -> List[Dict[str, Any]]:
        """Return a JSON-serializable snapshot of cache sets and blocks."""
        snapshot = []
        total_sets = len(self.sets)
        display_sets = min(total_sets, max_sets)

        for set_idx in range(display_sets):
            lines = []
            for line in self.sets[set_idx]:
                is_last = (
                    self.last_access_info is not None
                    and self.last_access_info["set_index"] == set_idx
                    and self.last_access_info["way"] == line["way"]
                )
                lines.append({
                    "way": line["way"],
                    "valid": line["valid"],
                    "tag_hex": f"0x{line['tag']:X}" if line["valid"] else "-",
                    "block_addr_hex": f"0x{line['block_addr']:X}" if line["valid"] else "-",
                    "last_used": line["last_used"],
                    "inserted_at": line["inserted_at"],
                    "last_op": line["last_op"] or "-",
                    "dirty": line["dirty"],
                    "is_last": is_last,
                    "last_result": self.last_access_info["result"] if is_last else None,
                })
            snapshot.append({
                "set_index": set_idx,
                "lines": lines,
            })
        return snapshot
