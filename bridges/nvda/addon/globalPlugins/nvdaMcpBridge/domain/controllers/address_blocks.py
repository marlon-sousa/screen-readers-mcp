# nvdaMcpBridge domain -- AddressBlocks: the blocked addresses, kept and saved.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: controller owning the AuthLockout entity and the BlockedAddressStore port; loads when built, saves
#       after every change, and serialises every call, since two threads call it.
# BUILT BY: plugin.py, once, so the blocks outlive any one listener.
# USED BY: adapters/authenticating_listener.py on the accept thread, and the Unblock dialog on NVDA's main
#          thread.

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

from ..entities.auth_lockout import AuthLockout

if TYPE_CHECKING:
	from ..entities.blocked_address import BlockedAddress
	from ..ports.blocked_address_store import BlockedAddressStore
	from ..ports.clock import Clock
	from ..ports.log import Log


class AddressBlocks:
	def __init__(self, clock: Clock, store: BlockedAddressStore, log: Log) -> None:
		"""A store that cannot be read is logged and treated as empty, so the bridge still starts."""
		self._clock = clock
		self._store = store
		self._log = log
		self._lock = threading.Lock()
		try:
			saved = store.load()
		except Exception:
			log.error(
				"nvdaMcpBridge: could not read the blocked addresses; starting with none", exc_info=True
			)
			saved = []
		self._lockout = AuthLockout(saved)

	def refuse_if_blocked(self, address: str) -> bool:
		"""True when ``address`` is blocked, and then this attempt is saved as its last."""
		with self._lock:
			if not self._lockout.is_blocked(address):
				return False
			self._lockout.record_blocked_attempt(address, self._clock.time())
			self._save()
			return True

	def record_failure(self, address: str) -> BlockedAddress | None:
		"""The block this wrong password started; None when it started none."""
		with self._lock:
			record = self._lockout.record_failure(address, self._clock.time())
			if record is not None:
				self._save()
			return record

	def record_success(self, address: str) -> None:
		with self._lock:
			self._lockout.record_success(address)

	def unblock(self, address: str) -> bool:
		"""False when ``address`` was not blocked."""
		with self._lock:
			removed = self._lockout.unblock(address)
			if removed:
				self._save()
			return removed

	def blocked(self) -> list[BlockedAddress]:
		"""Newest block first."""
		with self._lock:
			return self._lockout.blocked()

	def _save(self) -> None:
		"""A failed write is logged, and the change still holds in memory until NVDA restarts."""
		try:
			self._store.save(self._lockout.blocked())
		except Exception:
			self._log.error("nvdaMcpBridge: could not save the blocked addresses", exc_info=True)
