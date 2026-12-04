# Unit tests for domain/controllers/commands/listen_to_user.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from fakes.clock import FakeClock
from fakes.transcript import FakeTranscript
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.controllers.commands.listen_to_user import ListenToUserHandler
from support.context import make_context, request


def _message(text: str) -> p.UserMessage:
	return p.UserMessage(text=text, cancelled=False, sentAt="2026-12-03 10:00:00.000")


def test_it_returns_every_unread_message_and_the_state_after_reading(clock: FakeClock) -> None:
	ctx = make_context(clock)
	ctx.conversation.record(_message("one"))
	ctx.conversation.record(_message("two"))

	result = ListenToUserHandler().execute(ctx, request("listenToUser"))

	assert [m.text for m in result.messages] == ["one", "two"]
	assert result.state is p.ConversationState.IDLE
	assert ctx.conversation.refusal() is None


def test_while_the_person_types_it_answers_at_once_with_the_state(clock: FakeClock) -> None:
	ctx = make_context(clock)
	ctx.conversation.take_floor()

	result = ListenToUserHandler().execute(ctx, request("listenToUser"))

	assert result.state is p.ConversationState.TYPING
	assert result.messages == []


def test_with_nothing_sent_it_returns_an_empty_list(clock: FakeClock) -> None:
	result = ListenToUserHandler().execute(make_context(clock), request("listenToUser"))
	assert result == p.ListenToUserResult(state=p.ConversationState.IDLE, messages=[])


def test_reading_messages_is_noted_in_the_transcript(clock: FakeClock) -> None:
	transcript = FakeTranscript()
	ctx = make_context(clock, transcript=transcript)
	ctx.conversation.record(_message("one"))
	ListenToUserHandler().execute(ctx, request("listenToUser"))
	assert any("listenToUser" in str(event) for event in transcript.events)


def test_it_answers_while_the_person_holds_the_floor_and_counts_as_activity() -> None:
	assert ListenToUserHandler.allowed_while_floor_held is True
	assert ListenToUserHandler.resets_inactivity is True
