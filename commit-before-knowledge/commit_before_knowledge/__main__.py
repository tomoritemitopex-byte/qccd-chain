"""Honest commit-then-read, then two frauds caught by two clocks."""
from __future__ import annotations

from commit_before_knowledge import (
    BlockTemplate,
    CommitmentLedger,
    Flag,
    ReadoutStamp,
    RevealedBlock,
    verify,
)


def main() -> None:
    ledger = CommitmentLedger(now=0.0)
    template = BlockTemplate("producer", ("tx-1",), ("ion-7", "ion-9"), 500.0)
    c = ledger.commit("producer", template, "nonce-1")

    ledger.now = 5.0
    stamps = (
        ReadoutStamp("ion-7", 1, ledger.now, 1),
        ReadoutStamp("ion-9", 0, ledger.now, 2),
    )
    honest = RevealedBlock(c.seq, template, stamps)
    print(f"honest block (commit t=0, read t=5): {verify(ledger, honest)}")

    ledger.now = 20.0
    late_template = BlockTemplate("cheater", ("tx-2",), ("ion-3",), 500.0)
    late_c = ledger.commit("cheater", late_template, "nonce-2")
    early_stamp = ReadoutStamp("ion-3", 1, 10.0, 3)
    late_block = RevealedBlock(late_c.seq, late_template, (early_stamp,))
    flags = verify(ledger, late_block)
    print(f"committed t=20 but read t=10: {flags}  <- a transcript, not a prediction")

    shopping = BlockTemplate("shopper", ("tx-3",), ("ion-4",), 500.0)
    c1 = ledger.commit("shopper", shopping, "try-1")
    c2 = ledger.commit("shopper", shopping, "try-2")
    reveal_a = RevealedBlock(c1.seq, shopping, (ReadoutStamp("ion-4", 0, 30.0, 4),))
    reveal_b = RevealedBlock(c2.seq, shopping, (ReadoutStamp("ion-4", 1, 31.0, 5),))
    print(f"shopping reveal a: {verify(ledger, reveal_a)}")
    print(f"shopping reveal b: {verify(ledger, reveal_b)}  <- measured twice, kept the better answer")


if __name__ == "__main__":
    main()
