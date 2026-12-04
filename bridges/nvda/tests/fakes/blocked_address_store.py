# nvdaMcpBridge tests -- FakeBlockedAddressStore, standing in for the BlockedAddressStore port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.entities.blocked_address import BlockedAddress
from nvdaMcpBridge.domain.ports.blocked_address_store import BlockedAddressStore


class FakeBlockedAddressStore(BlockedAddressStore):
	"""Keeps what was saved in memory; ``unreadable`` and ``unwritable`` make load and save raise."""

	def __init__(
		self, saved: list[BlockedAddress] | None = None, *, unreadable: bool = False, unwritable: bool = False
	) -> None:
		self.saved: list[BlockedAddress] = list(saved or [])
		self.unreadable = unreadable
		self.unwritable = unwritable
		self.saves = 0

	def load(self) -> list[BlockedAddress]:
		if self.unreadable:
			raise ValueError("the saved blocks are damaged")
		return list(self.saved)

	def save(self, blocked: list[BlockedAddress]) -> None:
		if self.unwritable:
			raise OSError("the disk is full")
		self.saves += 1
		self.saved = list(blocked)
