# Unit tests for domain/controllers/talk_to_agent.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from fakes.adapter_factory import FakeAdapterFactory
from fakes.announcer import FakeAnnouncer
from fakes.clock import FakeClock
from fakes.message_dialog import CANCELLED, FakeMessageDialog
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.controllers.commands.session_context import SessionContext
from nvdaMcpBridge.domain.controllers.commands.wallclock import format_wallclock
from nvdaMcpBridge.domain.controllers.talk_to_agent import FOCUS_SETTLE_SECONDS, TalkToAgent
from nvdaMcpBridge.domain.entities.speech_buffer import SpeechBuffer
from nvdaMcpBridge.domain.entities.user_prompt import UserPrompt
from nvdaMcpBridge.domain.ports.announcer import SilenceNotice
from nvdaMcpBridge.domain.ports.message_dialog import DialogOutcome
from support.context import make_context

REPLIES = ["Yes", "No"]


@dataclass
class Turn:
	ctx: SessionContext
	factory: FakeAdapterFactory
	announcer: FakeAnnouncer
	dialog: FakeMessageDialog
	clock: FakeClock


def turn(
	clock: FakeClock,
	dialog: FakeMessageDialog | None = None,
	*,
	mode: p.CaptureMode = p.CaptureMode.SILENT,
) -> Turn:
	factory = FakeAdapterFactory()
	announcer = FakeAnnouncer()
	ctx = make_context(clock, adapters=factory.build(mode), announcer=announcer)
	ctx.speech = SpeechBuffer(clock)
	factory.speech_source.start(ctx.speech, lambda: 0)
	return Turn(ctx, factory, announcer, dialog or FakeMessageDialog(DialogOutcome("hello")), clock)


def run(t: Turn) -> bool:
	return TalkToAgent(t.ctx, t.dialog, REPLIES).run()


def only_message(t: Turn) -> p.UserMessage:
	messages = t.ctx.conversation.read_all()
	assert len(messages) == 1
	return messages[0]


def test_a_sent_message_is_queued_and_the_agent_must_listen_first(clock: FakeClock) -> None:
	t = turn(clock)
	clock.advance(1_800_000_000.0)
	assert run(t) is True
	assert t.ctx.conversation.state is p.ConversationState.SENT
	message = only_message(t)
	assert message.text == "hello"
	assert message.cancelled is False
	assert message.replyTo is None
	assert message.focusNote is None
	assert message.sentAt == format_wallclock(1_800_000_000.0)


def test_a_cancellation_is_queued_and_the_conversation_returns_to_idle(clock: FakeClock) -> None:
	t = turn(clock, FakeMessageDialog(CANCELLED))
	run(t)
	assert t.ctx.conversation.state is p.ConversationState.IDLE
	assert only_message(t).cancelled is True


def test_the_floor_is_held_while_the_dialog_is_open(clock: FakeClock) -> None:
	seen: list[p.ConversationState] = []
	t = turn(clock)
	t.dialog = FakeMessageDialog(
		DialogOutcome("hi"), while_open=lambda: seen.append(t.ctx.conversation.state)
	)
	run(t)
	assert seen == [p.ConversationState.TYPING]


def test_a_floor_already_held_opens_no_second_dialog(clock: FakeClock) -> None:
	t = turn(clock)
	t.ctx.conversation.take_floor()
	assert run(t) is False
	assert t.dialog.shown == []


def test_no_dialog_opens_before_hello(clock: FakeClock) -> None:
	dialog = FakeMessageDialog()
	ctx = make_context(clock)
	assert TalkToAgent(ctx, dialog, REPLIES).run() is False
	assert dialog.shown == []


def test_no_dialog_opens_on_a_session_that_is_ending(clock: FakeClock) -> None:
	t = turn(clock)
	t.ctx.end_conversation()
	run(t)
	assert t.dialog.shown == []


def test_without_a_question_focus_starts_in_the_message_field(clock: FakeClock) -> None:
	t = turn(clock)
	run(t)
	assert t.dialog.shown == [(None, REPLIES, False)]


def test_with_a_question_the_dialog_shows_it_and_starts_on_the_quick_replies(clock: FakeClock) -> None:
	t = turn(clock, FakeMessageDialog(DialogOutcome("Yes")))
	prompt = UserPrompt("Is the dialog open?", clock)
	t.ctx.set_outstanding_prompt(prompt)
	run(t)
	assert t.dialog.shown == [("Is the dialog open?", REPLIES, True)]


def test_a_message_sent_with_a_question_outstanding_answers_it(clock: FakeClock) -> None:
	t = turn(clock, FakeMessageDialog(DialogOutcome("Yes")))
	prompt = UserPrompt("Is the dialog open?", clock)
	t.ctx.set_outstanding_prompt(prompt)
	run(t)
	assert prompt.answered is True
	assert prompt.text == "Yes"
	assert only_message(t).replyTo == prompt.ticket


