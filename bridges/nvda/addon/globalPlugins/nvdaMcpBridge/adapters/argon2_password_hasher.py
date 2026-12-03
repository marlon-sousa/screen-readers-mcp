# nvdaMcpBridge adapters -- Argon2PasswordHasher: the PasswordHasher leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing PasswordHasher with cryptography's Argon2id, PHC-encoded.
# BUILT BY: plugin.py, and test scaffolding.
# USED BY: adapters/authenticating_listener.py and the password dialog, through the PasswordHasher seam.

from __future__ import annotations

import os
from typing import Any, Final

from .ports.password_hasher import PasswordHasher

MEMORY_KIB: Final = 19456
PASSES: Final = 2
LANES: Final = 1
SALT_BYTES: Final = 16
HASH_BYTES: Final = 32


def _find_argon2id() -> Any:
	"""NVDA 2026.3.2's frozen build lacks the public kdf package but has the class in the compiled binding."""
	try:
		from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

		return Argon2id
	except Exception:
		pass
	try:
		from cryptography.hazmat.bindings._rust import openssl as rust_openssl  # pyright: ignore[reportPrivateUsage]

		return rust_openssl.kdf.Argon2id
	except Exception:
		return None


class Argon2PasswordHasher(PasswordHasher):
	def __init__(self) -> None:
		self._argon2id = _find_argon2id()

	def available(self) -> bool:
		return self._argon2id is not None

	def hash(self, password: str) -> str:
		if self._argon2id is None:
			raise RuntimeError("this NVDA's cryptography has no Argon2id")
		kdf = self._argon2id(
			salt=os.urandom(SALT_BYTES),
			length=HASH_BYTES,
			iterations=PASSES,
			lanes=LANES,
			memory_cost=MEMORY_KIB,
		)
		return str(kdf.derive_phc_encoded(password.encode("utf-8")))

	def verify(self, phc: str, password: str) -> bool:
		if self._argon2id is None:
			return False
		try:
			self._argon2id.verify_phc_encoded(password.encode("utf-8"), phc)
		except Exception:
			return False
		return True
