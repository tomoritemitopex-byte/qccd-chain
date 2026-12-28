"""Property tests: two clocks, no negotiation."""
from __future__ import annotations

import unittest

from commit_before_knowledge import (
    BlockTemplate,
    CommitmentLedger,
    Flag,
    ReadoutStamp,
    RevealedBlock,
    verify,
)


def template(producer="p", slots=("ion-1",)) -> BlockTemplate:
    return BlockTemplate(producer, ("tx-1",), slots, 500.0)


def honest_block(ledger, tmpl, slot_outcomes, start_seq=0):
    c = ledger.commit(tmpl.producer, tmpl, f"n{start_seq}")
    stamps = tuple(
        ReadoutStamp(slot, outcome, ledger.now + 5.0, start_seq + i + 1)
        for i, (slot, outcome) in enumerate(slot_outcomes)
    )
    ledger.now += 10.0
    return RevealedBlock(c.seq, tmpl, stamps), c


class TestHonest(unittest.TestCase):
    def test_commit_then_read_is_legal(self):
        ledger = CommitmentLedger(now=0.0)
        block, _ = honest_block(ledger, template(), [("ion-1", 1)])
        self.assertEqual(verify(ledger, block), [])

    def test_commitment_binding_changes_with_nonce(self):
        ledger = CommitmentLedger(now=0.0)
        _, a = honest_block(ledger, template(), [("ion-1", 1)])
        _, b = honest_block(ledger, template(), [("ion-1", 1)])
        self.assertNotEqual(a.binding(), b.binding())


class TestKnowledgeBeforeCommit(unittest.TestCase):
    def test_read_before_commit_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        tmpl = template()
        c = ledger.commit("p", tmpl, "n")
        early = ReadoutStamp("ion-1", 1, c.committed_at - 1.0, 1)
        block = RevealedBlock(c.seq, tmpl, (early,))
        self.assertIn(Flag.KNOWLEDGE_BEFORE_COMMIT, verify(ledger, block))

    def test_read_at_commit_instant_flagged(self):
        """Commitment at t means the readout must be strictly after t."""
        ledger = CommitmentLedger(now=0.0)
        tmpl = template()
        c = ledger.commit("p", tmpl, "n")
        same_time = ReadoutStamp("ion-1", 1, c.committed_at, 1)
        block = RevealedBlock(c.seq, tmpl, (same_time,))
        self.assertIn(Flag.KNOWLEDGE_BEFORE_COMMIT, verify(ledger, block))


class TestShopping(unittest.TestCase):
    def test_double_commit_flagged_shopped(self):
        ledger = CommitmentLedger(now=0.0)
        tmpl = template()
        ledger.commit("p", tmpl, "try-1")
        ledger.commit("p", tmpl, "try-2")
        c = ledger.get(2)
        block = RevealedBlock(c.seq, tmpl, (ReadoutStamp("ion-1", 1, 5.0, 1),))
        self.assertIn(Flag.SHOPPED, verify(ledger, block))

    def test_different_outcomes_same_template_both_shopped(self):
        ledger = CommitmentLedger(now=0.0)
        tmpl = template()
        ledger.commit("p", tmpl, "try-1")
        ledger.commit("p", tmpl, "try-2")
        c = ledger.get(1)
        block = RevealedBlock(c.seq, tmpl, (ReadoutStamp("ion-1", 0, 5.0, 1),))
        flags = verify(ledger, block)
        self.assertIn(Flag.SHOPPED, flags)


class TestOutcomeRules(unittest.TestCase):
    def test_outcome_for_uncommitted_slot_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        block, _ = honest_block(ledger, template(slots=("ion-1",)), [("ion-2", 1)])
        self.assertIn(Flag.OUTCOME_MISMATCH, verify(ledger, block))

    def test_missing_outcome_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        block, _ = honest_block(ledger, template(slots=("ion-1", "ion-2")), [("ion-1", 1)])
        self.assertIn(Flag.OUTCOME_MISMATCH, verify(ledger, block))

    def test_duplicate_outcome_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        tmpl = template(slots=("ion-1",))
        c = ledger.commit("p", tmpl, "n")
        dup = (ReadoutStamp("ion-1", 1, 5.0, 1), ReadoutStamp("ion-1", 0, 5.0, 2))
        # template only committed one slot; second stamp also mismatches
        flags = verify(ledger, RevealedBlock(c.seq, tmpl, dup))
        self.assertIn(Flag.DUPLICATE_OUTCOME, flags)

    def test_unknown_commitment_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        block = RevealedBlock(999, template(), (ReadoutStamp("ion-1", 1, 5.0, 1),))
        self.assertEqual(verify(ledger, block), [Flag.UNKNOWN_COMMITMENT])

    def test_template_swap_flagged(self):
        ledger = CommitmentLedger(now=0.0)
        c = ledger.commit("p", template(), "n")
        other = template(slots=("ion-9",))
        block = RevealedBlock(c.seq, other, (ReadoutStamp("ion-9", 1, 5.0, 1),))
        flags = verify(ledger, block)
        self.assertIn(Flag.TEMPLATE_MISMATCH, flags)


if __name__ == "__main__":
    unittest.main()
