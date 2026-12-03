# nvdaMcpBridge tests -- FakeMessageDialog, standing in for the MessageDialog port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# held=True keeps show() open until release() or close(), so a test can act while the person types.

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence

from nvdaMcpBridge.domain.ports.message_dialog import DialogOutcome, MessageDialog

CANCELLED = DialogOutcome(text=None)


class FakeMessageDialog(MessageDialog):
	def __init__(
		self,
		outcome: DialogOutcome = CANCELLED,
		*,
		held: bool = False,
		while_open: Callable[[], None] | None = None,
	) -> None:
		self.outcome = outcome
		self.shown: list[tuple[str | None, list[str], bool]] = []
		self.closes = 0
		self.opened = threading.Event()
		self._while_open = while_open
		self._release = threading.Event()
		if not held:
			self._release.set()

	def show(self, question: str | None, quick_replies: Sequence[str], focus_replies: bool) -> DialogOutcome:
		self.shown.append((question, list(quick_replies), focus_replies))
		if self.closes:
			return CANCELLED
		self.opened.set()
		if self._while_open is not None:
			self._while_open()
		assert self._release.wait(timeout=10.0), "a held FakeMessageDialog was never released"
		return CANCELLED if self.closes else self.outcome

	def close(self) -> None:
		self.closes += 1
		self._release.set()

	def release(self, outcome: DialogOutcome | None = None) -> None:
		if outcome is not None:
			self.outcome = outcome
		self._release.set()
