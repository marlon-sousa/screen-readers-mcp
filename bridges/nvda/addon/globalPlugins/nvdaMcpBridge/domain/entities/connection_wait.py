# nvdaMcpBridge domain -- ConnectionWait: one wait for the person to allow or refuse a session.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the deadline of one prompt and the outcome its answer, the clock and the channel give.
# USED BY: the Session, while its hello waits for the person.

from __future__ import annotations

import enum
from dataclasses import dataclass


class WaitOutcome(enum.Enum):
	ALLOWED = "allowed"
	REFUSED = "refused"
	UNANSWERED = "unanswered"
	WITHDRAWN = "withdrawn"


@dataclass(frozen=True)
class ConnectionWait:
	started: float
	seconds: float

	def outcome(self, allowed: bool | None, now: float, *, channel_open: bool = True) -> WaitOutcome | None:
		"""None while still waiting; ``allowed`` is None until the person answers.

		A closed channel wins over an answer, so a session nobody is left to run is never allowed.
		"""
		if not channel_open:
			return WaitOutcome.WITHDRAWN
		if allowed is True:
			return WaitOutcome.ALLOWED
		if allowed is False:
			return WaitOutcome.REFUSED
		if now - self.started >= self.seconds:
			return WaitOutcome.UNANSWERED
		return None
