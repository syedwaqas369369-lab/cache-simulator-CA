"""
Cache Lab — Cache Organizations Module
Translates user-facing cache organization names and associativity values
into validated geometry parameters (num_blocks, num_sets, ways).
"""

import math
from typing import Dict


VALID_ORGANIZATIONS = (
    "Direct Mapped",
    "Fully Associative",
    "Set Associative",
)

VALID_SET_ASSOC_WAYS = (2, 4, 8)


def is_power_of_two(value: int) -> bool:
    """Return True if value is a positive power of two."""
    return isinstance(value, int) and value > 0 and (value & (value - 1)) == 0


def resolve_cache_geometry(
    capacity_bytes: int,
    block_size_bytes: int,
    organization: str,
    associativity: int = 1,
    address_bits: int = 32,
) -> Dict[str, int]:
    """
    Validate configuration and compute cache geometry and address bit splits.

    Returns a dictionary containing:
      - capacity_bytes, block_size_bytes, organization, associativity
      - num_blocks, num_sets, ways
      - offset_bits, index_bits, tag_bits, address_bits
    """
    if not isinstance(capacity_bytes, int) or not is_power_of_two(capacity_bytes):
        raise ValueError(f"Cache capacity ({capacity_bytes} B) must be a positive power of 2.")

    if not isinstance(block_size_bytes, int) or not is_power_of_two(block_size_bytes):
        raise ValueError(f"Block size ({block_size_bytes} B) must be a positive power of 2.")

    if capacity_bytes < block_size_bytes:
        raise ValueError(
            f"Cache capacity ({capacity_bytes} B) must be greater than or equal to block size ({block_size_bytes} B)."
        )

    num_blocks = capacity_bytes // block_size_bytes
    org = (organization or "").strip()

    if org == "Direct Mapped":
        ways = 1
        num_sets = num_blocks
    elif org == "Fully Associative":
        ways = num_blocks
        num_sets = 1
    elif org == "Set Associative":
        if not isinstance(associativity, int) or associativity not in VALID_SET_ASSOC_WAYS:
            raise ValueError(
                f"Set Associative cache requires associativity in {VALID_SET_ASSOC_WAYS}, got {associativity}."
            )
        if num_blocks < associativity or num_blocks % associativity != 0:
            raise ValueError(
                f"Invalid configuration: {num_blocks} total blocks cannot be divided into {associativity}-way sets. "
                f"Increase cache capacity or reduce block size/associativity."
            )
        ways = associativity
        num_sets = num_blocks // ways
    else:
        raise ValueError(
            f"Unsupported cache organization '{organization}'. Choose from: {', '.join(VALID_ORGANIZATIONS)}."
        )

    offset_bits = int(math.log2(block_size_bytes))
    index_bits = int(math.log2(num_sets)) if num_sets > 1 else 0
    tag_bits = address_bits - index_bits - offset_bits

    if tag_bits < 1:
        raise ValueError(
            f"Invalid address bit split for {address_bits}-bit address: "
            f"offset={offset_bits}, index={index_bits}, tag={tag_bits}."
        )

    return {
        "capacity_bytes": capacity_bytes,
        "block_size_bytes": block_size_bytes,
        "organization": org,
        "associativity": ways,
        "num_blocks": num_blocks,
        "num_sets": num_sets,
        "ways": ways,
        "offset_bits": offset_bits,
        "index_bits": index_bits,
        "tag_bits": tag_bits,
        "address_bits": address_bits,
    }
