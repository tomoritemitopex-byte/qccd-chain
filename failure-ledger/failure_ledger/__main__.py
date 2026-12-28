"""An honest chain that hits a device fault, records it, keeps going —
and a tampered fault getting rejected."""
from __future__ import annotations

import hashlib
import os

from failure_ledger import FailureLedger, LedgerError


def main() -> None:
    ledger = FailureLedger(backend_name="committee")
    for i in range(1, 4):
        ledger.record_success("miner", os.urandom(32), os.urandom(32))
    print(f"heights {[b.height for b in ledger.blocks]}, verify: {ledger.verify() or 'honest'}")

    ledger.record_failure("shot batch returned 200 of 256; refusing to pad")
    print(f"fault recorded at height {ledger.tip.height}: {ledger.tip.failure_reason}")
    print(f"chain still whole, verify: {ledger.verify() or 'honest'}")

    ledger.record_success("miner", os.urandom(32), os.urandom(32))
    print(f"next round started fresh at height {ledger.tip.height}")
    print(f"fault counts: {ledger.fault_counts()}")

    try:
        ledger.record_failure("")
    except LedgerError as e:
        print(f"unnamed fault: REFUSED ({e})")


if __name__ == "__main__":
    main()
