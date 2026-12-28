# calibration-bound

Every block binds the device calibration snapshot it was minted under.

A quantum device is not a fixed quantity — SPAM error drifts, gates
degrade, a trap ages. A classical chain doesn't care what state its
hashers are in; this chain does, because its entropy is only as good
as the device that measured it. So each block carries the **hash of
the calibration snapshot in force at its readout**, and the chain
decides validity by three rules:

1. **Binding** — the claimed calibration hash must equal the hash of
   the snapshot that was in force at the readout time. Mint under a
   snapshot you liked better? Hash mismatch, invalid block.
2. **Freshness** — snapshots age out (`max_age`). A readout under an
   expired snapshot is invalid: stale calibration, stale entropy.
3. **Quality gates** — snapshots declare measured fidelities; a
   snapshot whose SPAM error or gate fidelity falls below the
   consensus minimum cannot mint valid blocks, **no vote required**.
   A dying device doesn't get punished — it just stops producing
   blocks that anyone has to accept.

The ledger is append-only and rollback-proof: you cannot mint under an
older snapshot than the one in force at your readout time.

## The Five Machines

1 Polyglot ✓ (binds any block payload to any snapshot source) · 2 Elm
N/A (no UI; justified) · 3 Property tests ✓ (binding, expiry, quality
gates, rollback, mutation catches) · 4 TLA+ pending · 5 Runtime walk ✓
(healthy mint → device drifts → quality gate rejects → nobody voted).

## Run

```sh
python -m unittest discover -s tests -v
python -m calibration_bound demo
```
