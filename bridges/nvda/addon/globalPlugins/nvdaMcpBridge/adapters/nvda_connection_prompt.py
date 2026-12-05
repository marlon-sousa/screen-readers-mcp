# nvdaMcpBridge adapters -- NvdaConnectionPrompt: asking the person, on NVDA's main thread.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter implementing ConnectionPrompt by showing views/connection_prompt_dialog.py modally on NVDA's
#       main thread, and speaking why when the bridge rather than the person closed it.
# BUILT BY: plugin.py, one per session that must ask, so a close() can never reach a later session's prompt.
# USED BY: the Session, from its own thread.

from __future__ import annotations

import threading

import gui
import ui
import wx
from logHandler import log

from ..domain.ports.connection_prompt import ConnectionPrompt, ConnectionQuestion, PromptAnswer, PromptClosed
from ..views.connection_prompt_dialog import ConnectionPromptDialog
from .ports.cued_speech import Cue, CuedSpeech

_ATTENTION_HZ = 988
_ATTENTION_MS = 120
_ATTENTION_GAP_MS = 120


class NvdaConnectionPrompt(ConnectionPrompt):
	def __init__(self, cued_speech: CuedSpeech) -> None:
		self._cued_speech = cued_speech
		self._lock = threading.Lock()
		self._view: ConnectionPromptDialog | None = None
		self._answer: PromptAnswer | None = None
		self._closed = False

	def show(self, question: ConnectionQuestion) -> None:
		wx.CallAfter(self._show_on_main, question)

	def answer(self) -> PromptAnswer | None:
		with self._lock:
			return self._answer

	def close(self, why: PromptClosed) -> None:
		with self._lock:
			if self._closed:
				return
			self._closed = True
			view = self._view
		try:
			if view is not None:
				wx.CallAfter(view.cancel)
			spoken = _closing_sentence(why)
			if spoken:
				wx.CallAfter(ui.message, spoken)
		except Exception:
			log.error("nvdaMcpBridge: could not close the connection prompt", exc_info=True)

	def _show_on_main(self, question: ConnectionQuestion) -> None:
		with self._lock:
			if self._closed:
				return
			view = ConnectionPromptDialog(gui.mainFrame, question)
			self._view = view
		self._cued_speech.play(
			Cue((), hz=_ATTENTION_HZ, second_hz=_ATTENTION_HZ, ms=_ATTENTION_MS, gap_ms=_ATTENTION_GAP_MS)
		)
		gui.mainFrame.prePopup()
		try:
			view.ShowModal()
			with self._lock:
				if not self._closed:
					self._answer = PromptAnswer.ALLOW if view.allowed else PromptAnswer.REFUSE
		except Exception:
			log.error("nvdaMcpBridge: the connection prompt failed", exc_info=True)
			with self._lock:
				self._answer = PromptAnswer.REFUSE
		finally:
			gui.mainFrame.postPopup()
			with self._lock:
				self._view = None
			view.Destroy()


def _closing_sentence(why: PromptClosed) -> str:
	if why is PromptClosed.UNANSWERED:
		# Translators: Spoken when the prompt closes because nobody allowed or refused the agent's session.
		return _("Nobody answered, so the agent's session was refused.")
	if why is PromptClosed.WITHDRAWN:
		# Translators: Spoken when the agent gave up asking for a session before the person answered.
		return _("The agent withdrew its request for a session.")
	return ""
