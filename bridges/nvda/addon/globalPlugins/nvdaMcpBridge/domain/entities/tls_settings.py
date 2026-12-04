# nvdaMcpBridge domain -- TlsSettings: whether TLS mode can start, and what is still missing.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, validates the bind address, the port, the stored hash and the hasher against this machine.
# USED BY: the bridge dialog as each field changes, and build_listener before it builds a TLS listener.

from __future__ import annotations

import enum
import ipaddress
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

MIN_PORT: Final = 1024
MAX_PORT: Final = 65535

#: The one address that is valid without belonging to this machine: every IPv4 interface.
ALL_INTERFACES: Final = "0.0.0.0"


class TlsProblem(enum.Enum):
	"""The values are the English the log and build_listener's refusal use; the dialog translates its own."""

	CANNOT_VERIFY = "this NVDA cannot verify passwords"
	NO_ADDRESS = "enter a bind address"
	NOT_AN_IP = "the bind address is not an IP address"
	NOT_THIS_MACHINE = "this machine has no address {address}"
	NO_PORT = "enter a port"
	BAD_PORT = "the port must be a number from 1024 to 65535"
	NO_PASSWORD = "set a password"


@dataclass(frozen=True)
class TlsSettings:
	"""``address`` and ``port`` are as typed, surrounding whitespace ignored; None or empty means absent."""

	address: str | None
	port: str | None
	password_hash: str | None
	can_verify: bool
	local_addresses: Sequence[str]

	@property
	def bind_address(self) -> str | None:
		"""The address normalised for binding, or None while it is not valid."""
		if self.address_problem() is not None:
			return None
		return str(ipaddress.ip_address(_text(self.address)))

	@property
	def bind_port(self) -> int | None:
		if self.port_problem() is not None:
			return None
		return int(_text(self.port))

	def address_problem(self) -> TlsProblem | None:
		text = _text(self.address)
		if not text:
			return TlsProblem.NO_ADDRESS
		try:
			address = ipaddress.ip_address(text)
		except ValueError:
			return TlsProblem.NOT_AN_IP
		if str(address) == ALL_INTERFACES:
			return None
		if address not in _parsed(self.local_addresses):
			return TlsProblem.NOT_THIS_MACHINE
		return None

	def port_problem(self) -> TlsProblem | None:
		text = _text(self.port)
		if not text:
			return TlsProblem.NO_PORT
		if not (text.isascii() and text.isdigit()) or not MIN_PORT <= int(text) <= MAX_PORT:
			return TlsProblem.BAD_PORT
		return None

	def problems(self) -> list[TlsProblem]:
		"""Empty means ready; a hasher that cannot verify is reported alone, since nothing typed fixes it."""
		if not self.can_verify:
			return [TlsProblem.CANNOT_VERIFY]
		found = [self.address_problem(), self.port_problem()]
		if not self.password_hash:
			found.append(TlsProblem.NO_PASSWORD)
		return [problem for problem in found if problem is not None]

	@property
	def ready(self) -> bool:
		return not self.problems()

	def describe(self) -> str:
		problems = self.problems()
		if not problems:
			return "Ready to start"
		if problems == [TlsProblem.CANNOT_VERIFY]:
			return "This NVDA cannot verify passwords"
		phrases = [problem.value.format(address=_text(self.address)) for problem in problems]
		return "Before starting: " + "; ".join(phrases)


def _text(value: str | None) -> str:
	return (value or "").strip()


def _parsed(addresses: Sequence[str]) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
	parsed: set[ipaddress.IPv4Address | ipaddress.IPv6Address] = set()
	for raw in addresses:
		try:
			parsed.add(ipaddress.ip_address(raw))
		except ValueError:
			continue
	return parsed
