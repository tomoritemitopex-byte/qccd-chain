"""The certificate: produced by physics, verified by hashing."""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

PROTOCOL = b"proof-of-read-v1"
OUTCOME_BYTES = 32
UNATTESTED = "UNATTESTED"


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def commitment_of(salt: bytes, serial: int) -> bytes:
    return _h(PROTOCOL + b"||commit||" + salt + b"||" + serial.to_bytes(8, "big"))


def beacon_of(outcome: bytes, salt: bytes, serial: int) -> bytes:
    return _h(PROTOCOL + b"||beacon||" + outcome + b"||" + salt + b"||" + serial.to_bytes(8, "big"))


class CertificateError(Exception):
    pass


class TamperedCertificate(CertificateError):
    pass


class UnverifiableSource(CertificateError):
    pass


@dataclass(frozen=True)
class Certificate:
    salt: bytes
    serial: int
    commitment: bytes
    outcome: bytes
    beacon: bytes
    calibration_hash: bytes
    device_signature: str
    source: str
    readout_completed_at: float

    def payload(self) -> bytes:
        return (
            PROTOCOL
            + self.commitment
            + self.outcome
            + self.beacon
            + self.calibration_hash
            + self.device_signature.encode()
            + self.source.encode()
        )


def produce(
    salt: bytes,
    serial: int,
    entropy_source: Callable[[int], bytes],
    calibration_hash: bytes,
    source_name: str = "simulated",
    device_key: Optional[bytes] = None,
    clock: Callable[[], float] = time.time,
) -> Certificate:
    """Produce a certificate. The expensive side: entropy_source IS the
    measurement (a selene batch today, a QPU tomorrow). One call, one
    read — the source's answer is sealed into exactly one certificate."""
    commitment = commitment_of(salt, serial)
    outcome = entropy_source(OUTCOME_BYTES)
    if len(outcome) != OUTCOME_BYTES:
        raise UnverifiableSource(
            f"entropy source returned {len(outcome)} bytes, expected {OUTCOME_BYTES}"
        )
    beacon = beacon_of(outcome, salt, serial)
    signature = (
        hmac.new(device_key, commitment + beacon, hashlib.sha256).hexdigest()
        if device_key is not None
        else UNATTESTED
    )
    return Certificate(
        salt=salt,
        serial=serial,
        commitment=commitment,
        outcome=outcome,
        beacon=beacon,
        calibration_hash=calibration_hash,
        device_signature=signature,
        source=source_name,
        readout_completed_at=clock(),
    )


def verify(cert: Certificate, calibration_hash: bytes, device_key: Optional[bytes] = None) -> list:
    """The cheap side: pure classical checks. Returns a list of
    problems; empty list means the certificate is sound. Verification
    NEVER calls the entropy source — that is the asymmetry."""
    problems = []
    if cert.commitment != commitment_of(cert.salt, cert.serial):
        problems.append("commitment does not bind salt + serial")
    if cert.beacon != beacon_of(cert.outcome, cert.salt, cert.serial):
        problems.append("beacon does not bind outcome + salt + serial")
    if cert.calibration_hash != calibration_hash:
        problems.append("calibration hash mismatch: certificate is from another device state")
    if cert.device_signature == UNATTESTED:
        problems.append("UNATTESTED: hardware attestation pending")
    elif device_key is not None:
        expected = hmac.new(
            device_key, cert.commitment + cert.beacon, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(cert.device_signature, expected):
            problems.append("device signature invalid")
    if cert.source == "simulated" and cert.device_signature != UNATTESTED and device_key is None:
        problems.append("simulated source must not carry a device signature")
    return problems
