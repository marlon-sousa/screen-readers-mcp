# nvdaMcpBridge domain -- TalkToAgent: the person takes the floor and writes to the agent.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: controller, one turn of the person speaking first: the floor, the dialog and the recorded outcome.
# BUILT BY: plugin.py, once per M pressed in the agent layer, from the current SessionContext.
# USED BY: plugin.py, which runs it on a thread of its own: run() blocks while the dialog is open and
# while focus settles, and every NVDA call it makes goes through a port that marshals to the main thread.

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from ... import protocol
from ..ports.announcer import SilenceNotice
from ..ports.message_dialog import DialogOutcome
from .commands.wallclock import format_wallclock

if TYPE_CHECKING:
	from ..entities.user_prompt import UserPrompt
	from ..ports.adapter_factory import AdapterSet
	from ..ports.focus_inspector import FocusInfo
	from ..ports.message_dialog import MessageDialog
	from .commands.session_context import SessionContext

#: How long focus may take to come back after the dialog closes before it is reported as moved.
FOCUS_SETTLE_SECONDS: float = 1.0
FOCUS_POLL_SECONDS: float = 0.05

_TALK = "talk"


class TalkToAgent:
	def __init__(self, ctx: SessionContext, dialog: MessageDialog, quick_replies: Sequence[str]) -> None:
		self._ctx = ctx
		self._dialog = dialog
		self._quick_replies = list(quick_replies)

	def run(self) -> bool:
		"""False when the floor was not taken: already held, or the session has no reader or has ended."""
		ctx = self._ctx
		adapters = ctx.adapters
		conversation = ctx.conversation
		if adapters is None or not conversation.take_floor():
			return False
		ctx.attach_dialog(self._dialog)
		try:
			if conversation.closed:
				return True
			before = self._focus(adapters)
			prompt = ctx.get_outstanding_prompt()
			outcome = self._converse(adapters, prompt)
			self._record(adapters, outcome, prompt, before)
			return True
		finally:
			ctx.detach_dialog(self._dialog)
			conversation.release_floor()

	def _converse(self, adapters: AdapterSet, prompt: UserPrompt | None) -> DialogOutcome:
		"""Restores exactly what it changed, each restore guarded so one failure cannot skip the rest."""
		ctx = self._ctx
		source = adapters.speech_source
		suspended = False
		previous_mode: str | None = None
		paused = False
		try:
			if source.is_suppressing():
				ctx.suspend_speech()
				suspended = True
			mode = adapters.state_inspector.state().speech_mode
			if mode != _TALK:
				adapters.state_setter.set_speech_mode(_TALK)
				previous_mode = mode
			source.pause_recording()
			paused = True
			question = prompt.prompt if prompt is not None and prompt.open else None
			return self._dialog.show(question, self._quick_replies, focus_replies=question is not None)
		finally:
			if paused:
				_guard(source.resume_recording)
			if previous_mode is not None:
				restored_mode = previous_mode
				_guard(lambda: adapters.state_setter.set_speech_mode(restored_mode))
			# A session already ending has stopped its source; re-suppressing it could mute the person.
			if suspended and not ctx.conversation.closed:
				_guard(ctx.resume_speech)
				_guard(lambda: ctx.announcer.silence_notice(SilenceNotice.RESUPPRESSED))

	def _record(
		self,
		adapters: AdapterSet,
		outcome: DialogOutcome,
		prompt: UserPrompt | None,
		before: FocusInfo | None,
	) -> None:
		ctx = self._ctx
		note = _focus_note(before, self._settled_focus(adapters, before))
		sent_at = format_wallclock(ctx.clock.time())
		if outcome.text is None:
			ctx.conversation.record(
				protocol.UserMessage(text="", cancelled=True, sentAt=sent_at, focusNote=note)
			)
			return
		answering = prompt if prompt is not None and prompt.open else None
		ctx.conversation.record(
			protocol.UserMessage(
				text=outcome.text,
				cancelled=False,
				sentAt=sent_at,
				replyTo=answering.ticket if answering is not None else None,
				focusNote=note,
			)
		)
		# After the record, so the waitForUserReply that sees this answer finds the message to mark read.
		if answering is not None:
			answering.answer(outcome.text)

	def _focus(self, adapters: AdapterSet) -> FocusInfo | None:
		"""None when focus cannot be read, which leaves the outcome without a focus note."""
		try:
			return adapters.focus_inspector.focus_info()
		except Exception:
			return None

	def _settled_focus(self, adapters: AdapterSet, before: FocusInfo | None) -> FocusInfo | None:
		if before is None:
			return None
		clock = self._ctx.clock
		deadline = clock.monotonic() + FOCUS_SETTLE_SECONDS
		while True:
			after = self._focus(adapters)
			if after is None or _place(after) == _place(before) or clock.monotonic() >= deadline:
				return after
			clock.sleep(FOCUS_POLL_SECONDS)


def _place(info: FocusInfo) -> tuple[str, str, str | None]:
	return (info.name, info.role, info.app_module)


def _describe(info: FocusInfo) -> str:
	parts = [f'"{info.name}"' if info.name else "", info.role.lower()]
	where = " ".join(part for part in parts if part) or "nothing"
	return f"{where} in {info.app_module}" if info.app_module else where


def _focus_note(before: FocusInfo | None, after: FocusInfo | None) -> str | None:
	if before is None or after is None or _place(before) == _place(after):
		return None
	return (
		f"Focus was on {_describe(before)} before the message dialog and is now on {_describe(after)}; "
		f"leaving it may have closed a menu or committed an edit."
	)


def _guard(action: Callable[[], object]) -> None:
	try:
		action()
	except Exception:
		# Swallowed so the remaining restores still run.
		pass
