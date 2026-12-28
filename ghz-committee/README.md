# ghz-committee

Rung 11 of the QCCD-native chain — extraction of `qbeacon`'s committee into
its own home.

K validators share a GHZ state: (|00…0⟩ + |11…1⟩)/√2. Every shot yields K
bits that an ideal device **forces** to agree; the device profile's SPAM
error only ever breaks agreement at a known, tiny, independent rate per
readout.

**Agreement is not a vote.** It is an expectation from quantum mechanics,
and deviations beyond it are device faults, counted as such. There is no
"the committee decided" — there is "the physics held" or "the physics broke,
loudly."

## The rule

1. **Threshold is derived, not chosen.** Per (lead, follower) bit, each
   readout flips independently with probability `2·err·(1−err)`. The
   threshold is expectation + 6σ of the binomial over 256 bit-planes,
   floored at 0.5% — generous to physics, hostile to faults.
2. **A round passes when every follower's disagreement rate with the lead
   stays under the threshold.** One failing follower fails the round. No
   majority math, no weighted stakes.
3. **A failed round costs a full re-execution** — a new shot batch, a new
   cost — up to `max_attempts`. Exhausting them raises `HonestDisagreement`,
   loudly. Silence is not an outcome.
4. **A follower with no entanglement disagrees ~50% of the time.** That is
   physics' signature of a missing Bell pair, and it is unfakeable by
   threshold-gaming: no plausible profile makes 50% look like SPAM noise.

## What lives here, what does not

- Lives here: the profile shape, the statistical threshold, the round
  result and pass rule, the attempt loop, the honest failure.
- Does **not** live here: the GHZ program compiler and selene execution
  engine (that stays in `qbeacon`/`qccd` until hardware). Shot sources are
  injected. The built-in source is a simulation and is labeled as one.

## Honesty flags

- `honest_entropy = False` — always, until a real QPU readout exists.
- Every round result carries `source: "SIMULATION"` unless a real source is
  injected. No path in this repo returns entropy while claiming it was
  measured on hardware.

## Five Machines scoreboard

| # | Machine | Status |
|---|---------|--------|
| 1 | Polyglot Router | N/A — stdlib Python only |
| 2 | Elm | N/A — no UI surface in this rung |
| 3 | Bend/Dafny/property tests | ✅ property tests: threshold derivation, pass rule, loud failure, unentangled fault |
| 4 | TLA+ | N/A — the consensus spec's home is `qbeacon/spec/` |
| 5 | Playwright + SOL gate | N/A — no browser surface |

## Demo

```
python -m ghz_committee
```

Runs a pair committee and a trio, then a committee whose follower is not
entangled — and shows the loud, honest failure.

## Status

**Pre-hardware.** See the honesty flags above; the merger agent's rule from
qbeacon issue #7 applies here verbatim: never merge a PR claiming
`honest_entropy=True`.
