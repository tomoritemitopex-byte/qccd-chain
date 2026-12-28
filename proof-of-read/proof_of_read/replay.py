"""Replay bounds: certificates from a sound source must look random.

Verification is per-certificate classical hashing; replay bounds are
the statistical check across many certificates — the only quantum-ish
claim that can be audited classically: outcomes are uniform, and two
independent certificates never collide.
"""
from __future__ import annotations

from typing import Callable, List

from .certificate import Certificate, OUTCOME_BYTES


def outcome_uniformity(certs: List[Certificate], tolerance: float = 0.1) -> float:
    """Fraction of zero bits across all outcomes. Sound physics: ~0.5.
    Returns the deviation from 0.5."""
    if not certs:
        return 0.0
    zero_bits = sum(
        1 for c in certs for byte in c.outcome for i in range(8) if (byte >> i) & 1 == 0
    )
    total = len(certs) * OUTCOME_BYTES * 8
    return abs(zero_bits / total - 0.5)


def replay_audit(certs: List[Certificate], tolerance: float = 0.1) -> list:
    """Statistical replay over a batch. Per-certificate binding was
    already checked by verify(); this checks the source's character."""
    problems = []
    if not certs:
        return problems
    dev = outcome_uniformity(certs, tolerance)
    if dev > tolerance:
        problems.append(f"outcomes not uniform: deviation {dev:.3f} > {tolerance}")
    seen = {c.outcome for c in certs}
    if len(seen) != len(certs):
        problems.append(
            "duplicate outcomes across certificates: a real measurement "
            "never repeats; this source is not measuring"
        )
    seen_beacons = {c.beacon for c in certs}
    if len(seen_beacons) != len(certs):
        problems.append("beacon collision across certificates")
    return problems
