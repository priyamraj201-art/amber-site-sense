"""Self-signed HTTPS certificate so phones on the site Wi-Fi can use the camera on /m (browsers require HTTPS).

Usage: python scripts/make_cert.py [extra-hostname-or-ip ...]
Then:  python -m uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
On the phone open https://<laptop-ip>:8443/m and accept the warning once.
"""
from __future__ import annotations

import datetime as dt
import ipaddress
import socket
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]


def main(extra: list[str]) -> None:
    out = ROOT / "certs"
    out.mkdir(exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    names: list[x509.GeneralName] = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    hosts = set(extra)
    try:
        hosts.add(socket.gethostbyname(socket.gethostname()))
    except OSError:
        pass
    for h in hosts:
        try:
            names.append(x509.IPAddress(ipaddress.ip_address(h)))
        except ValueError:
            names.append(x509.DNSName(h))
    subj = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "amber-site-sense (dev)")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(subj).issuer_name(subj).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5))
            .not_valid_after(now + dt.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName(names), critical=False).sign(key, hashes.SHA256()))
    (out / "key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                    serialization.NoEncryption()))
    (out / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f"wrote {out / 'cert.pem'} and key.pem for: {', '.join(str(n.value) for n in names)}")


if __name__ == "__main__":
    main(sys.argv[1:])
