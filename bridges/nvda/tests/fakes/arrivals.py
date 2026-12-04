# nvdaMcpBridge tests -- FakeArrivals and FakeArrival, standing in for the Arrivals seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import queue
import threading

from nvdaMcpBridge.adapters.ports.arrivals import Arrival, Arrivals
from nvdaMcpBridge.adapters.ports.listener import ListenerClosed
from nvdaMcpBridge.adapters.ports.transport import Transport


class FakeArrival(Arrival):
	"""Hands over ``transport`` on handshake(), or fails the handshake when it is None."""

	def __init__(self, transport: Transport | None, peer: str) -> None:
		self._transport = transport
		self._peer = peer
		self.handshakes = 0
		self.closed = False

	@property
	def peer(self) -> str:
		return self._peer

	def handshake(self) -> Transport:
		self.handshakes += 1
		if self._transport is None:
			self.closed = True
			raise TimeoutError
		return self._transport

	def close(self) -> None:
		self.closed = True


class FakeArrivals(Arrivals):
	def __init__(self, endpoint: str = "127.0.0.1:0", *, poll_timeout: float = 0.02) -> None:
		self._endpoint = endpoint
		self._poll_timeout = poll_timeout
		self._arrivals: queue.Queue[Arrival] = queue.Queue()
		self._closed = threading.Event()
		self.opened = False
		self.closes = 0

	def arrive(self, arrival: Arrival) -> None:
		self._arrivals.put(arrival)

	@property
	def endpoint(self) -> str:
		return self._endpoint

	def open(self) -> None:
		self.opened = True

	def accept(self) -> Arrival:
		if self._closed.is_set():
			raise ListenerClosed
		try:
			return self._arrivals.get(timeout=self._poll_timeout)
		except queue.Empty:
			if self._closed.is_set():
				raise ListenerClosed from None
			raise TimeoutError from None

	def close(self) -> None:
		self.closes += 1
		self._closed.set()
