"""Property tests: every field tampered is caught; the asymmetry holds
(verify never calls the source); replay bounds audit the source's
character."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from proof_of_read.certificate import (
    Certificate,
    CertificateError,
    UNATTESTED,
    beacon_of,
    commitment_of,
    produce,
    verify,
)
from proof_of_read.replay import outcome_uniformity, replay_audit

CAL = lambda: os.urandom(32)  # noqa: E731


def make_cert(**overrides):
    cert = produce(os.urandom(32), overrides.pop("serial", 1), os.urandom, CAL())
    if overrides:
        cert = Certificate(**{**cert.__dict__, **overrides})
    return cert


class TestCertificateBinding(unittest.TestCase):
    def test_sound_certificate_verifies_clean(self):
        """Unattested is the ONLY acceptable flag pre-hardware."""
        cert = make_cert()
        problems = verify(cert, cert.calibration_hash)
        self.assertTrue(all("UNATTESTED" in p for p in problems))

    def test_signed_certificate_verifies_fully_clean(self):
        key = os.urandom(32)
        cert = produce(os.urandom(32), 1, os.urandom, CAL(), device_key=key)
        self.assertEqual(verify(cert, cert.calibration_hash, device_key=key), [])

    def test_commitment_binds_salt_and_serial(self):
        for _ in range(50):
            cert = make_cert()
            self.assertEqual(cert.commitment, commitment_of(cert.salt, cert.serial))
            self.assertNotEqual(cert.commitment, commitment_of(os.urandom(32), cert.serial))

    def test_beacon_binds_outcome(self):
        for _ in range(50):
            cert = make_cert()
            self.assertEqual(cert.beacon, beacon_of(cert.outcome, cert.salt, cert.serial))
            self.assertNotEqual(cert.beacon, beacon_of(os.urandom(32), cert.salt, cert.serial))


class TestTampering(unittest.TestCase):
    def test_every_field_tampered_is_caught(self):
        cal = CAL()
        cert = produce(os.urandom(32), 1, os.urandom, cal)
        mutations = {
            "outcome": os.urandom(32),
            "beacon": os.urandom(32),
            "commitment": os.urandom(32),
            "salt": os.urandom(32),
            "calibration_hash": os.urandom(32),
        }
        for field, bad in mutations.items():
            tampered = Certificate(**{**cert.__dict__, field: bad})
            self.assertTrue(verify(tampered, cal), f"tampered {field} not caught")

    def test_wrong_calibration_rejected(self):
        cert = make_cert()
        problems = verify(cert, CAL())
        self.assertTrue(any("calibration" in p for p in problems))

    def test_unattested_is_flagged_never_silent(self):
        cert = make_cert()
        self.assertEqual(cert.device_signature, UNATTESTED)
        problems = verify(cert, cert.calibration_hash)
        self.assertTrue(any("UNATTESTED" in p for p in problems))


class TestAsymmetry(unittest.TestCase):
    def test_verify_never_calls_the_entropy_source(self):
        """The whole point: verification is classical. The source must
        not be callable at verify time — and verify does not try."""
        calls = {"n": 0}

        def counting_source(n):
            calls["n"] += 1
            return os.urandom(n)

        cert = produce(os.urandom(32), 1, counting_source, CAL())
        before = calls["n"]
        verify(cert, cert.calibration_hash)
        self.assertEqual(calls["n"], before)

    def test_one_produce_one_read(self):
        def sealed_source(n):
            sealed_source.calls = getattr(sealed_source, "calls", 0) + 1
            return os.urandom(n)

        produce(os.urandom(32), 1, sealed_source, CAL())
        produce(os.urandom(32), 2, sealed_source, CAL())
        self.assertEqual(sealed_source.calls, 2)


class TestDeviceSignature(unittest.TestCase):
    def test_signed_certificate_verifies_with_key(self):
        key = os.urandom(32)
        cert = produce(os.urandom(32), 1, os.urandom, CAL(), device_key=key)
        self.assertNotEqual(cert.device_signature, UNATTESTED)
        self.assertEqual(verify(cert, cert.calibration_hash, device_key=key), [])

    def test_signed_certificate_fails_with_wrong_key(self):
        cert = produce(os.urandom(32), 1, os.urandom, CAL(), device_key=os.urandom(32))
        problems = verify(cert, cert.calibration_hash, device_key=os.urandom(32))
        self.assertTrue(any("signature" in p for p in problems))


class TestReplayBounds(unittest.TestCase):
    def test_sound_source_passes_replay_audit(self):
        certs = [produce(os.urandom(32), i, os.urandom, CAL()) for i in range(50)]
        self.assertEqual(replay_audit(certs), [])

    def test_biased_source_fails_replay_audit(self):
        def biased(n):
            return b"\x00" * n

        certs = [produce(os.urandom(32), i, biased, CAL()) for i in range(20)]
        problems = replay_audit(certs)
        self.assertTrue(any("uniform" in p for p in problems))

    def test_colliding_source_fails_replay_audit(self):
        fixed = os.urandom(32)

        def constant(n):
            return fixed

        certs = [produce(os.urandom(32), i, constant, CAL()) for i in range(10)]
        problems = replay_audit(certs)
        self.assertTrue(any("duplicate outcomes" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
