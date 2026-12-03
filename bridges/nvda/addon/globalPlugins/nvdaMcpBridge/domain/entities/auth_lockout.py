# nvdaMcpBridge domain -- AuthLockout: which remote addresses are refused for guessing passwords.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, per-address consecutive failures and lockout deadlines, kept in memory only; pure.
# BUILT BY: plugin.py, once, so a lockout survives the listener being rebuilt.
# USED BY: adapters/authenticating_listener.py, on the accept thread only.

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
	from ..ports.clock import Clock

FAILURES_BEFORE_LOCKOUT: Final = 5
FIRST_LOCKOUT_SECONDS: Final = 60.0
LONGEST_LOCKOUT_SECONDS: Final = 3600.0


@dataclass
class _Record:
	failures: int = 0
	lockouts: int = 0
	locked_until: float | None = None


class AuthLockout:
	def __init__(self, clock: Clock) -> None:
		self._clock = clock
		self._records: dict[str, _Record] = {}

	def retry_after(self, address: str) -> float | None:
		"""Seconds until ``address`` may try again; None when it is not locked out."""
		record = self._records.get(address)
		if record is None or record.locked_until is None:
			return None
		remaining = record.locked_until - self._clock.monotonic()
		if remaining <= 0:
			record.locked_until = None
			return None
		return remaining

	def record_failure(self, address: str) -> float | None:
		"""The length of the lockout this failure started; None when it started none."""
		record = self._records.setdefault(address, _Record())
		record.failures += 1
		if record.failures < FAILURES_BEFORE_LOCKOUT:
			return None
		duration = min(FIRST_LOCKOUT_SECONDS * 2**record.lockouts, LONGEST_LOCKOUT_SECONDS)
		record.failures = 0
		record.lockouts += 1
		record.locked_until = self._clock.monotonic() + duration
		return duration

	def record_success(self, address: str) -> None:
		self._records.pop(address, None)