def test_a_cancellation_leaves_the_question_unanswered(clock: FakeClock) -> None:
	t = turn(clock, FakeMessageDialog(CANCELLED))
	prompt = UserPrompt("Is the dialog open?", clock)
	t.ctx.set_outstanding_prompt(prompt)
	run(t)
	assert prompt.answered is False


def test_a_silent_session_is_heard_during_the_dialog_and_quiet_again_after(clock: FakeClock) -> None:
	t = turn(clock)
	suppressing_during: list[bool] = []
	t.dialog = FakeMessageDialog(
		DialogOutcome("hi"),
		while_open=lambda: suppressing_during.append(t.factory.speech_source.is_suppressing()),
	)
	run(t)
	assert suppressing_during == [False]
	assert t.factory.speech_source.is_suppressing() is True
	assert t.announcer.notices == [SilenceNotice.RESUPPRESSED]


def test_a_live_session_has_nothing_to_suspend_or_announce(clock: FakeClock) -> None:
	t = turn(clock, mode=p.CaptureMode.LIVE)
	run(t)
	assert t.factory.speech_source.suspended == 0
	assert t.factory.speech_source.resumed == 0
	assert t.announcer.notices == []


def test_a_window_askuser_already_opened_is_left_open(clock: FakeClock) -> None:
	t = turn(clock)
	t.ctx.suspend_speech()
	run(t)
	assert t.factory.speech_source.suspended == 1
	assert t.factory.speech_source.resumed == 0


def test_speech_mode_off_is_set_to_talk_for_the_dialog_and_back_after(clock: FakeClock) -> None:
	t = turn(clock)
	inspector = t.factory.state_inspector
	inspector.reader_state = dataclasses.replace(inspector.reader_state, speech_mode="off")
	modes: list[str] = []
	t.dialog = FakeMessageDialog(
		DialogOutcome("hi"), while_open=lambda: modes.append(inspector.reader_state.speech_mode)
	)
	run(t)
	assert modes == ["talk"]
	assert inspector.reader_state.speech_mode == "off"
	assert t.factory.state_setter.speech_mode_writes == ["talk", "off"]


def test_speech_mode_talk_is_left_alone(clock: FakeClock) -> None:
	t = turn(clock)
	run(t)
	assert t.factory.state_setter.speech_mode_writes == []


def test_nothing_spoken_while_the_dialog_is_open_is_recorded(clock: FakeClock) -> None:
	t = turn(clock)
	source = t.factory.speech_source
	t.dialog = FakeMessageDialog(DialogOutcome("hi"), while_open=lambda: source.emit("my draft"))
	run(t)
	source.emit("after the dialog")
	entries, _from, _to = t.ctx.speech_buffer.entries_since(0)
	assert [entry[0] for entry in entries] == ["after the dialog"]


def test_a_dialog_that_fails_still_restores_everything_and_gives_the_floor_back(clock: FakeClock) -> None:
	t = turn(clock)
	inspector = t.factory.state_inspector
	inspector.reader_state = dataclasses.replace(inspector.reader_state, speech_mode="beeps")

	def explode() -> None:
		raise RuntimeError("the dialog broke")

	t.dialog = FakeMessageDialog(while_open=explode)
	try:
		run(t)
	except RuntimeError:
		pass
	source = t.factory.speech_source
	assert source.recording is True
	assert source.is_suppressing() is True
	assert inspector.reader_state.speech_mode == "beeps"
	assert t.ctx.conversation.state is p.ConversationState.IDLE


def test_a_session_ended_during_the_dialog_is_not_suppressed_again(clock: FakeClock) -> None:
	t = turn(clock)
	t.dialog = FakeMessageDialog(DialogOutcome("hi"), while_open=t.ctx.end_conversation)
	run(t)
	assert t.factory.speech_source.resumed == 0
	assert t.announcer.notices == []


def test_focus_that_comes_back_leaves_no_note(clock: FakeClock) -> None:
	t = turn(clock)
	focus = t.factory.focus_inspector
	original = focus.info
	in_dialog = dataclasses.replace(original, name="Message", role="EDITABLETEXT", app_module="nvda")

	def type_then_close() -> None:
		focus.info = in_dialog
		focus.upcoming = [in_dialog, original]

	t.dialog = FakeMessageDialog(DialogOutcome("hi"), while_open=type_then_close)
	run(t)
	assert only_message(t).focusNote is None


def test_focus_that_does_not_come_back_is_named_in_a_note(clock: FakeClock) -> None:
	t = turn(clock)
	focus = t.factory.focus_inspector
	moved = dataclasses.replace(focus.info, name="Desktop", role="PANE", app_module="explorer")
	t.dialog = FakeMessageDialog(DialogOutcome("hi"), while_open=lambda: setattr(focus, "info", moved))
	start = clock.monotonic()
	run(t)
	note = only_message(t).focusNote
	assert note is not None
	assert '"Test Button" button in test_app' in note
	assert '"Desktop" pane in explorer' in note
	assert clock.monotonic() - start >= FOCUS_SETTLE_SECONDS
