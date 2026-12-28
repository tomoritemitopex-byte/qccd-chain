"""The calibration ledger: append-only, in-force windows, rollback-proof."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .snapshot import CalibrationSnapshot, SnapshotError, quality_gate


class RollbackError(SnapshotError):
    """A device cannot remember better days: new snapshots must be
    measured after the last one."""


@dataclass
class CalibrationLedger:
    device_id: str
    max_age: float
    min_spam_fidelity: float = 0.98
    min_two_qubit_fidelity: float = 0.95
    snapshots: List[CalibrationSnapshot] = field(default_factory=list)

    def append(self, snapshot: CalibrationSnapshot) -> None:
        if snapshot.device_id != self.device_id:
            raise SnapshotError(
                f"snapshot is for {snapshot.device_id}, ledger is {self.device_id}"
            )
        if self.snapshots and snapshot.measured_at <= self.snapshots[-1].measured_at:
            raise RollbackError(
                f"snapshot at {snapshot.measured_at} not after last "
                f"{self.snapshots[-1].measured_at}: rollback refused"
            )
        self.snapshots.append(snapshot)

    def in_force_at(self, t: float) -> Optional[CalibrationSnapshot]:
        """The latest snapshot measured at or before t. Beyond max_age
        there is no in-force snapshot: the device is flying blind."""
        candidates = [s for s in self.snapshots if s.measured_at <= t]
        if not candidates:
            return None
        latest = candidates[-1]
        if t - latest.measured_at > self.max_age:
            return None
        return latest

    def check_mint(
        self, readout_at: float, claimed_hash: bytes
    ) -> list:
        """The block-side rule: claimed calibration hash must match the
        snapshot in force at readout, which must still pass quality
        gates. Returns problems; empty means the mint was legal."""
        problems = []
        snapshot = self.in_force_at(readout_at)
        if snapshot is None:
            problems.append(
                "no calibration in force at readout time: snapshot expired or absent"
            )
            return problems
        if snapshot.hash() != claimed_hash:
            problems.append(
                "calibration hash mismatch: block claims a snapshot "
                "that was not in force at readout"
            )
        problems.extend(quality_gate(snapshot, self.min_spam_fidelity, self.min_two_qubit_fidelity))
        return problems
