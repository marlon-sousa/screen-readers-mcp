# nvdaMcpBridge domain -- AuthLockout: which remote addresses are blocked for guessing passwords.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, per-address counts of consecutive wrong passwords and the blocked records; pure, and given
#       every time as an argument.
# BUILT BY: domain/controllers/address_blocks.py, from the saved blocks.
# USED BY: domain/controllers/address_blocks.py, which serialises every call.

from __future__ import annotations

import dataclasses
from collections.abc import Iterable
from typing import Final

from .blocked_address import BlockedAddress

WRONG_PASSWORDS_BEFORE_BLOCK: Final = 5


class AuthLockout:
	def __init__(self, blocked: Iterable[BlockedAddress] = ()) -> None:
		self._blocked: dict[str, BlockedAddress] = {record.address: record for record in blocked}
		self._failures: dict[str, int] = {}

	def is_blocked(self, address: str) -> bool:
		return address in self._blocked

	def record_failure(self, address: str, now: float) -> BlockedAddress | None:
		"""The block this wrong password started; None when it started none."""
		failures = self._failures.get(address, 0) + 1
		if failures < WRONG_PASSWORDS_BEFORE_BLOCK:
			self._failures[address] = failures
			return None
		self._failures.pop(address, None)
		record = BlockedAddress(address, blocked_at=now, last_attempt=now)
		self._blocked[address] = record
		return record

	def record_blocked_attempt(self, address: str, now: float) -> None:
		"""Does nothing when ``address`` is not blocked."""
		record = self._blocked.get(address)
		if record is not None:
			self._blocked[address] = dataclasses.replace(record, last_attempt=now)

	def record_success(self, address: str) -> None:
		self._failures.pop(address, None)

	def unblock(self, address: str) -> bool:
		"""False when ``address`` was not blocked."""
		self._failures.pop(address, None)
		return self._blocked.pop(address, None) is not None

	def blocked(self) -> list[BlockedAddress]:
		"""Newest block first."""
		return sorted(self._blocked.values(), key=lambda record: record.blocked_at, reverse=True)
