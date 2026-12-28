# commit-before-knowledge

Rung 6 of the QCCD-native chain.

Satoshi's chain made rewriting history expensive. This rung makes
*foreknowledge* worthless. On a QCCD machine the block producer is also the
person standing next to the ion: they can re-measure, pick the readout they
like, and present it as if it were the only one. Outcome-shopping is the
native fraud of a measurement chain.

## The rule

1. **Commit first.** The producer binds to a block template — which ops,
   which zones, which readouts will be performed — *before* any of those
   readouts exist. The template contains no outcomes, because there are
   none yet.
2. **Then the machine speaks.** Each readout is stamped (`measure-dated`
   rung shape: a `measured_at` and a payload).
3. **Verify ordering.** A revealed block is legal only if its commitment
   precedes every readout stamp it contains. A commitment stamped after a
   measurement it claims to have predicted is not a commitment — it is a
   transcript, and it is flagged `KNOWLEDGE_BEFORE_COMMIT`.
4. **One template, one truth.** The same template committed twice with
   different outcome sets means the producer measured twice and kept the
   better answer. Both reveals are checked; any block whose stamps do not
   survive is flagged `SHOPPED`.

Verification never asks the producer whether they peeked. It only compares
two clocks: the commitment's and the readouts'. The clock cannot be
negotiated with.

## Five Machines scoreboard

| # | Machine | Status |
|---|---------|--------|
| 1 | Polyglot Router | N/A — stdlib Python only |
| 2 | Elm | N/A — no UI surface in this rung |
| 3 | Bend/Dafny/property tests | ✅ property tests: ordering, shopping detection, tamper evidence |
| 4 | TLA+ | N/A — two-phase ordering property; the TLA+ home is qbeacon's spec |
| 5 | Playwright + SOL gate | N/A — no browser surface |

## Demo

```
python -m commit_before_knowledge
```

Walks an honest commit-then-read block, catches a producer who committed
after reading, and catches a shopping producer with two reveals.

## Status

**Pre-hardware.** Timestamps are logical clock values, not device readout
times. When `measure-dated` feeds real readout stamps, this rung inherits
them unchanged.
