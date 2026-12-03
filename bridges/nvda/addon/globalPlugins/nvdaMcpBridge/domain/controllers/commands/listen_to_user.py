# nvdaMcpBridge domain -- ListenToUserHandler: read what the person has sent.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: command handler for `listenToUser`, returning and marking read every unread message.
# Never blocks, even while the person is typing: the session serves one request at a time, so waiting
# here would hold every other command; the server does the waiting.

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .... import protocol
from .command_handler import CommandHandler

if TYPE_CHECKING:
	from .session_context import SessionContext


class ListenToUserHandler(CommandHandler):
	allowed_while_floor_held = True

	def execute(self, ctx: SessionContext, request: protocol.Request) -> Any:
		messages = ctx.conversation.read_all()
		if messages:
			ctx.transcript.note(f"listenToUser: {len(messages)} message(s) read")
		return protocol.ListenToUserResult(state=ctx.conversation.state, messages=messages)
