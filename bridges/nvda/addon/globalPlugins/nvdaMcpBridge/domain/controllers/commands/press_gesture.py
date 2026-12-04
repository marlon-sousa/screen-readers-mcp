# nvdaMcpBridge domain -- PressGestureHandler: inject keyboard gestures in order.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: command handler for `pressGesture`, reporting the speech each gesture caused in its grace window.
# Every id is parsed and every character checked against the layout before the first press, so a refused
# list presses nothing. A GestureError while pressing aborts the remaining gestures; the session survives.

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .... import protocol
from .command_handler import CommandError, CommandHandler
from .observation import speech_entries, state_snapshot

if TYPE_CHECKING:
	from ...ports.gesture_sender import GestureSender
	from .session_context import SessionContext

READER = "nvda"


class PressGestureHandler(CommandHandler):
	mutates_reader = True

	def execute(self, ctx: SessionContext, request: protocol.Request) -> Any:
		params = protocol.from_dict(protocol.PressGestureParams, request.params)
		grace = max(0, params.graceMs) / 1000.0
		buffer = ctx.speech_buffer
		sender = ctx.adapter_set.gesture_sender
		chords = _checked(params.gestures, sender)

		# Announced before anything is dispatched, so a muted tester hears what is about to happen.
		if params.announce.strip():
			ctx.announce_to_human(params.announce)

		start_index = buffer.next_index()
		presses: list[protocol.GesturePress] = []
		for gesture_id, chord in zip(params.gestures, chords, strict=True):
			# Taken before dispatch, so an empty span means the key said nothing.
			press_from = buffer.next_index()
			ctx.transcript.gesture(gesture_id)
			sender.press(chord)
			buffer.collect_since(press_from, grace)
			presses.append(
				protocol.GesturePress(
					gesture=gesture_id,
					speechFrom=press_from,
					speechTo=buffer.next_index(),
				)
			)

		entries, from_index, to_index = buffer.entries_since(start_index)
		return protocol.GestureResult(
			pressed=presses,
			speech=speech_entries(entries),
			speechFrom=from_index,
			speechTo=to_index,
			# Mode-state only: focus moves asynchronously, so a sample now could report the page just left.
			state=state_snapshot(ctx),
		)


def _checked(gesture_ids: list[str], sender: GestureSender) -> list[protocol.KeyChord]:
	try:
		chords = protocol.parse_gestures(gesture_ids, protocol.Platform.WINDOWS, READER)
	except protocol.GestureNotationError as exc:
		raise _invalid(exc.gesture, exc.reason, str(exc)) from exc
	for gesture_id, chord in zip(gesture_ids, chords, strict=True):
		character = sender.unreachable(chord)
		if character is not None:
			raise _invalid(
				gesture_id,
				protocol.GestureRefusal.UNREACHABLE_CHARACTER,
				f"{gesture_id!r}: no key on the active keyboard layout types {character!r}",
			)
	return chords


def _invalid(gesture_id: str, reason: protocol.GestureRefusal, message: str) -> CommandError:
	return CommandError(
		message,
		code=protocol.ErrorCode.INVALID_GESTURE,
		data={"gesture": gesture_id, "reason": reason.value},
	)
