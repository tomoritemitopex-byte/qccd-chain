# failure-ledger

Rung 12 of the QCCD-native chain — extraction of `qbeacon`'s failure-block
design into its own home.

Quantum devices fail. Readouts disagree, shot batches come back short,
ion drift eats a calibration. A classical chain pretends failures away or
halts entirely. This ledger takes the third road: **an honest fault is a
block.**

## The rule

1. **A failure block carries no entropy claim and no transactions.** It
   links the chain, names the fault, and lets the next round start fresh.
   *The chain survives what the device did not.*
2. **The failure marker binds the fault to its position.**
   `marker = H("failure" ‖ prev_hash ‖ reason)`. Move the block, edit the
   reason, or claim a fault that did not happen, and verification breaks.
3. **Success blocks stay fully bound.** `beacon = H(outcome ‖ salt ‖ serial)`
   and `commitment = H(salt ‖ serial)`. A block that claims measurement
   entropy must show both, or it does not enter the ledger.
4. **No rollback.** A failure block is not a re-org, an undo, or a gap
   filler. Height advances; the fault is permanent, public record.
5. **Fault statistics are on-ledger.** Counting faults by reason is a walk
   over blocks, not a dashboard someone maintains.

## What it is not

- Not an error log. Blocks are consensus-weight: a fault recorded here
  cost the device its round.
- Not a mute button. Nothing in this ledger can silence a fault; it can
  only record more of them.

## Five Machines scoreboard

| # | Machine | Status |
|---|---------|--------|
| 1 | Polyglot Router | N/A — stdlib Python only |
| 2 | Elm | N/A — no UI surface in this rung |
| 3 | Bend/Dafny/property tests | ✅ property tests: binding, tamper evidence, no-tx rule, chain survival |
| 4 | TLA+ | N/A — the consensus spec's home is `qbeacon/spec/` |
| 5 | Playwright + SOL gate | N/A — no browser surface |

## Demo

```
python -m failure_ledger
```

Runs an honest chain that hits a device fault, records it, keeps going,
and then shows a tampered fault being rejected.

## Status

**Pre-hardware.** Until a real QPU exists, every entropy-claiming block in
tests uses placeholder bindings and the honesty flag stays False — the
merger agent's rule from qbeacon issue #7 applies here verbatim.
