# nvdaMcpBridge adapters -- the TlsIdentity seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam for the bridge's key pair and certificate, created the first time they are needed.
# USED BY: adapters/build_listener.py and the bridge dialog.
# IMPLEMENTED BY: adapters/file_tls_identity.py and tests/fakes/tls_identity.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TlsIdentityFiles:
	key_path: str
	cert_path: str
	#: The DER SubjectPublicKeyInfo of the certificate's key, which is what a server pins.
	spki_der: bytes


class TlsIdentity(ABC):
	@abstractmethod
	def load_or_create(self) -> TlsIdentityFiles:
		"""Never replaces an existing key; raises when the stored identity cannot be read."""
