"""Rung 12: an honest fault is a block.

A failure block carries no entropy claim and no transactions — it links
the chain, names the fault, and lets the next round start fresh. The
chain survives what the device did not.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional

PROTOCOL = "failure-ledger-v1"


class LedgerError(ValueError):
    pass


class BrokenLink(LedgerError):
    pass


class UnboundMarker(LedgerError):
    pass


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def failure_marker(prev_hash: bytes, reason: str) -> bytes:
    return _h(b"failure||" + prev_hash + reason.encode())


def beacon_of(outcome: bytes, salt: bytes, serial: int) -> bytes:
    return _h(outcome + b"||" + salt + b"||" + str(serial).encode())


def commitment_of(salt: bytes, serial: int) -> bytes:
    return _h(salt + b"||" + str(serial).encode())


@dataclass
class Block:
    height: int
    prev_hash: bytes
    miner: str
    backend: str
    salt: Optional[bytes] = None
    outcome: Optional[bytes] = None
    beacon: Optional[bytes] = None
    commitment: Optional[bytes] = None
    failure: bool = False
    failure_reason: str = ""
    honest_entropy: bool = False

    def header_bytes(self) -> bytes:
        if self.failure:
            return (
                PROTOCOL.encode()
                + b"||FAILURE||"
                + str(self.height).encode()
                + b"||"
                + self.prev_hash
                + b"||"
                + self.failure_reason.encode()
            )
        return (
            PROTOCOL.encode()
            + b"||"
            + str(self.height).encode()
            + b"||"
            + self.prev_hash
            + b"||"
            + (self.commitment or b"")
            + b"||"
            + (self.beacon or b"")
            + b"||"
            + self.miner.encode()
        )

    @property
    def hash(self) -> bytes:
        return _h(self.header_bytes())


@dataclass
class FailureLedger:
    backend_name: str
    honest_entropy: bool = False
    blocks: List[Block] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.blocks:
            self.blocks.append(
                Block(
                    height=0,
                    prev_hash=b"\x00" * 32,
                    miner="genesis",
                    backend=self.backend_name,
                    salt=_h(b"genesis-salt"),
                    outcome=b"\x00" * 32,
                    beacon=beacon_of(b"\x00" * 32, _h(b"genesis-salt"), 0),
                    commitment=commitment_of(_h(b"genesis-salt"), 0),
                    honest_entropy=self.honest_entropy,
                )
            )

    @property
    def tip(self) -> Block:
        return self.blocks[-1]

    def record_success(self, miner: str, salt: bytes, outcome: bytes) -> Block:
        serial = self.tip.height + 1
        block = Block(
            height=serial,
            prev_hash=self.tip.hash,
            miner=miner,
            backend=self.backend_name,
            salt=salt,
            outcome=outcome,
            beacon=beacon_of(outcome, salt, serial),
            commitment=commitment_of(salt, serial),
            honest_entropy=self.honest_entropy,
        )
        self._validate_link(block)
        self._validate_success(block)
        self.blocks.append(block)
        return block

    def record_failure(self, reason: str) -> Block:
        """Record an honest device fault on-chain. No entropy claim, no
        transactions — the chain survives what the device did not."""
        if not reason:
            raise LedgerError("a failure block must name its fault")
        block = Block(
            height=self.tip.height + 1,
            prev_hash=self.tip.hash,
            miner="committee",
            backend=self.backend_name,
            outcome=b"",
            beacon=failure_marker(self.tip.hash, reason),
            failure=True,
            failure_reason=reason,
            honest_entropy=self.honest_entropy,
        )
        self._validate_link(block)
        self._validate_failure(block)
        self.blocks.append(block)
        return block

    def _validate_link(self, block: Block) -> None:
        if block.backend != self.backend_name:
            raise LedgerError(
                f"backend mismatch: ledger is {self.backend_name}, block says {block.backend}"
            )
        if block.honest_entropy != self.honest_entropy:
            raise LedgerError("honest_entropy flag mismatch")
        if block.prev_hash != self.tip.hash:
            raise BrokenLink(f"block {block.height} does not extend the tip")
        if block.height != self.tip.height + 1:
            raise BrokenLink(f"height {block.height} != {self.tip.height + 1}")

    def _validate_success(self, block: Block) -> None:
        if block.failure:
            raise LedgerError("success blocks are not failure blocks")
        if block.salt is None or block.outcome is None:
            raise LedgerError("success block missing entropy fields")
        if block.commitment != commitment_of(block.salt, block.height):
            raise UnboundMarker(f"block {block.height}: commitment unbound")
        if block.beacon != beacon_of(block.outcome, block.salt, block.height):
            raise UnboundMarker(f"block {block.height}: beacon unbound")

    def _validate_failure(self, block: Block) -> None:
        if block.salt is not None or block.outcome:
            raise LedgerError("failure blocks carry no entropy claim")
        expected = failure_marker(block.prev_hash, block.failure_reason)
        if block.beacon != expected:
            raise UnboundMarker("failure marker does not bind the fault")

    def verify(self) -> List[str]:
        """Full walk. Returns a list of problems; empty list means honest."""
        problems: List[str] = []
        for i, block in enumerate(self.blocks):
            if i == 0:
                if block.height != 0 or block.prev_hash != b"\x00" * 32:
                    problems.append("genesis malformed")
                continue
            try:
                if block.prev_hash != self.blocks[i - 1].hash:
                    raise BrokenLink(f"block {block.height} does not link to its parent")
                if block.height != self.blocks[i - 1].height + 1:
                    raise BrokenLink(f"block {block.height}: height gap")
                if block.failure:
                    self._validate_failure(block)
                else:
                    self._validate_success(block)
            except LedgerError as exc:
                problems.append(str(exc))
        return problems

    def fault_counts(self) -> Dict[str, int]:
        """Fault statistics are a walk over blocks, not a dashboard."""
        counts: Dict[str, int] = {}
        for block in self.blocks:
            if block.failure:
                counts[block.failure_reason] = counts.get(block.failure_reason, 0) + 1
        return counts
