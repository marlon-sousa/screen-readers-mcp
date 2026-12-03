# nvdaMcpBridge adapters -- FileTlsIdentity: the TlsIdentity leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing TlsIdentity: a P-256 key and a self-signed certificate as two PEM files.
# BUILT BY: plugin.py, and test scaffolding with a throwaway directory.
# USED BY: adapters/build_listener.py and the bridge dialog, through the TlsIdentity seam.
# Deleting the directory makes a new identity, which every server paired with the old one will refuse.

from __future__ import annotations

import datetime
import os
from typing import Final

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from .ports.tls_identity import TlsIdentity, TlsIdentityFiles

KEY_FILE: Final = "key.pem"
CERT_FILE: Final = "cert.pem"

VALID_DAYS: Final = 20 * 365 + 5

_COMMON_NAME: Final = "nvdaMcpBridge"


class FileTlsIdentity(TlsIdentity):
	def __init__(self, directory: str) -> None:
		self._directory = directory

	def load_or_create(self) -> TlsIdentityFiles:
		key_path = os.path.join(self._directory, KEY_FILE)
		cert_path = os.path.join(self._directory, CERT_FILE)
		if os.path.exists(key_path):
			with open(key_path, "rb") as f:
				key = serialization.load_pem_private_key(f.read(), password=None)
			if not isinstance(key, ec.EllipticCurvePrivateKey):
				raise ValueError(f"{key_path} does not hold an elliptic-curve key")
		else:
			key = ec.generate_private_key(ec.SECP256R1())
			_write(key_path, _key_pem(key))
			_remove(cert_path)
		if os.path.exists(cert_path):
			with open(cert_path, "rb") as f:
				cert = x509.load_pem_x509_certificate(f.read())
		else:
			cert = _self_signed(key)
			_write(cert_path, cert.public_bytes(serialization.Encoding.PEM))
		spki = cert.public_key().public_bytes(
			serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
		)
		return TlsIdentityFiles(key_path=key_path, cert_path=cert_path, spki_der=spki)


def _key_pem(key: ec.EllipticCurvePrivateKey) -> bytes:
	return key.private_bytes(
		serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
	)


def _self_signed(key: ec.EllipticCurvePrivateKey) -> x509.Certificate:
	name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, _COMMON_NAME)])
	now = datetime.datetime.now(datetime.UTC)
	return (
		x509.CertificateBuilder()
		.subject_name(name)
		.issuer_name(name)
		.public_key(key.public_key())
		.serial_number(x509.random_serial_number())
		.not_valid_before(now - datetime.timedelta(days=1))
		.not_valid_after(now + datetime.timedelta(days=VALID_DAYS))
		.sign(key, hashes.SHA256())
	)


def _write(path: str, data: bytes) -> None:
	os.makedirs(os.path.dirname(path), exist_ok=True)
	temporary = path + ".tmp"
	fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
	with os.fdopen(fd, "wb") as f:
		f.write(data)
	os.replace(temporary, path)


def _remove(path: str) -> None:
	try:
		os.remove(path)
	except FileNotFoundError:
		pass
