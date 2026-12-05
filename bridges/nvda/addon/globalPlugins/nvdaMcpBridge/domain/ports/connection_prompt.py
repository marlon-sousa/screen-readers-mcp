# nvdaMcpBridge domain -- the ConnectionPrompt port: asking the person whether a session may start.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, the question put to the person before a session's hello is allowed to act.
# USED BY: the Session, which shows it, polls it and closes it.
# IMPLEMENTED BY: adapters/nvda_connection_prompt.py and tests/fakes/connection_prompt.py.

from __future__ import annotations

import enum
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ... import protocol


@dataclass(frozen=True)
class ConnectionQuestion:
	#: The transport's peer: LOCAL_PEER for the local endpoint, otherwise the remote address.
	peer: str
	mode: protocol.CaptureMode
	#: Empty when the agent declared none.
	persona: str
	seconds: float


class PromptAnswer(enum.Enum):
	ALLOW = "allow"
	REFUSE = "refuse"


class PromptClosed(enum.Enum):
	"""Why the bridge, rather than the person, closed the prompt."""

	UNANSWERED = "unanswered"
	#: The agent's connection ended while the person was deciding.
	WITHDRAWN = "withdrawn"
	#: The bridge is stopping, or the person pressed the panic gesture.
	STOPPED = "stopped"


class ConnectionPrompt(ABC):
	@abstractmethod
	def show(self, question: ConnectionQuestion) -> None:
		"""Returns at once; called from the session thread."""

	@abstractmethod
	def answer(self) -> PromptAnswer | None:
		"""None while the person has not answered; never blocks."""

	@abstractmethod
	def close(self, why: PromptClosed) -> None:
		"""Thread-safe and idempotent; tells the person why when they did not close it themselves."""
