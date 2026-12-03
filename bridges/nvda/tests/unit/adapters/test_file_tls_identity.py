# Unit tests for adapters/file_tls_identity.py, against the real cryptography and a temporary directory.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import datetime
import os
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from nvdaMcpBridge.adapters.file_tls_identity import FileTlsIdentity


def _certificate(path: str) -> x509.Certificate:
	return x509.load_pem_x509_certificate(Path(path).read_bytes())


def test_the_first_load_creates_both_files_in_the_directory(tmp_path: Path) -> None:
	directory = tmp_path / "nvdaMcpBridge" / "tls"
	files = FileTlsIdentity(str(directory)).load_or_create()
	assert files.key_path == str(directory / "key.pem")
	assert files.cert_path == str(directory / "cert.pem")
	assert Path(files.key_path).is_file()
	assert Path(files.cert_path).is_file()


def test_the_key_is_p256_and_the_spki_is_the_certificate_s(tmp_path: Path) -> None:
	files = FileTlsIdentity(str(tmp_path)).load_or_create()
	cert = _certificate(files.cert_path)
	public = cert.public_key()
	assert isinstance(public, ec.EllipticCurvePublicKey)
	assert public.curve.name == "secp256r1"
	assert files.spki_der == public.public_bytes(
		serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
	)


def test_the_certificate_is_self_signed_and_valid_for_twenty_years(tmp_path: Path) -> None:
	cert = _certificate(FileTlsIdentity(str(tmp_path)).load_or_create().cert_path)
	assert cert.issuer == cert.subject
	lifetime = cert.not_valid_after_utc - datetime.datetime.now(datetime.UTC)
	assert lifetime > datetime.timedelta(days=20 * 365)


def test_a_second_load_keeps_the_same_identity(tmp_path: Path) -> None:
	first = FileTlsIdentity(str(tmp_path)).load_or_create()
	key_bytes = Path(first.key_path).read_bytes()
	second = FileTlsIdentity(str(tmp_path)).load_or_create()
	assert second.spki_der == first.spki_der
	assert Path(second.key_path).read_bytes() == key_bytes


def test_a_lost_certificate_is_reissued_over_the_same_key(tmp_path: Path) -> None:
	first = FileTlsIdentity(str(tmp_path)).load_or_create()
	os.remove(first.cert_path)
	second = FileTlsIdentity(str(tmp_path)).load_or_create()
	assert Path(second.cert_path).is_file()
	assert second.spki_der == first.spki_der


def test_deleting_the_directory_makes_a_new_identity(tmp_path: Path) -> None:
	directory = tmp_path / "tls"
	first = FileTlsIdentity(str(directory)).load_or_create()
	for name in ("key.pem", "cert.pem"):
		(directory / name).unlink()
	directory.rmdir()
	second = FileTlsIdentity(str(directory)).load_or_create()
	assert second.spki_der != first.spki_der


def test_a_lost_key_replaces_the_certificate_too(tmp_path: Path) -> None:
	first = FileTlsIdentity(str(tmp_path)).load_or_create()
	os.remove(first.key_path)
	second = FileTlsIdentity(str(tmp_path)).load_or_create()
	assert second.spki_der != first.spki_der
	assert (
		_certificate(second.cert_path)
		.public_key()
		.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
		== second.spki_der
	)
