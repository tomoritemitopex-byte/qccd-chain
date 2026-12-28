"""Rung 6: commit before knowledge.

The producer binds to a template before the readouts exist. Verification
compares two clocks — the commitment's and the readouts' — and never
negotiates.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum

from .template import BlockTemplate, template_hash


class Flag(str, Enum):
    OK = "OK"
    KNOWLEDGE_BEFORE_COMMIT = "KNOWLEDGE_BEFORE_COMMIT"
    SHOPPED = "SHOPPED"
    TEMPLATE_MISMATCH = "TEMPLATE_MISMATCH"
    OUTCOME_MISMATCH = "OUTCOME_MISMATCH"
    UNKNOWN_COMMITMENT = "UNKNOWN_COMMITMENT"
    DUPLICATE_OUTCOME = "DUPLICATE_OUTCOME"


class CommitmentError(ValueError):
    pass


@dataclass(frozen=True)
class Commitment:
    committer: str
    template: BlockTemplate
    nonce: str
    committed_at: float
    seq: int

    def binding(self) -> str:
        h = hashlib.sha256()
        h.update(self.committer.encode())
        h.update(template_hash(self.template).encode())
        h.update(self.nonce.encode())
        h.update(f"{self.committed_at:.6f}".encode())
        h.update(str(self.seq).encode())
        return h.hexdigest()


@dataclass(frozen=True)
class ReadoutStamp:
    """Duck-typed to measure-dated: a minted-at-measurement stamp."""
    ion_id: str
    outcome: int
    measured_at: float
    seq: int


@dataclass(frozen=True)
class RevealedBlock:
    commitment_seq: int
    template: BlockTemplate
    stamps: tuple[ReadoutStamp, ...]


@dataclass
class CommitmentLedger:
    now: float = 0.0
    seq: int = 0
    _by_seq: dict[int, Commitment] = field(default_factory=dict)
    _by_template: dict[str, list[Commitment]] = field(default_factory=dict)

    def commit(self, committer: str, template: BlockTemplate, nonce: str) -> Commitment:
        if not committer:
            raise CommitmentError("anonymous commitment")
        self.seq += 1
        c = Commitment(committer=committer, template=template, nonce=nonce,
                       committed_at=self.now, seq=self.seq)
        self._by_seq[c.seq] = c
        self._by_template.setdefault(template_hash(template), []).append(c)
        return c

    def get(self, seq: int) -> Commitment | None:
        return self._by_seq.get(seq)

    def siblings(self, template: BlockTemplate) -> list[Commitment]:
        return self._by_template.get(template_hash(template), [])


def _stamp_digest(stamp: ReadoutStamp) -> str:
    h = hashlib.sha256()
    h.update(stamp.ion_id.encode())
    h.update(str(stamp.outcome).encode())
    h.update(f"{stamp.measured_at:.6f}".encode())
    h.update(str(stamp.seq).encode())
    return h.hexdigest()


def verify(ledger: CommitmentLedger, block: RevealedBlock) -> list[Flag]:
    """Flags, empty list = legal. Never trusts the producer's word."""
    problems: list[Flag] = []
    commitment = ledger.get(block.commitment_seq)
    if commitment is None:
        return [Flag.UNKNOWN_COMMITMENT]

    if template_hash(block.template) != template_hash(commitment.template):
        problems.append(Flag.TEMPLATE_MISMATCH)

    expected_slots = set(commitment.template.readout_slots)
    seen_ions: set[str] = set()
    for stamp in block.stamps:
        if stamp.ion_id in seen_ions:
            problems.append(Flag.DUPLICATE_OUTCOME)
        seen_ions.add(stamp.ion_id)
        if stamp.ion_id not in expected_slots:
            problems.append(Flag.OUTCOME_MISMATCH)
        if stamp.measured_at <= commitment.committed_at:
            problems.append(Flag.KNOWLEDGE_BEFORE_COMMIT)

    if len(block.stamps) != len(expected_slots):
        problems.append(Flag.OUTCOME_MISMATCH)

    twins = ledger.siblings(block.template)
    if len(twins) > 1:
        problems.append(Flag.SHOPPED)

    return problems
