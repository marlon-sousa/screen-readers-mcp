# Unit tests for wiring.py -- the composition root.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from pathlib import Path

from fakes.adapter_factory import FakeAdapterFactory
from fakes.announcer import FakeAnnouncer
from fakes.gesture_resolver import FakeGestureResolver
from fakes.log_capture import FakeLogCapture
from fakes.machine_describer import FakeMachineDescriber
from fakes.session_signals import FakeSessionSignals
from fakes.transport import FakeTransport
from fakes.user_prompter import FakeUserPrompter
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.domain.controllers.commands.registry import NVDA_FEATURES
from nvdaMcpBridge.domain.controllers.session import Session
from nvdaMcpBridge.wiring import build_session


def test_build_session_composes_a_working_stack(tmp_path: Path) -> None:
	hello = p.encode_message(
		p.Request(id=1, cmd="hello", params={"mode": "silent", "protocolVersion": p.PROTOCOL_VERSION})
	)
	transport = FakeTransport([hello], on_empty="closed")
	factory = FakeAdapterFactory()

	log_capture = FakeLogCapture()
	session = build_session(
		transport,
		factory,
		tmp_path,
		"2026.1.0",
		FakeSessionSignals(),
		FakeAnnouncer(),
		log_capture,
		FakeUserPrompter(),
		FakeGestureResolver(),
		FakeMachineDescriber(),
	)
	assert isinstance(session, Session)
	session.run()

	assert factory.built_mode is p.CaptureMode.SILENT
	responses = transport.responses()
	assert responses[0]["result"]["mode"] == "silent"
	assert responses[0]["result"]["reader"] == {"name": "nvda", "version": "2026.1.0"}
	assert responses[0]["result"]["features"] == [c.value for c in NVDA_FEATURES]
	assert bytes(transport.outbox).endswith(b"\n")
	assert len(list(tmp_path.glob("session-*.log"))) == 1
	assert log_capture.events == [("start", None), ("stop",)]
