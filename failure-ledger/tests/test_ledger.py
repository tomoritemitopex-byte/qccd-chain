"""Property tests: binding, tamper evidence, no-tx rule, chain survival."""
from __future__ import annotations

import unittest

from failure_ledger import (
    Block,
    BrokenLink,
    FailureLedger,
    LedgerError,
    UnboundMarker,
    beacon_of,
    commitment_of,
    failure_marker,
)


def ledger() -> FailureLedger:
    return FailureLedger(backend_name="committee")


def success(ln: FailureLedger, miner="m") -> Block:
    return ln.record_success(miner, b"\x01" * 32, b"\x02" * 32)


class TestSuccessBlocks(unittest.TestCase):
    def test_honest_chain_verifies(self):
        ln = ledger()
        for _ in range(3):
            success(ln)
        self.assertEqual(ln.verify(), [])

    def test_commitment_binds_salt_and_serial(self):
        ln = ledger()
        block = success(ln)
        self.assertEqual(block.commitment, commitment_of(b"\x01" * 32, 1))

    def test_beacon_binds_outcome_salt_serial(self):
        ln = ledger()
        block = success(ln)
        self.assertEqual(block.beacon, beacon_of(b"\x02" * 32, b"\x01" * 32, 1))

    def test_wrong_height_refused(self):
        ln = ledger()
        block = Block(
            height=5, prev_hash=ln.tip.hash, miner="m", backend="committee",
            salt=b"\x01" * 32, outcome=b"\x02" * 32,
            beacon=beacon_of(b"\x02" * 32, b"\x01" * 32, 5),
            commitment=commitment_of(b"\x01" * 32, 5),
        )
        with self.assertRaises(BrokenLink):
            ln._validate_link(block)

    def test_backend_mismatch_refused(self):
        ln = ledger()
        with self.assertRaises(LedgerError):
            FailureLedger(backend_name="committee")._validate_success(
                Block(height=1, prev_hash=ln.tip.hash, miner="m", backend="other")
            )


class TestFailureBlocks(unittest.TestCase):
    def test_failure_block_records_fault(self):
        ln = ledger()
        block = ln.record_failure("readout disagreement beyond threshold")
        self.assertTrue(block.failure)
        self.assertEqual(ln.verify(), [])

    def test_failure_marker_binds_position_and_reason(self):
        ln = ledger()
        success(ln)
        block = ln.record_failure("ion drift")
        self.assertEqual(block.beacon, failure_marker(block.prev_hash, "ion drift"))

    def test_tampered_reason_unbinds_marker(self):
        ln = ledger()
        success(ln)
        block = ln.record_failure("ion drift")
        block.failure_reason = "totally fine actually"
        problems = ln.verify()
        self.assertTrue(any("failure marker" in p for p in problems))

    def test_failure_block_carries_no_entropy(self):
        ln = ledger()
        success(ln)
        block = ln.record_failure("fault")
        self.assertIsNone(block.salt)
        self.assertEqual(block.outcome, b"")

    def test_failure_block_with_entropy_claim_refused(self):
        ln = ledger()
        success(ln)
        forged = Block(
            height=2, prev_hash=ln.tip.hash, miner="committee", backend="committee",
            salt=b"\x03" * 32, outcome=b"\x04" * 32,
            beacon=failure_marker(ln.tip.hash, "fault"),
            failure=True, failure_reason="fault",
        )
        with self.assertRaises(LedgerError):
            ln._validate_failure(forged)

    def test_unnamed_fault_refused(self):
        ln = ledger()
        with self.assertRaises(LedgerError):
            ln.record_failure("")

    def test_chain_survives_what_the_device_did_not(self):
        ln = ledger()
        success(ln)
        ln.record_failure("calibration expired")
        block = success(ln)
        self.assertEqual(block.height, 3)
        self.assertEqual(ln.verify(), [])

    def test_no_rollback(self):
        """A fault is permanent public record; nothing rewinds it."""
        ln = ledger()
        success(ln)
        fault = ln.record_failure("fault")
        success(ln)
        self.assertEqual(ln.blocks[2], fault)
        self.assertEqual(ln.fault_counts(), {"fault": 1})


class TestFaultStatistics(unittest.TestCase):
    def test_counts_by_reason(self):
        ln = ledger()
        success(ln)
        ln.record_failure("a")
        success(ln)
        ln.record_failure("a")
        ln.record_failure("b")
        self.assertEqual(ln.fault_counts(), {"a": 2, "b": 1})

    def test_healthy_ledger_counts_nothing(self):
        ln = ledger()
        success(ln)
        self.assertEqual(ln.fault_counts(), {})


class TestTamperEvidence(unittest.TestCase):
    def test_replaced_outcome_breaks_verify(self):
        ln = ledger()
        block = success(ln)
        block.outcome = b"\xff" * 32
        problems = ln.verify()
        self.assertTrue(any("beacon unbound" in p for p in problems))

    def test_broken_link_detected(self):
        ln = ledger()
        success(ln)
        ln.blocks[1].height = 9
        problems = ln.verify()
        self.assertTrue(problems)

    def test_deleted_block_detected(self):
        ln = ledger()
        success(ln)
        success(ln)
        del ln.blocks[1]
        problems = ln.verify()
        self.assertTrue(problems)

    def test_honest_entropy_flag_cannot_drift(self):
        ln = ledger()
        block = success(ln)
        block.honest_entropy = True
        problems = ln.verify()
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
