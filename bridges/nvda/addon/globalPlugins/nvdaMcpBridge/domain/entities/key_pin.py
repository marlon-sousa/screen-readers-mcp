# nvdaMcpBridge domain -- KeyPin: the hash a server pins this bridge's public key by.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the sha256= pin of a SubjectPublicKeyInfo, formatted and compared; pure.
# BUILT BY: the bridge dialog, from the TlsIdentity seam's SPKI bytes.
# USED BY: the bridge dialog and PairingString.

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass
from typing import Final

PREFIX: Final = "sha256="

_SHAPE: Final = re.compile(r"sha256=[A-Za-z0-9_-]{43}")


def _encode(digest: bytes) -> str:
	return PREFIX + base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


@dataclass(frozen=True)
class KeyPin:
	"""Raises ValueError for anything but the canonical, unpadded base64url form."""

	value: str

	def __post_init__(self) -> None:
		if _SHAPE.fullmatch(self.value) is None:
			raise ValueError(f"not a sha256= pin of 43 base64url characters: {self.value!r}")
		digest = base64.urlsafe_b64decode(self.value[len(PREFIX) :] + "=")
		if _encode(digest) != self.value:
			raise ValueError(f"not the canonical encoding of a pin: {self.value!r}")

	@classmethod
	def from_spki_der(cls, spki_der: bytes) -> KeyPin:
		return cls(_encode(hashlib.sha256(spki_der).digest()))

	def matches(self, spki_der: bytes) -> bool:
		return hmac.compare_digest(self.value, _encode(hashlib.sha256(spki_der).digest()))

	def __str__(self) -> str:
		return self.value
