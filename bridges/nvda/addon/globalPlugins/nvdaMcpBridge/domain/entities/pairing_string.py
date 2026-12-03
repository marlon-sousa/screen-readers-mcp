# nvdaMcpBridge domain -- PairingString: the one line a person carries from this bridge to a server.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the pairing string formatted from a dialable host, a port and a KeyPin; pure.
# USED BY: the bridge dialog's Copy pairing string button.

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Final

from .key_pin import KeyPin

SCHEME: Final = "screenreader-pair:"
MIN_PORT: Final = 1024
MAX_PORT: Final = 65535

#: A bridge can bind it, but no server can dial it.
_UNSPECIFIED: Final = "0.0.0.0"


@dataclass(frozen=True)
class PairingString:
	"""Raises ValueError for a host or port no server could dial."""

	host: str
	port: int
	pin: KeyPin

	def __post_init__(self) -> None:
		if not self.host or self.host == _UNSPECIFIED or any(c in self.host for c in "[]# /"):
			raise ValueError(f"not a host a server can dial: {self.host!r}")
		if not MIN_PORT <= self.port <= MAX_PORT:
			raise ValueError(f"the port must be from {MIN_PORT} to {MAX_PORT}: {self.port}")

	@property
	def endpoint(self) -> str:
		host = f"[{self.host}]" if _is_ipv6(self.host) else self.host
		return f"tls:{host}:{self.port}"

	def __str__(self) -> str:
		return f"{SCHEME}{self.endpoint}#{self.pin}"


def _is_ipv6(host: str) -> bool:
	try:
		return isinstance(ipaddress.ip_address(host), ipaddress.IPv6Address)
	except ValueError:
		return False
