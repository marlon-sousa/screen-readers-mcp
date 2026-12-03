# Unit tests for domain/entities/conversation.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.entities.conversation import Conversation


def _sent(text: str = "hello", reply_to: str | None = None) -> p.UserMessage:
	return p.UserMessage(text=text, cancelled=False, sentAt="t", replyTo=reply_to)


def _cancelled() -> p.UserMessage:
	return p.UserMessage(text="", cancelled=True, sentAt="t")


def test_a_new_conversation_is_idle_and_refuses_nothing() -> None:
	conversation = Conversation()
	assert conversation.state is p.ConversationState.IDLE
	assert conversation.refusal() is None


def test_taking_the_floor_makes_it_typing_and_refuses_with_user_is_typing() -> None:
	conversation = Conversation()
	assert conversation.take_floor() is True
	assert conversation.state is p.ConversationState.TYPING
	refusal = conversation.refusal()
	assert refusal is not None
	assert refusal.code is p.ErrorCode.USER_IS_TYPING
	assert "listen_to_user" in refusal.message


def test_the_floor_cannot_be_taken_twice() -> None:
	conversation = Conversation()
	assert conversation.take_floor() is True
	assert conversation.take_floor() is False


def test_a_sent_message_gives_the_floor_back_and_asks_the_agent_to_listen_first() -> None:
	conversation = Conversation()
	conversation.take_floor()
	conversation.record(_sent())
	assert conversation.state is p.ConversationState.SENT
	refusal = conversation.refusal()
	assert refusal is not None
	assert refusal.code is p.ErrorCode.LISTEN_FIRST


def test_a_cancellation_is_queued_but_leaves_the_conversation_idle() -> None:
	conversation = Conversation()
	conversation.take_floor()
	conversation.record(_cancelled())
	assert conversation.state is p.ConversationState.IDLE
	assert conversation.read_all() == [_cancelled()]


def test_reading_returns_every_message_oldest_first_and_empties_the_queue() -> None:
	conversation = Conversation()
	conversation.record(_sent("one"))
	conversation.record(_cancelled())
	conversation.record(_sent("two"))
	assert [m.text for m in conversation.read_all()] == ["one", "", "two"]
	assert conversation.read_all() == []
	assert conversation.state is p.ConversationState.IDLE


def test_typing_outranks_an_unread_message() -> None:
	conversation = Conversation()
	conversation.record(_sent())
	conversation.take_floor()
	assert conversation.state is p.ConversationState.TYPING


def test_an_answer_read_through_wait_for_user_reply_leaves_the_others_unread() -> None:
	conversation = Conversation()
	conversation.record(_sent("answer", reply_to="t1"))
	conversation.record(_sent("aside"))
	conversation.mark_answer_read("t1")
	assert [m.text for m in conversation.read_all()] == ["aside"]


def test_releasing_the_floor_without_an_outcome_returns_to_idle() -> None:
	conversation = Conversation()
	conversation.take_floor()
	conversation.release_floor()
	assert conversation.state is p.ConversationState.IDLE


def test_a_closed_conversation_lets_nobody_take_the_floor() -> None:
	conversation = Conversation()
	conversation.close()
	assert conversation.closed is True
	assert conversation.take_floor() is False
