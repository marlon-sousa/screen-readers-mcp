# Integration scenario: the person speaks first, over a real session and its dispatcher, headless.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from fakes.adapter_factory import FakeAdapterFactory
from fakes.announcer import FakeAnnouncer
from fakes.gesture_resolver import FakeGestureResolver
from fakes.log_capture import FakeLogCapture
from fakes.loopback_transport import loopback_pair
from fakes.machine_describer import FakeMachineDescriber
from fakes.message_dialog import FakeMessageDialog
from fakes.session_signals import FakeSessionSignals
from fakes.user_prompter import FakeUserPrompter
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.adapters.json_lines_channel import JsonLinesChannel
from nvdaMcpBridge.domain.controllers.session import Session
from nvdaMcpBridge.domain.controllers.talk_to_agent import TalkToAgent
from nvdaMcpBridge.domain.ports.message_dialog import DialogOutcome
from nvdaMcpBridge.wiring import build_session
from support.roundtrip import read_reply, request

REPLIES = ["Yes", "No"]


class Agent:
	def __init__(self, channel: JsonLinesChannel) -> None:
		self._channel = channel
		self._next_id = 0

	def send(self, cmd: str, **params: Any) -> dict[str, Any]:
		self._next_id += 1
		self._channel.write(request(self._next_id, cmd, **params))
		return read_reply(self._channel, awaiting=f"{cmd} (id {self._next_id})")

	def result(self, cmd: str, **params: Any) -> dict[str, Any]:
		reply = self.send(cmd, **params)
		assert reply["error"] is None, f"{cmd} failed: {reply['error']}"
		return reply["result"]


def _person_writes(session: Session, dialog: FakeMessageDialog) -> threading.Thread:
	"""What plugin.py does when the person presses M in the agent layer."""
	talk = TalkToAgent(session.session_context, dialog, REPLIES)
	thread = threading.Thread(target=talk.run, daemon=True)
	thread.start()
	return thread


def test_the_person_takes_the_floor_and_the_agent_must_listen(tmp_path: Path) -> None:
	bridge_end, agent_end = loopback_pair()
	factory = FakeAdapterFactory()
	session = build_session(
		bridge_end,
		factory,
		tmp_path,
		"2026.1.0",
		FakeSessionSignals(),
		FakeAnnouncer(),
		FakeLogCapture(),
		FakeUserPrompter(),
		FakeGestureResolver(),
		FakeMachineDescriber(),
	)
	agent = Agent(JsonLinesChannel(agent_end))
	session_thread = threading.Thread(target=session.run, daemon=True)
	session_thread.start()
	try:
		hello = agent.result("hello", mode="silent", protocolVersion=p.PROTOCOL_VERSION)
		assert p.Feature.INTERACT_LISTEN.value in hello["features"]

		dialog = FakeMessageDialog(held=True)
		person = _person_writes(session, dialog)
		assert dialog.opened.wait(timeout=5.0)

		refused = agent.send("typeText", text="secret")
		assert refused["error"]["code"] == "userIsTyping"
		assert factory.text_typer.typed == [], "the agent's keys reached the person's dialog"
		assert agent.result("ping")["conversation"] == "typing"
		assert agent.result("listenToUser") == {"state": "typing", "messages": []}

		dialog.release(DialogOutcome("look at the menu"))
		person.join(timeout=5.0)

		assert agent.send("pressGesture", gestures=["tab"])["error"]["code"] == "listenFirst"
		heard = agent.result("listenToUser")
		assert heard["state"] == "idle"
		assert [(m["text"], m["cancelled"]) for m in heard["messages"]] == [("look at the menu", False)]
		assert agent.send("pressGesture", gestures=["tab"])["error"] is None

		ticket = agent.result("askUser", prompt="Is the menu open?")["ticket"]
		answer = FakeMessageDialog(DialogOutcome("Yes"))
		_person_writes(session, answer).join(timeout=5.0)
		assert answer.shown == [("Is the menu open?", REPLIES, True)]
		reply = agent.result("waitForUserReply", ticket=ticket, timeout=1.0)
		assert reply == {"answered": True, "text": "Yes"}
		assert agent.result("ping")["conversation"] == "idle"
		assert agent.result("listenToUser")["messages"] == []

		cancel = FakeMessageDialog()
		_person_writes(session, cancel).join(timeout=5.0)
		assert agent.result("ping")["conversation"] == "idle"
		cancelled = agent.result("listenToUser")["messages"]
		assert [(m["text"], m["cancelled"]) for m in cancelled] == [("", True)]

		assert agent.result("bye") == {"ok": True}
	finally:
		session_thread.join(timeout=5.0)

	assert not session_thread.is_alive()
	assert factory.speech_source.stopped == 1


def test_a_session_that_ends_while_the_person_types_closes_the_dialog(tmp_path: Path) -> None:
	bridge_end, agent_end = loopback_pair()
	factory = FakeAdapterFactory()
	session = build_session(
		bridge_end,
		factory,
		tmp_path,
		"2026.1.0",
		FakeSessionSignals(),
		FakeAnnouncer(),
		FakeLogCapture(),
		FakeUserPrompter(),
		FakeGestureResolver(),
		FakeMachineDescriber(),
	)
	agent = Agent(JsonLinesChannel(agent_end))
	session_thread = threading.Thread(target=session.run, daemon=True)
	session_thread.start()
	agent.result("hello", mode="silent", protocolVersion=p.PROTOCOL_VERSION)

	dialog = FakeMessageDialog(held=True)
	person = _person_writes(session, dialog)
	assert dialog.opened.wait(timeout=5.0)
	assert agent.result("bye") == {"ok": True}
	session_thread.join(timeout=5.0)
	person.join(timeout=5.0)

	assert dialog.closes == 1
	assert not person.is_alive()
	source = factory.speech_source
	assert source.stopped == 1
	assert source.resumed == 0, "the dialog's restore re-armed suppression on a session already torn down"
