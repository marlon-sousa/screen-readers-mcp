# nvdaMcpBridge tests -- FakePasswordHasher, standing in for the PasswordHasher seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.adapters.ports.password_hasher import PasswordHasher

_PREFIX = "$fake$"


class FakePasswordHasher(PasswordHasher):
	"""Reversible on purpose, so a test can see which password a stored hash came from."""

	def __init__(self, *, available: bool = True) -> None:
		self._available = available
		self.hashed: list[str] = []
		self.verified: list[str] = []

	def available(self) -> bool:
		return self._available

	def hash(self, password: str) -> str:
		if not self._available:
			raise RuntimeError("unavailable")
		self.hashed.append(password)
		return _PREFIX + password

	def verify(self, phc: str, password: str) -> bool:
		self.verified.append(password)
		return self._available and phc == _PREFIX + password
