# nvdaMcpBridge domain -- AttemptThrottle: how often one address's failed attempts may be spoken.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, per-address memory of the last announcement, so a scan cannot make the machine chatter; pure.
# BUILT BY: plugin.py, once.
# USED BY: plugin.py, on the thread that reports a failed attempt.

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
	from ..ports.clock import Clock

QUIET_SECONDS: Final = 10.0


class AttemptThrottle:
	def __init__(self, clock: Clock) -> None:
		self._clock = clock
		self._announced: dict[str, float] = {}

	def admit(self, address: str) -> bool:
		"""True, and remembered as announced now, when nothing about ``address`` was in QUIET_SECONDS."""
		now = self._clock.monotonic()
		# Forgetting expired addresses keeps a scan across many addresses from growing this without bound.
		self._announced = {a: at for a, at in self._announced.items() if now - at < QUIET_SECONDS}
		if address in self._announced:
			return False
		self._announced[address] = now
		return True
