# proof-of-read

Measurement-certificate consensus: the validity primitive for chains
whose block entropy comes from quantum readouts.

The asymmetry is the point: **producing** a certificate requires a real
measurement (slow, physics-bound); **verifying** one is pure classical
hashing (fast, hardware-free). No trusted setup — the physics is the
setup.

A certificate binds five things:

```
certificate = (commitment, outcome, beacon, calibration_hash, device_signature)
```

- `commitment` — published BEFORE the readout; binds salt + serial.
  The answer does not exist when it is published.
- `outcome` — the measured bits. One read per commitment, ever.
- `beacon` — H(outcome || salt || serial): the chain-usable value.
- `calibration_hash` — the device calibration snapshot in force at
  readout. Certificates minted under drifted calibration are invalid;
  the chain self-certifies against hardware decay.
- `device_signature` — hardware attestation over the payload. Slot is
  real; until QPU attestation exists it is carried as an explicit
  `UNATTESTED` marker — never silently empty.

## Status

Standalone, stdlib-only. The producer wraps any callable entropy
source; the verifier is pure classical code and is the part other
repos (measure-dated, motion-fees, calibration-bound) build on.

Until a real QPU produces outcomes, every certificate honestly carries
`source: "simulated"` — the flag travels with the artifact, per the
qbeacon honesty contract.

## The Five Machines

1 Polyglot ✓ (certificate spec is the interface; producer/verifier are
swappable tiers) · 2 Elm N/A (no UI; justified) · 3 Property tests ✓
(random salts, tampering in every field, statistical replay bounds)
· 4 TLA+ pending (certificate state machine is small; spec lands with
the network rung) · 5 Runtime walk ✓ (produce → verify → tamper →
reject).

## Run

```sh
python -m unittest discover -s tests -v
python -m proof_of_read demo
```
