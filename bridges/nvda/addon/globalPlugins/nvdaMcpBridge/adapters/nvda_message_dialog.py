# nvdaMcpBridge adapters -- NvdaMessageDialog: the person's message dialog, on NVDA's main thread.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing MessageDialog by showing views/message_dialog.py modally on NVDA's main thread.
# BUILT BY: plugin.py, one per message turn, so a close() can never reach a later turn's dialog.
# USED BY: TalkToAgent, which shows it; the SessionContext, which closes it at teardown; plugin.py, which
# brings it back to the front when the person asks for the dialog while it is open.

from __future__ import annotations

import threading
from collections.abc import Sequence

import gui
import wx
from logHandler import log

from ..domain.ports.message_dialog import DialogOutcome, MessageDialog
from ..views.message_dialog import AgentMessageDialog

_CANCELLED = DialogOutcome(text=None)


class NvdaMessageDialog(MessageDialog):
	def __init__(self) -> None:
		self._lock = threading.Lock()
		self._view: AgentMessageDialog | None = None
		self._closed = False

	def show(self, question: str | None, quick_replies: Sequence[str], focus_replies: bool) -> DialogOutcome:
		done = threading.Event()
		box: list[DialogOutcome] = []

		def run() -> None:
			try:
				box.append(self._show_on_main(question, quick_replies, focus_replies))
			except Exception:
				log.error("nvdaMcpBridge: the message dialog failed", exc_info=True)
			finally:
				done.set()

		try:
			wx.CallAfter(run)
		except Exception:
			return _CANCELLED
		done.wait()
		return box[0] if box else _CANCELLED

	def close(self) -> None:
		with self._lock:
			self._closed = True
			view = self._view
		if view is not None:
			try:
				wx.CallAfter(view.cancel)
			except Exception:
				pass

	def bring_to_front(self) -> bool:
		"""Main thread only; False when no dialog is open."""
		with self._lock:
			view = self._view
		if view is None:
			return False
		view.Raise()
		view.focus_start()
		return True

	def _show_on_main(
		self, question: str | None, quick_replies: Sequence[str], focus_replies: bool
	) -> DialogOutcome:
		with self._lock:
			if self._closed:
				return _CANCELLED
			view = AgentMessageDialog(gui.mainFrame, question, quick_replies, focus_replies)
			self._view = view
		gui.mainFrame.prePopup()
		try:
			view.ShowModal()
			return DialogOutcome(text=view.sent_text)
		finally:
			gui.mainFrame.postPopup()
			with self._lock:
				self._view = None
			view.Destroy()
