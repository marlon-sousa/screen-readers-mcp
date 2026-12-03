# nvdaMcpBridge domain ports -- the BlockedAddressStore port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, where the blocked addresses are kept across NVDA restarts.
# IMPLEMENTED BY: adapters/json_blocked_address_store.py; tests/fakes/blocked_address_store.py.
# USED BY: domain/controllers/address_blocks.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from ..entities.blocked_address import BlockedAddress


class BlockedAddressStore(ABC):
	@abstractmethod
	def load(self) -> list[BlockedAddress]:
		"""An empty list when nothing was ever saved; raises when what was saved cannot be read."""

	@abstractmethod
	def save(self, blocked: list[BlockedAddress]) -> None:
		"""Replaces everything saved; raises OSError when it cannot be written."""
