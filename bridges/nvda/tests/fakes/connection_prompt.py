# nvdaMcpBridge tests -- FakeConnectionPrompt, standing in for the ConnectionPrompt port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.ports.connection_prompt import (
	ConnectionPrompt,
	ConnectionQuestion,
	PromptAnswer,
	PromptClosed,
)


class FakeConnectionPrompt(ConnectionPrompt):
	"""Answers ``answer`` once it has been polled ``after`` times; None never answers."""

	def __init__(
		self, answer: PromptAnswer | None = None, *, after: int = 0, fail_to_show: bool = False
	) -> None:
		self._answer = answer
		self._after = after
		self._fail_to_show = fail_to_show
		self.shown: list[ConnectionQuestion] = []
		self.closed: list[PromptClosed] = []
		self.polls = 0

	def show(self, question: ConnectionQuestion) -> None:
		if self._fail_to_show:
			raise RuntimeError("the prompt could not be shown")
		self.shown.append(question)

	def answer(self) -> PromptAnswer | None:
		self.polls += 1
		if self._answer is None or self.polls <= self._after:
			return None
		return self._answer

	def close(self, why: PromptClosed) -> None:
		self.closed.append(why)
