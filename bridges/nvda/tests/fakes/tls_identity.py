# nvdaMcpBridge tests -- FakeTlsIdentity, standing in for the TlsIdentity seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.adapters.ports.tls_identity import TlsIdentity, TlsIdentityFiles


class FakeTlsIdentity(TlsIdentity):
	def __init__(self, spki_der: bytes = b"fake spki") -> None:
		self._files = TlsIdentityFiles(key_path="fake-key.pem", cert_path="fake-cert.pem", spki_der=spki_der)
		self.loads = 0

	def load_or_create(self) -> TlsIdentityFiles:
		self.loads += 1
		return self._files
