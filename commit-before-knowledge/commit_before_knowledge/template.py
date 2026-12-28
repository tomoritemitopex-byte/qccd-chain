"""Block template: what will be measured, not what was."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class BlockTemplate:
    producer: str
    ops: tuple[str, ...]
    readout_slots: tuple[str, ...]
    motion_budget_us: float

    def digest(self) -> str:
        h = hashlib.sha256()
        h.update(self.producer.encode())
        h.update(",".join(self.ops).encode())
        h.update(",".join(self.readout_slots).encode())
        h.update(f"{self.motion_budget_us:.3f}".encode())
        return h.hexdigest()


def template_hash(t: BlockTemplate) -> str:
    return t.digest()
