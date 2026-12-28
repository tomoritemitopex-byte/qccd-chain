"""Committee tests: agreement is physics, disagreement is a counted fault."""
from __future__ import annotations

import unittest

from ghz_committee import (
    H2_1,
    PLANES,
    CommitteeError,
    DeviceProfile,
    GhzCommittee,
    HonestDisagreement,
    RoundResult,
    SimulatedGhzSource,
    UnentangledSource,
    disagreement_threshold,
)

NOISY = DeviceProfile(name="noisy", spam_fidelity=0.90, readout_time_ms=0.0)


class TestContract(unittest.TestCase):
    def test_needs_a_follower(self):
        with self.assertRaises(CommitteeError):
            GhzCommittee(["solo"])

    def test_unique_members(self):
        with self.assertRaises(CommitteeError):
            GhzCommittee(["a", "a"])

    def test_honest_entropy_is_always_false(self):
        c = GhzCommittee(["lead", "val-1"])
        self.assertFalse(c.honest_entropy)

    def test_bad_profile_refused(self):
        with self.assertRaises(CommitteeError):
            DeviceProfile(name="x", spam_fidelity=1.5)


class TestThreshold(unittest.TestCase):
    def test_threshold_derived_from_profile(self):
        low = disagreement_threshold(H2_1)
        self.assertGreaterEqual(low, 0.005)
        self.assertLess(low, 0.05)

    def test_noisy_profile_higher_threshold(self):
        self.assertGreater(disagreement_threshold(NOISY), disagreement_threshold(H2_1))

    def test_perfect_device_sits_at_floor(self):
        perfect = DeviceProfile(name="perfect", spam_fidelity=1.0)
        self.assertEqual(disagreement_threshold(perfect), 0.005)

    def test_floor_is_hostile_to_faults(self):
        """Even a perfect device refuses 5% disagreement."""
        perfect = DeviceProfile(name="perfect", spam_fidelity=1.0)
        self.assertLess(disagreement_threshold(perfect), 0.05)


class TestRoundResult(unittest.TestCase):
    def test_failed_round_result_shape(self):
        result = RoundResult(
            lead="a",
            lead_bits=[0] * PLANES,
            follower_bits={"b": [1] * PLANES},
            disagreement_rates={"b": 1.0},
            threshold=0.005,
            source_tag="TEST",
        )
        self.assertFalse(result.passed)

    def test_passing_round_result_shape(self):
        result = RoundResult(
            lead="a",
            lead_bits=[0] * PLANES,
            follower_bits={"b": [0] * PLANES},
            disagreement_rates={"b": 0.0},
            threshold=0.005,
            source_tag="TEST",
        )
        self.assertTrue(result.passed)

    def test_outcome_is_32_bytes(self):
        result = RoundResult(
            lead="a",
            lead_bits=[0] * PLANES,
            follower_bits={},
            disagreement_rates={},
            threshold=0.005,
            source_tag="TEST",
        )
        self.assertEqual(len(result.outcome), 32)

    def test_bad_bit_count_refused(self):
        result = RoundResult(
            lead="a",
            lead_bits=[0] * 10,
            follower_bits={},
            disagreement_rates={},
            threshold=0.005,
            source_tag="TEST",
        )
        with self.assertRaises(CommitteeError):
            result.outcome


class TestAgreement(unittest.TestCase):
    def test_simulated_pair_passes(self):
        c = GhzCommittee(["lead", "val-1"])
        result = c.prepare()
        self.assertTrue(result.passed)
        self.assertEqual(result.source_tag, "SIMULATION")

    def test_simulated_trio_passes(self):
        c = GhzCommittee(["lead", "val-1", "val-2"])
        result = c.prepare()
        self.assertEqual(len(result.follower_bits), 2)
        self.assertTrue(result.passed)

    def test_outcomes_vary_across_rounds(self):
        c = GhzCommittee(["lead", "val-1"])
        outcomes = {c.prepare().outcome for _ in range(4)}
        self.assertGreater(len(outcomes), 1)

    def test_perfect_injected_source_near_zero_disagreement(self):
        def perfect(k, n):
            return [(0,) * k for _ in range(n)]

        # A noiseless device removes SPAM flips, so a perfect source is
        # deterministic: zero disagreement. (With the H2-1 profile, SPAM
        # noise is random and can legitimately exceed 0.005 on a 256-bit
        # round; threshold handling is covered by the tests above.)
        perfect_device = DeviceProfile("perfect", spam_fidelity=1.0, readout_time_ms=0.0)
        c = GhzCommittee(["lead", "val-1"], profile=perfect_device, shot_source=perfect)
        result = c.prepare()
        self.assertEqual(result.disagreement_rates["val-1"], 0.0)

    def test_unentangled_follower_fails_loudly(self):
        """A follower with NO entanglement disagrees ~50% of the time —
        physics' signature of a missing Bell pair. The committee must
        refuse, loudly, after exhausting attempts."""
        c = GhzCommittee(["lead", "val-1"], shot_source=UnentangledSource())
        with self.assertRaises(HonestDisagreement) as ctx:
            c.prepare()
        self.assertIn("3 attempts", str(ctx.exception))

    def test_failed_attempts_all_counted(self):
        c = GhzCommittee(["lead", "val-1"], shot_source=UnentangledSource(), max_attempts=2)
        rounds = []
        try:
            c.prepare()
        except HonestDisagreement:
            pass
        self.assertGreaterEqual(c.last_result.disagreement_rates["val-1"], 0.4)


class TestShotSourceContract(unittest.TestCase):
    def test_short_shot_batch_refused(self):
        def short(k, n):
            return [(0,) * k for _ in range(n - 1)]

        c = GhzCommittee(["lead", "val-1"], shot_source=short, max_attempts=1)
        with self.assertRaises(CommitteeError):
            c.prepare()

    def test_wrong_width_shots_refused(self):
        def wrong(k, n):
            return [(0,) * (k + 1) for _ in range(n)]

        c = GhzCommittee(["lead", "val-1"], shot_source=wrong, max_attempts=1)
        with self.assertRaises(CommitteeError):
            c.prepare()

    def test_custom_source_tagged_custom(self):
        def constant(k, n):
            return [(1,) * k for _ in range(n)]

        c = GhzCommittee(["lead", "val-1"], shot_source=constant)
        self.assertEqual(c.prepare().source_tag, "CUSTOM")


if __name__ == "__main__":
    unittest.main()
