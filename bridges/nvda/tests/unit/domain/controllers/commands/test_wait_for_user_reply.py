# Unit tests for domain/controllers/commands/wait_for_user_reply.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from fakes.adapter_factory import FakeAdapterFactory
from fakes.clock import FakeClock
from fakes.transcript import FakeTranscript
from fakes.user_prompter import FakeUserPrompter
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.controllers.commands.command_handler import (
	MAX_POLL_TIMEOUT,
	CommandError,
)
from nvdaMcpBridge.domain.controllers.commands.wait_for_user_reply import (
	WaitForUserReplyHandler,
)
from nvdaMcpBridge.domain.entities.user_prompt import UserPrompt
from support.context import adapters_from, make_context, request


def _make_ctx(clock: FakeClock):
	factory = FakeAdapterFactory()
	adapters = adapters_from(factory)
	user_prompter = FakeUserPrompter()
	transcript = FakeTranscript()
	ctx = make_context(
		clock,
		adapters=adapters,
		user_prompter=user_prompter,
		transcript=transcript,
	)
	return ctx, factory, transcript


def test_poll_miss_returns_answered_false(clock: FakeClock) -> None:
	ctx, _, _ = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)
	result = WaitForUserReplyHandler().execute(
		ctx, request("waitForUserReply", ticket=prompt.ticket, timeout=0.0)
	)
	assert result.answered is False
	assert prompt.answered is False
	assert ctx.get_outstanding_prompt() is prompt


def test_wrong_ticket_is_error(clock: FakeClock) -> None:
	ctx, _, _ = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)
	with pytest.raises(CommandError, match="no outstanding prompt"):
		WaitForUserReplyHandler().execute(
			ctx, request("waitForUserReply", ticket="bogus-ticket", timeout=0.0)
		)


def test_answered_resumes_speech_and_clears_prompt(clock: FakeClock) -> None:
	ctx, factory, _ = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)
	prompt.answer()
	result = WaitForUserReplyHandler().execute(
		ctx, request("waitForUserReply", ticket=prompt.ticket, timeout=0.0)
	)
	assert result.answered is True
	assert result.text == ""
	assert factory.speech_source.resumed == 1
	assert ctx.get_outstanding_prompt() is None


def test_expired_prompt_resumes_speech_and_returns_answered_false(
	clock: FakeClock,
) -> None:
	ctx, factory, _ = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)
	clock.advance(301.0)
	result = WaitForUserReplyHandler().execute(
		ctx, request("waitForUserReply", ticket=prompt.ticket, timeout=0.0)
	)
	assert result.answered is False
	assert factory.speech_source.resumed == 1
	assert ctx.get_outstanding_prompt() is None


def test_poll_timeout_is_clamped_below_the_inactivity_window(clock: FakeClock) -> None:
	ctx, _, transcript = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)

	started = clock.monotonic()
	result = WaitForUserReplyHandler().execute(
		ctx, request("waitForUserReply", ticket=prompt.ticket, timeout=300.0)
	)
	elapsed = clock.monotonic() - started

	assert result.answered is False
	assert elapsed == pytest.approx(MAX_POLL_TIMEOUT, abs=1.0)
	assert ctx.get_outstanding_prompt() is prompt
	assert any(event[0] == "note" and "clamped" in event[1] for event in transcript.events), (
		f"the clamp was not recorded in the transcript: {transcript.events}"
	)


def test_no_outstanding_prompt_is_error(clock: FakeClock) -> None:
	ctx, _, _ = _make_ctx(clock)
	with pytest.raises(CommandError, match="no outstanding prompt"):
		WaitForUserReplyHandler().execute(ctx, request("waitForUserReply", ticket="anything", timeout=0.0))


def test_an_answer_sent_from_the_dialog_returns_its_text_and_is_read(clock: FakeClock) -> None:
	ctx, _, _ = _make_ctx(clock)
	prompt = UserPrompt("do the thing", clock)
	ctx.set_outstanding_prompt(prompt)
	ctx.conversation.record(p.UserMessage(text="Yes", cancelled=False, sentAt="t", replyTo=prompt.ticket))
	prompt.answer("Yes")

	result = WaitForUserReplyHandler().execute(
		ctx, request("waitForUserReply", ticket=prompt.ticket, timeout=0.0)
	)

	assert result.answered is True
	assert result.text == "Yes"
	assert ctx.conversation.state is p.ConversationState.IDLE
	assert ctx.conversation.read_all() == []


def test_it_answers_while_the_person_holds_the_floor() -> None:
	assert WaitForUserReplyHandler.allowed_while_floor_held is True
