# nvdaMcpBridge domain -- the MessageDialog port: where the person writes to the agent.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, the dialog in which the person answers a question or sends the agent a message.
# USED BY: TalkToAgent shows it; the SessionContext closes it when the session ends.
# IMPLEMENTED BY: adapters/nvda_message_dialog.py and tests/fakes/message_dialog.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class DialogOutcome:
	#: None when the person cancelled; never empty, because an empty field sends nothing.
	text: str | None

	@property
	def cancelled(self) -> bool:
		return self.text is None


class MessageDialog(ABC):
	@abstractmethod
	def show(self, question: str | None, quick_replies: Sequence[str], focus_replies: bool) -> DialogOutcome:
		"""Blocks until Send or Cancel; never call it on NVDA's main thread, which must run the dialog."""

	@abstractmethod
	def close(self) -> None:
		"""Thread-safe and idempotent; a dialog closed before it is shown returns cancelled at once."""
