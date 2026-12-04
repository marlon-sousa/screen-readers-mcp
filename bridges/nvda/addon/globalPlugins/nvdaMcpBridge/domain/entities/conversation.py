# nvdaMcpBridge domain -- Conversation: who holds the floor, and what the person has said.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: entity, the conversation state and the queue of the person's unread messages.
# BUILT BY: the SessionContext, one per session.
# USED BY: TalkToAgent writes it; the Session's dispatcher, ping, listenToUser and waitForUserReply read it.
# Thread-safe: the thread running TalkToAgent writes while the session thread reads.

from __future__ import annotations

import threading
from dataclasses import dataclass

from ... import protocol

_TYPING_REFUSAL = "The user is typing a message to you. Wait for it with listen_to_user."
_SENT_REFUSAL = "First, listen to the message the user has sent, with listen_to_user."


@dataclass(frozen=True)
class FloorRefusal:
	code: protocol.ErrorCode
	message: str


class Conversation:
	def __init__(self) -> None:
		self._lock = threading.Lock()
		self._typing = False
		self._closed = False
		self._unread: list[protocol.UserMessage] = []

	@property
	def state(self) -> protocol.ConversationState:
		with self._lock:
			return self._state()

	@property
	def closed(self) -> bool:
		with self._lock:
			return self._closed

	def take_floor(self) -> bool:
		"""False when the floor is already held or the session has ended; the caller then opens nothing."""
		with self._lock:
			if self._typing or self._closed:
				return False
			self._typing = True
			return True

	def record(self, message: protocol.UserMessage) -> None:
		"""Gives the floor back; a cancellation is queued for listenToUser but leaves nothing to listen to."""
		with self._lock:
			self._unread.append(message)
			self._typing = False

	def release_floor(self) -> None:
		"""Idempotent; for a turn that ends without an outcome."""
		with self._lock:
			self._typing = False

	def close(self) -> None:
		with self._lock:
			self._closed = True

	def read_all(self) -> list[protocol.UserMessage]:
		"""Oldest first; every entry returned is read and leaves the queue."""
		with self._lock:
			messages, self._unread = self._unread, []
			return messages

	def mark_answer_read(self, ticket: str) -> None:
		with self._lock:
			self._unread = [message for message in self._unread if message.replyTo != ticket]

	def refusal(self) -> FloorRefusal | None:
		"""None when commands may run."""
		with self._lock:
			state = self._state()
		if state is protocol.ConversationState.TYPING:
			return FloorRefusal(protocol.ErrorCode.USER_IS_TYPING, _TYPING_REFUSAL)
		if state is protocol.ConversationState.SENT:
			return FloorRefusal(protocol.ErrorCode.LISTEN_FIRST, _SENT_REFUSAL)
		return None

	def _state(self) -> protocol.ConversationState:
		if self._typing:
			return protocol.ConversationState.TYPING
		if any(not message.cancelled for message in self._unread):
			return protocol.ConversationState.SENT
		return protocol.ConversationState.IDLE
