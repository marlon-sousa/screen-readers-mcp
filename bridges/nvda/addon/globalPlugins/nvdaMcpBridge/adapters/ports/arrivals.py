# nvdaMcpBridge adapters -- the Arrivals seam: connections accepted and not yet touched.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam for an accepting edge whose connections may be turned away before their handshake.
# USED BY: adapters/authenticating_listener.py.
# IMPLEMENTED BY: adapters/tls_listener.py and tests/fakes/arrivals.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from .transport import Transport


class Arrival(ABC):
	"""A connection accepted and not yet touched: nothing read from it, nothing written to it."""

	@property
	@abstractmethod
	def peer(self) -> str:
		"""The remote IP address."""

	@abstractmethod
	def handshake(self) -> Transport:
		"""TimeoutError, with the connection closed, when the handshake fails or overruns its deadline."""

	@abstractmethod
	def close(self) -> None:
		"""Idempotent; closes the connection without a handshake."""


class Arrivals(ABC):
	@property
	@abstractmethod
	def endpoint(self) -> str:
		"""Human-readable accepting address, defined once open() has bound."""

	@abstractmethod
	def open(self) -> None:
		"""Raises on a bind failure."""

	@abstractmethod
	def accept(self) -> Arrival:
		"""TimeoutError after a poll window; ListenerClosed after close()."""

	@abstractmethod
	def close(self) -> None:
		"""Idempotent; unblocks a pending accept()."""
