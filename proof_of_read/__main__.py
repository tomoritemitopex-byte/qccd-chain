import sys

from .certificate import Certificate, produce, verify

def demo() -> int:
    import os

    calibration = os.urandom(32)
    cert = produce(os.urandom(32), 1, os.urandom, calibration)
    problems = verify(cert, calibration)
    print(f"certificate {cert.beacon.hex()[:16]}...  source={cert.source}")
    print("verify:", "SOUND" if not problems else problems)
    tampered = Certificate(**{**cert.__dict__, "outcome": os.urandom(32)})
    problems = verify(tampered, calibration)
    print("tampered verify:", "SOUND (BUG!)" if not problems else f"rejected: {problems}")
    return 0 if problems else 1

if __name__ == "__main__":
    sys.exit(demo())
