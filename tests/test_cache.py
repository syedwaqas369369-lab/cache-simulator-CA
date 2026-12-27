"""
Cache Lab — Unit Tests for Cache Simulation Engine & Workloads
Run with:
    python -m unittest discover -s tests -v
"""

import unittest

from simulator.cache_engine import CacheSimulator
from workloads.matrix_mult import run_matrix_multiplication
from workloads.sorting import run_sorting_workload
from workloads.traversal import run_traversal_workload


class TestCacheOrganizations(unittest.TestCase):
    def test_direct_mapped_basic_hits_and_conflicts(self):
        # 64B cache, 16B blocks => 4 sets, 1 way each
        sim = CacheSimulator(capacity_bytes=64, block_size_bytes=16, organization="Direct Mapped")
        self.assertEqual(sim.num_sets, 4)
        self.assertEqual(sim.ways, 1)
        self.assertEqual(sim.replacement_policy_name, "Fixed (N/A)")

        # Access 0x00000000 (set 0, tag 0) -> MISS
        self.assertEqual(sim.access(0x00000000, "R")["result"], "MISS")
        # Access 0x00000004 (same block, set 0, tag 0) -> HIT
        self.assertEqual(sim.access(0x00000004, "R")["result"], "HIT")
        # Access 0x00000040 (set 0, tag 1 -> conflict!) -> MISS & EVICT
        ev = sim.access(0x00000040, "W")
        self.assertEqual(ev["result"], "MISS")
        self.assertTrue(ev["evicted"])
        # Re-access 0x00000000 -> MISS (was evicted)
        self.assertEqual(sim.access(0x00000000, "R")["result"], "MISS")

        stats = sim.get_stats()
        self.assertEqual(stats["total_accesses"], 4)
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 3)
        self.assertAlmostEqual(stats["hit_rate"] + stats["miss_rate"], 100.0)

    def test_fully_associative_lru(self):
        # 32B cache, 16B blocks => 1 set, 2 ways
        sim = CacheSimulator(
            capacity_bytes=32, block_size_bytes=16, organization="Fully Associative", replacement_policy="LRU"
        )
        self.assertEqual(sim.num_sets, 1)
        self.assertEqual(sim.ways, 2)

        sim.access(0x0000, "R")  # MISS (load A)
        sim.access(0x0010, "R")  # MISS (load B)
        sim.access(0x0000, "R")  # HIT  (A is now MRU, B is LRU)
        sim.access(0x0020, "R")  # MISS (evicts B, keeps A)
        self.assertEqual(sim.access(0x0000, "R")["result"], "HIT")
        self.assertEqual(sim.access(0x0010, "R")["result"], "MISS")

    def test_fully_associative_fifo_differs_from_lru(self):
        # 32B cache, 16B blocks => 1 set, 2 ways
        sim = CacheSimulator(
            capacity_bytes=32, block_size_bytes=16, organization="Fully Associative", replacement_policy="FIFO"
        )
        sim.access(0x0000, "R")  # MISS (insert A at 0)
        sim.access(0x0010, "R")  # MISS (insert B at 1)
        sim.access(0x0000, "R")  # HIT  (FIFO does NOT refresh A!)
        sim.access(0x0020, "R")  # MISS (evicts A, keeps B)
        self.assertEqual(sim.access(0x0000, "R")["result"], "MISS")

    def test_set_associative_2_4_8_way(self):
        for ways in (2, 4, 8):
            sim = CacheSimulator(
                capacity_bytes=256,
                block_size_bytes=16,
                organization="Set Associative",
                associativity=ways,
                replacement_policy="LRU",
            )
            self.assertEqual(sim.ways, ways)
            self.assertEqual(sim.num_sets, 16 // ways)

    def test_random_replacement_evicts_valid_line(self):
        sim = CacheSimulator(
            capacity_bytes=32,
            block_size_bytes=16,
            organization="Fully Associative",
            replacement_policy="Random",
            random_seed=7,
        )
        sim.access(0x0000, "R")
        sim.access(0x0010, "R")
        ev = sim.access(0x0020, "R")
        self.assertEqual(ev["result"], "MISS")
        self.assertTrue(ev["evicted"])
        self.assertIn(ev["way"], (0, 1))

    def test_invalid_configurations_raise(self):
        with self.assertRaises(ValueError):
            CacheSimulator(capacity_bytes=100, block_size_bytes=16, organization="Direct Mapped")
        with self.assertRaises(ValueError):
            CacheSimulator(capacity_bytes=32, block_size_bytes=64, organization="Direct Mapped")
        with self.assertRaises(ValueError):
            CacheSimulator(
                capacity_bytes=64, block_size_bytes=32, organization="Set Associative", associativity=4
            )
        with self.assertRaises(ValueError):
            CacheSimulator(
                capacity_bytes=64, block_size_bytes=16, organization="Set Associative", associativity=3
            )

    def test_address_decomposition(self):
        # 256B cache, 16B blocks, 2-way => 8 sets -> offset=4 bits, index=3 bits, tag=25 bits
        sim = CacheSimulator(
            capacity_bytes=256, block_size_bytes=16, organization="Set Associative", associativity=2
        )
        self.assertEqual(sim.offset_bits, 4)
        self.assertEqual(sim.index_bits, 3)
        self.assertEqual(sim.tag_bits, 25)

        tag, idx, off = sim.decompose_address(0x001000A5)
        self.assertEqual(off, 0x5)
        self.assertEqual(idx, (0x001000A5 >> 4) & 0x7)
        self.assertEqual(tag, 0x001000A5 >> 7)


class TestWorkloads(unittest.TestCase):
    def test_matrix_mult_generates_rw_traces_and_ikj_beats_ijk(self):
        ijk = run_matrix_multiplication(16, "IJK")
        ikj = run_matrix_multiplication(16, "IKJ")
        self.assertGreater(len(ijk["trace"]), 0)
        self.assertGreater(len(ikj["trace"]), 0)

        sim_ijk = CacheSimulator(1024, 32, "Set Associative", associativity=4, replacement_policy="LRU")
        sim_ikj = CacheSimulator(1024, 32, "Set Associative", associativity=4, replacement_policy="LRU")
        r_ijk = sim_ijk.run_trace(ijk["trace"])["stats"]
        r_ikj = sim_ikj.run_trace(ikj["trace"])["stats"]
        self.assertGreater(r_ikj["hit_rate"], r_ijk["hit_rate"])

    def test_sorting_workloads_produce_valid_traces(self):
        ms = run_sorting_workload(64, "Merge Sort")
        qs = run_sorting_workload(64, "Quick Sort")
        self.assertGreater(len(ms["trace"]), 0)
        self.assertGreater(len(qs["trace"]), 0)
        self.assertTrue(any(op == "W" for op, _ in ms["trace"]))
        self.assertTrue(any(op == "W" for op, _ in qs["trace"]))

    def test_traversal_array_beats_linked_list(self):
        arr = run_traversal_workload(128, "Array Traversal")
        ll = run_traversal_workload(128, "Linked List Traversal")

        sim_arr = CacheSimulator(512, 32, "Direct Mapped")
        sim_ll = CacheSimulator(512, 32, "Direct Mapped")
        r_arr = sim_arr.run_trace(arr["trace"])["stats"]
        r_ll = sim_ll.run_trace(ll["trace"])["stats"]
        self.assertGreater(r_arr["hit_rate"], r_ll["hit_rate"])


if __name__ == "__main__":
    unittest.main()
