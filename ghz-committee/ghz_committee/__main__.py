"""Pair and trio agree; a missing Bell pair fails loudly."""
from __future__ import annotations

from ghz_committee import (
    GhzCommittee,
    HonestDisagreement,
    SimulatedGhzSource,
    UnentangledSource,
)


def main() -> None:
    pair = GhzCommittee(["lead", "val-1"])
    result = pair.prepare()
    rates = ", ".join(f"{f}={r:.4f}" for f, r in result.disagreement_rates.items())
    print(f"pair round: PASSED (threshold {result.threshold:.4f}; {rates}; source {result.source_tag})")
    print(f"lead plane: {result.outcome.hex()[:16]}…  honest_entropy={pair.honest_entropy}")

    trio = GhzCommittee(["lead", "val-1", "val-2"])
    result = trio.prepare()
    rates = ", ".join(f"{f}={r:.4f}" for f, r in result.disagreement_rates.items())
    print(f"trio round: PASSED (threshold {result.threshold:.4f}; {rates})")

    broken = GhzCommittee(
        ["lead", "val-1"],
        shot_source=UnentangledSource(),
    )
    try:
        broken.prepare()
    except HonestDisagreement as e:
        print(f"unentangled follower: {e}")
        print("^ physics' signature of a missing Bell pair — no vote taken, failure is loud")


if __name__ == "__main__":
    main()
