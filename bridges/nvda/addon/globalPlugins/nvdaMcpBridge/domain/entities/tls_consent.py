# nvdaMcpBridge domain -- TlsConsent: whether starting on the network must ask the person first.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, decides from the stored acceptance date what each start route does and whether ticking
#       auto-start asks.
# USED BY: the bridge dialog, the agent layer's S and the load path in plugin.py.

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import date

from .connection_mode import ConnectionMode


class StartRoute(enum.Enum):
	BY_HAND = "by-hand"
	AUTOMATIC = "automatic"


class StartStep(enum.Enum):
	START = "start"
	ASK_FIRST = "ask-first"
	START_AND_ANNOUNCE = "start-and-announce"
	REFUSE = "refuse"


@dataclass(frozen=True)
class TlsConsent:
	"""None means the warning was never accepted for good."""

	accepted_on: date | None

	@property
	def accepted(self) -> bool:
		return self.accepted_on is not None

	def before_start(self, mode: ConnectionMode, route: StartRoute) -> StartStep:
		if route is StartRoute.BY_HAND:
			return StartStep.START if self.accepted or mode is not ConnectionMode.TLS else StartStep.ASK_FIRST
		if mode is not ConnectionMode.TLS:
			return StartStep.START_AND_ANNOUNCE
		# Nobody is there to answer an automatic start, so it rests on an acceptance already stored.
		return StartStep.START_AND_ANNOUNCE if self.accepted else StartStep.REFUSE

	def asks_when_auto_start_ticked(self, mode: ConnectionMode) -> bool:
		return mode is ConnectionMode.TLS
