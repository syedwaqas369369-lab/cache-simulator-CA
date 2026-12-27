"""
Cache Lab — Replacement Policies Module
Supports:
  - LRU (Least Recently Used)
  - FIFO (First-In, First-Out)
  - Random Replacement
"""

import random
from typing import List, Optional


VALID_POLICIES = ("LRU", "FIFO", "Random")


class ReplacementPolicy:
    """Base interface for cache replacement policies."""

    name = "BASE"

    def choose_victim(self, set_lines: List[dict], current_step: int, rng: random.Random) -> int:
        """Return the index of the cache line inside `set_lines` to evict."""
        raise NotImplementedError

    def on_access(self, line: dict, current_step: int, is_hit: bool) -> None:
        """Update metadata when a cache line is accessed or newly filled."""
        raise NotImplementedError


class LRUPolicy(ReplacementPolicy):
    """Evicts the block with the oldest last-used timestamp."""

    name = "LRU"

    def choose_victim(self, set_lines: List[dict], current_step: int, rng: random.Random) -> int:
        return min(range(len(set_lines)), key=lambda i: set_lines[i]["last_used"])

    def on_access(self, line: dict, current_step: int, is_hit: bool) -> None:
        line["last_used"] = current_step
        if not is_hit:
            line["inserted_at"] = current_step


class FIFOPolicy(ReplacementPolicy):
    """Evicts the block that was inserted earliest (ignores subsequent hits)."""

    name = "FIFO"

    def choose_victim(self, set_lines: List[dict], current_step: int, rng: random.Random) -> int:
        return min(range(len(set_lines)), key=lambda i: set_lines[i]["inserted_at"])

    def on_access(self, line: dict, current_step: int, is_hit: bool) -> None:
        line["last_used"] = current_step
        if not is_hit:
            line["inserted_at"] = current_step


class RandomPolicy(ReplacementPolicy):
    """Evicts a uniformly random block from the set."""

    name = "Random"

    def choose_victim(self, set_lines: List[dict], current_step: int, rng: random.Random) -> int:
        return rng.randrange(len(set_lines))

    def on_access(self, line: dict, current_step: int, is_hit: bool) -> None:
        line["last_used"] = current_step
        if not is_hit:
            line["inserted_at"] = current_step


def get_replacement_policy(policy_name: str) -> ReplacementPolicy:
    """Factory returning a replacement policy instance by name."""
    normalized = (policy_name or "LRU").strip().upper()
    if normalized == "LRU":
        return LRUPolicy()
    if normalized == "FIFO":
        return FIFOPolicy()
    if normalized in ("RANDOM", "RAND"):
        return RandomPolicy()
    raise ValueError(f"Unsupported replacement policy '{policy_name}'. Choose from: {', '.join(VALID_POLICIES)}.")
