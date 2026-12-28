import sys

from .ledger import CalibrationLedger
from .snapshot import CalibrationSnapshot


def _snap(device_id, measured_at, spam=0.999, two_q=0.999):
    return CalibrationSnapshot(
        device_id=device_id,
        measured_at=measured_at,
        spam_fidelity=spam,
        two_qubit_fidelity=two_q,
        gate_time_us=50.0,
        shuttle_time_us=100.0,
        readout_time_ms=10.0,
    )


def demo() -> int:
    ledger = CalibrationLedger(device_id="H2-1-like", max_age=100.0)
    ledger.append(_snap("H2-1-like", 0.0))
    print("t=10  mint:", ledger.check_mint(10.0, ledger.snapshots[0].hash()) or "LEGAL")
    ledger.append(_snap("H2-1-like", 50.0))
    print("t=60  mint under stale hash:", ledger.check_mint(60.0, ledger.snapshots[0].hash()) or "LEGAL")
    print("t=60  mint under live hash:", ledger.check_mint(60.0, ledger.snapshots[1].hash()) or "LEGAL")

    print("-- device degrades --")
    ledger.append(_snap("H2-1-like", 90.0, spam=0.95))
    print("t=95  mint under degraded device:", ledger.check_mint(95.0, ledger.snapshots[2].hash()) or "LEGAL")
    return 0


if __name__ == "__main__":
    sys.exit(demo())
