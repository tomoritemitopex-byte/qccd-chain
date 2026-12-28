"""Rung 11: K validators, one GHZ state, agreement as a physics
expectation — never a vote.

Standalone extraction of qbeacon's committee statistics. The selene
execution engine stays in qbeacon; shot sources are injected here.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Sequence, Tuple

OUTCOME_BYTES = 32
PLANES = OUTCOME_BYTES * 8

ShotSource = Callable[[int, int], List[Tuple[int, ...]]]


class CommitteeError(ValueError):
    pass


class HonestDisagreement(RuntimeError):
    """Validators disagreed beyond what SPAM error can explain."""


@dataclass(frozen=True)
class DeviceProfile:
    name: str
    spam_fidelity: float
    readout_time_ms: float = 10.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.spam_fidelity <= 1.0:
            raise CommitteeError("spam_fidelity must be in [0, 1]")

    @property
    def spam_error(self) -> float:
        return 1.0 - self.spam_fidelity


H2_1 = DeviceProfile(name="H2-1", spam_fidelity=0.9994, readout_time_ms=10.0)


def disagreement_threshold(profile: DeviceProfile) -> float:
    """Per (lead, follower) bit: each readout flips independently with
    probability spam_error, so P(disagree) ~ 2·err·(1-err). Threshold =
    expectation + 6 sigma of the binomial over 256 bit-planes, floored
    at 0.5% — generous to physics, hostile to faults."""
    p = 2 * profile.spam_error * (1 - profile.spam_error)
    sigma = (p * (1 - p) / PLANES) ** 0.5
    return max(0.005, p + 6 * sigma)


def _spam_flip(bit: int, profile: DeviceProfile) -> int:
    uniform = int.from_bytes(os.urandom(4), "big") / 2**32
    return bit ^ 1 if uniform < profile.spam_error else bit


def _pack(bits: List[int]) -> bytes:
    if len(bits) != PLANES:
        raise CommitteeError(f"expected {PLANES} bits, got {len(bits)}")
    return bytes(
        int("".join(str(b) for b in bits[base : base + 8]), 2)
        for base in range(0, PLANES, 8)
    )


@dataclass(frozen=True)
class SimulatedGhzSource:
    """Honest simulation of the IDEAL device: perfect GHZ correlation,
    every bit in a shot equal — the role selene's IdealErrorModel plays in
    qbeacon. Per-readout SPAM flips are applied exactly once, downstream in
    GhzCommittee._run_attempt. This is NOT hardware and never claims to be."""

    profile: DeviceProfile = H2_1
    source_tag: str = "SIMULATION"

    def __call__(self, k: int, n_shots: int) -> List[Tuple[int, ...]]:
        shots = []
        for _ in range(n_shots):
            shared = os.urandom(1)[0] & 1
            shots.append((shared,) * k)
        return shots


@dataclass(frozen=True)
class UnentangledSource:
    """A follower with no Bell pair: bits independent, ~50% disagreement.
    Used in tests and demos to prove the committee fails loudly."""

    source_tag: str = "UNENTANGLED"

    def __call__(self, k: int, n_shots: int) -> List[Tuple[int, ...]]:
        shots = []
        for _ in range(n_shots):
            shots.append(tuple(os.urandom(1)[0] & 1 for _ in range(k)))
        return shots


@dataclass
class RoundResult:
    lead: str
    lead_bits: List[int]
    follower_bits: Dict[str, List[int]]
    disagreement_rates: Dict[str, float]
    threshold: float
    source_tag: str

    @property
    def outcome(self) -> bytes:
        return _pack(self.lead_bits)

    @property
    def passed(self) -> bool:
        return all(r <= self.threshold for r in self.disagreement_rates.values())


@dataclass
class GhzCommittee:
    """K validators sharing GHZ states; the lead's plane is the beacon."""

    members: Sequence[str]
    profile: DeviceProfile = H2_1
    shot_source: ShotSource = field(default_factory=lambda: SimulatedGhzSource())
    max_attempts: int = 3
    honest_entropy: bool = field(default=False, init=False)
    last_result: RoundResult | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        members = list(self.members)
        if len(members) < 2:
            raise CommitteeError("a committee needs a lead and at least one follower")
        if len(set(members)) != len(members):
            raise CommitteeError("committee members must be unique")
        self.members = members

    def _run_attempt(self) -> RoundResult:
        lead = self.members[0]
        followers = self.members[1:]
        raw = self._shots(len(self.members), PLANES)
        lead_bits = [_spam_flip(s[0], self.profile) for s in raw]
        follower_bits = {
            f: [_spam_flip(s[i + 1], self.profile) for s in raw]
            for i, f in enumerate(followers)
        }
        rates = {
            f: sum(1 for a, b in zip(lead_bits, follower_bits[f]) if a != b) / PLANES
            for f in followers
        }
        return RoundResult(
            lead=lead,
            lead_bits=lead_bits,
            follower_bits=follower_bits,
            disagreement_rates=rates,
            threshold=disagreement_threshold(self.profile),
            source_tag=getattr(self.shot_source, "source_tag", "CUSTOM"),
        )

    def _shots(self, k: int, n_shots: int) -> List[Tuple[int, ...]]:
        shots = self.shot_source(k, n_shots)
        if len(shots) < n_shots:
            raise CommitteeError(
                f"shot source returned {len(shots)} of {n_shots}; refusing to pad"
            )
        for shot in shots[:n_shots]:
            if len(shot) != k:
                raise CommitteeError(f"shot has {len(shot)} bits, expected {k}")
        return shots[:n_shots]

    def run_round(self) -> RoundResult:
        result = self._run_attempt()
        self.last_result = result
        return result

    def prepare(self) -> RoundResult:
        """One beacon round. Passes quietly or fails loudly — after
        exhausting max_attempts with every fault counted on the record."""
        threshold = disagreement_threshold(self.profile)
        faults: List[str] = []
        for _ in range(self.max_attempts):
            result = self.run_round()
            if result.passed:
                return result
            faults.append(
                ", ".join(f"{f}={r:.3f}" for f, r in result.disagreement_rates.items())
            )
        raise HonestDisagreement(
            f"committee failed after {self.max_attempts} attempts "
            f"(threshold {threshold:.4f}, source {getattr(self.shot_source, 'source_tag', 'CUSTOM')}): "
            f"{faults}"
        )
