"""Calibration snapshots: the device's measured self, hashed."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass


class SnapshotError(Exception):
    pass


class QualityGateFailed(SnapshotError):
    """The device's measured state cannot mint valid blocks."""


@dataclass(frozen=True)
class CalibrationSnapshot:
    device_id: str
    measured_at: float
    spam_fidelity: float
    two_qubit_fidelity: float
    gate_time_us: float
    shuttle_time_us: float
    readout_time_ms: float

    def __post_init__(self):
        if not 0 < self.spam_fidelity <= 1:
            raise SnapshotError("spam_fidelity must be in (0, 1]")
        if not 0 < self.two_qubit_fidelity <= 1:
            raise SnapshotError("two_qubit_fidelity must be in (0, 1]")
        if min(self.gate_time_us, self.shuttle_time_us, self.readout_time_ms) <= 0:
            raise SnapshotError("timings must be positive")

    def canonical_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True).encode()

    def hash(self) -> bytes:
        return hashlib.sha256(self.canonical_bytes()).digest()

    @property
    def spam_error(self) -> float:
        return 1.0 - self.spam_fidelity


def quality_gate(
    snapshot: CalibrationSnapshot,
    min_spam_fidelity: float = 0.98,
    min_two_qubit_fidelity: float = 0.95,
) -> list:
    """The consensus minimum. Failing snapshots cannot mint valid
    blocks — this is physics policy, decided once, enforced forever."""
    problems = []
    if snapshot.spam_fidelity < min_spam_fidelity:
        problems.append(
            f"spam fidelity {snapshot.spam_fidelity:.4f} below minimum {min_spam_fidelity}"
        )
    if snapshot.two_qubit_fidelity < min_two_qubit_fidelity:
        problems.append(
            f"two-qubit fidelity {snapshot.two_qubit_fidelity:.4f} "
            f"below minimum {min_two_qubit_fidelity}"
        )
    return problems
