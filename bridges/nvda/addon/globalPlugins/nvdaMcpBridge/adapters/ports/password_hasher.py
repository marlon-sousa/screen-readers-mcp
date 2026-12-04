# nvdaMcpBridge adapters -- the PasswordHasher seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam that turns a password into a stored hash and checks one against it.
# USED BY: adapters/authenticating_listener.py, adapters/build_listener.py and the password dialog.
# IMPLEMENTED BY: adapters/argon2_password_hasher.py and tests/fakes/password_hasher.py.

from __future__ import annotations

from abc import ABC, abstractmethod


class PasswordHasher(ABC):
	@abstractmethod
	def available(self) -> bool:
		"""False when this NVDA cannot hash or verify at all, so TLS mode cannot start."""

	@abstractmethod
	def hash(self, password: str) -> str:
		"""A PHC string carrying its own parameters; raises when not available()."""

	@abstractmethod
	def verify(self, phc: str, password: str) -> bool:
		"""False for a wrong password, a malformed hash, or an unavailable hasher; never raises."""
