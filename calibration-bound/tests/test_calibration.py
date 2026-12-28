"""Property tests: binding, expiry, quality gates, rollback — and the
day the device dies, nobody has to vote about it."""
from __future__ import annotations

import os
import unittest

from calibration_bound.ledger import CalibrationLedger, RollbackError
from calibration_bound.snapshot import (
    CalibrationSnapshot,
    SnapshotError,
    quality_gate,
)


def snap(device_id="dev", measured_at=0.0, spam=0.999, two_q=0.999, **extra):
    fields = dict(
        device_id=device_id,
        measured_at=measured_at,
        spam_fidelity=spam,
        two_qubit_fidelity=two_q,
        gate_time_us=50.0,
        shuttle_time_us=100.0,
        readout_time_ms=10.0,
    )
    fields.update(extra)
    return CalibrationSnapshot(**fields)


class TestSnapshots(unittest.TestCase):
    def test_hash_binds_every_field(self):
        base = snap()
        mutations = {
            "device_id": dict(device_id="other"),
            "measured_at": dict(measured_at=1.0),
            "spam_fidelity": dict(spam_fidelity=0.99),
            "two_qubit_fidelity": dict(two_qubit_fidelity=0.99),
            "gate_time_us": dict(gate_time_us=51.0),
        }
        for field, kwargs in mutations.items():
            mutated = snap(**kwargs)
            self.assertNotEqual(base.hash(), mutated.hash(), f"hash ignores {field}")

    def test_snapshot_canonical_and_deterministic(self):
        self.assertEqual(snap().hash(), snap().hash())

    def test_invalid_fidelities_rejected(self):
        with self.assertRaises(SnapshotError):
            snap(spam=1.5)
        with self.assertRaises(SnapshotError):
            snap(two_q=0.0)
        with self.assertRaises(SnapshotError):
            snap().__class__(**{**snap().__dict__, "gate_time_us": -1})


class TestQualityGate(unittest.TestCase):
    def test_healthy_device_passes(self):
        self.assertEqual(quality_gate(snap(spam=0.999, two_q=0.999)), [])

    def test_drifted_spam_fails(self):
        problems = quality_gate(snap(spam=0.90))
        self.assertTrue(any("spam" in p for p in problems))

    def test_degraded_gates_fail(self):
        problems = quality_gate(snap(two_q=0.80))
        self.assertTrue(any("two-qubit" in p for p in problems))


class TestLedger(unittest.TestCase):
    def test_rollback_refused(self):
        ledger = CalibrationLedger(device_id="dev", max_age=100.0)
        ledger.append(snap(measured_at=10.0))
        with self.assertRaises(RollbackError):
            ledger.append(snap(measured_at=5.0))

    def test_wrong_device_refused(self):
        ledger = CalibrationLedger(device_id="dev", max_age=100.0)
        with self.assertRaises(SnapshotError):
            ledger.append(snap(device_id="other"))

    def test_snapshot_expires(self):
        ledger = CalibrationLedger(device_id="dev", max_age=10.0)
        ledger.append(snap(measured_at=0.0))
        self.assertIsNone(ledger.in_force_at(11.0))
        self.assertIsNotNone(ledger.in_force_at(5.0))

    def test_newest_snapshot_in_force(self):
        ledger = CalibrationLedger(device_id="dev", max_age=100.0)
        ledger.append(snap(measured_at=0.0))
        ledger.append(snap(measured_at=50.0))
        self.assertEqual(ledger.in_force_at(60.0).measured_at, 50.0)


class TestMintRules(unittest.TestCase):
    def _ledger(self):
        ledger = CalibrationLedger(device_id="dev", max_age=100.0)
        ledger.append(snap(measured_at=0.0))
        return ledger

    def test_legal_mint(self):
        ledger = self._ledger()
        self.assertEqual(ledger.check_mint(5.0, ledger.snapshots[0].hash()), [])

    def test_stale_hash_rejected(self):
        ledger = self._ledger()
        ledger.append(snap(measured_at=50.0))
        problems = ledger.check_mint(60.0, ledger.snapshots[0].hash())
        self.assertTrue(any("mismatch" in p for p in problems))

    def test_forged_hash_rejected(self):
        ledger = self._ledger()
        problems = ledger.check_mint(5.0, os.urandom(32))
        self.assertTrue(any("mismatch" in p for p in problems))

    def test_expired_calibration_blocks_mint(self):
        ledger = self._ledger()
        problems = ledger.check_mint(1000.0, ledger.snapshots[0].hash())
        self.assertTrue(any("expired" in p for p in problems))

    def test_drifted_device_cannot_mint_no_vote_needed(self):
        """The whole rung in one test: device degrades, new snapshot
        records it honestly, quality gate refuses mints. Silence."""
        ledger = CalibrationLedger(device_id="dev", max_age=1000.0)
        ledger.append(snap(measured_at=0.0, spam=0.999))
        ledger.append(snap(measured_at=100.0, spam=0.90))
        problems = ledger.check_mint(150.0, ledger.snapshots[1].hash())
        self.assertTrue(any("below minimum" in p for p in problems))

    def test_rollback_cannot_resurrect_good_days(self):
        """A device (or its operator) cannot mint under an old good
        snapshot after it degraded: the ledger's in-force window pins
        the truth, and the old hash mismatches the current snapshot."""
        ledger = CalibrationLedger(device_id="dev", max_age=1000.0)
        good = snap(measured_at=0.0, spam=0.999)
        ledger.append(good)
        bad = snap(measured_at=100.0, spam=0.90)
        ledger.append(bad)
        problems = ledger.check_mint(150.0, good.hash())
        self.assertTrue(
            any("mismatch" in p for p in problems)
            and any("below minimum" in p for p in problems)
        )


if __name__ == "__main__":
    unittest.main()
