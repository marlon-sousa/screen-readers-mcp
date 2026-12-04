# Integration scenario: a whole session over real TLS and a real password check, headless.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import socket
import ssl
import struct
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from fakes.adapter_factory import FakeAdapterFactory
from fakes.announcer import FakeAnnouncer
from fakes.blocked_address_store import FakeBlockedAddressStore
from fakes.bridge_config import FakeBridgeConfig
from fakes.gesture_resolver import FakeGestureResolver
from fakes.log import FakeLog
from fakes.log_capture import FakeLogCapture
from fakes.machine_describer import FakeMachineDescriber
from fakes.session_signals import FakeSessionSignals
from fakes.user_prompter import FakeUserPrompter
from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.adapters.argon2_password_hasher import Argon2PasswordHasher
from nvdaMcpBridge.adapters.authenticating_listener import AuthenticatingListener
from nvdaMcpBridge.adapters.bridge_server import BridgeServer, ServerState
from nvdaMcpBridge.adapters.file_tls_identity import FileTlsIdentity
from nvdaMcpBridge.adapters.json_lines_channel import JsonLinesChannel
from nvdaMcpBridge.adapters.real_clock import RealClock
from nvdaMcpBridge.adapters.socket_transport import SocketTransport
from nvdaMcpBridge.adapters.tls_listener import TlsListener
from nvdaMcpBridge.domain.controllers.address_blocks import AddressBlocks
from nvdaMcpBridge.domain.controllers.commands.registry import NVDA_FEATURES
from nvdaMcpBridge.domain.controllers.session import Session
from nvdaMcpBridge.domain.entities.failed_attempt import FailedAttempt
from nvdaMcpBridge.domain.entities.key_pin import KeyPin
from nvdaMcpBridge.domain.ports.message_channel import ChannelClosed, Timeout
from nvdaMcpBridge.wiring import build_session
from support.roundtrip import read_reply, request, wait_until

PASSWORD = "correct horse battery staple"


@dataclass
class Bridge:
	"""The real stack over loopback: TlsListener, AuthenticatingListener, Argon2, BridgeServer, Session."""

	server: BridgeServer
	pin: KeyPin
	host: str
	port: int
	factories: list[FakeAdapterFactory] = field(default_factory=list[FakeAdapterFactory])
	failures: list[tuple[str, FailedAttempt]] = field(default_factory=list[tuple[str, FailedAttempt]])
	blocked: list[str] = field(default_factory=list[str])


def _start(tmp_path: Path, *, deadline: float = 10.0) -> Bridge:
	hasher = Argon2PasswordHasher()
	files = FileTlsIdentity(str(tmp_path / "tls")).load_or_create()
	config = FakeBridgeConfig(password_hash=hasher.hash(PASSWORD))
	clock = RealClock()
	factories: list[FakeAdapterFactory] = []
	failures: list[tuple[str, FailedAttempt]] = []
	blocked: list[str] = []

	def session_factory(transport: Any) -> Session:
		factory = FakeAdapterFactory(speech={"sr+f7": ["Elements list dialog"]})
		factories.append(factory)
		return build_session(
			transport,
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

	def report(address: str, kind: FailedAttempt) -> None:
		failures.append((address, kind))

	server = BridgeServer(None, session_factory, clock=clock, on_failed_attempt=report)
	listener = AuthenticatingListener(
		TlsListener("127.0.0.1", 0, files),
		clock,
		config,
		hasher,
		AddressBlocks(clock, FakeBlockedAddressStore(), FakeLog()),
		server.in_use,
		report,
		blocked.append,
		deadline=deadline,
	)
	server.start(listener)
	endpoint = server.status.endpoint
	assert endpoint is not None
	host, port = endpoint.rsplit(":", 1)
	return Bridge(server, KeyPin.from_spki_der(files.spki_der), host, int(port), factories, failures, blocked)


@pytest.fixture
def bridge(tmp_path: Path) -> Iterator[Bridge]:
	bridge = _start(tmp_path)
	try:
		yield bridge
	finally:
		bridge.server.stop()


def _client_context() -> ssl.SSLContext:
	context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
	context.minimum_version = ssl.TLSVersion.TLSv1_3
	# The pin is the only check, made below, as the server makes it.
	context.check_hostname = False
	context.verify_mode = ssl.CERT_NONE
	return context


def _spki(tls: ssl.SSLSocket) -> bytes:
	der = tls.getpeercert(binary_form=True)
	assert der is not None
	return (
		x509.load_der_x509_certificate(der)
		.public_key()
		.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
	)


def _dial(bridge: Bridge) -> tuple[ssl.SSLSocket, JsonLinesChannel]:
	raw = socket.create_connection((bridge.host, bridge.port), timeout=5.0)
	tls = _client_context().wrap_socket(raw)
	assert tls.version() == "TLSv1.3"
	assert bridge.pin.matches(_spki(tls))
	return tls, JsonLinesChannel(SocketTransport(tls, peer="the bridge"))


def _authenticate(
	bridge: Bridge, password: str = PASSWORD
) -> tuple[ssl.SSLSocket, JsonLinesChannel, dict[str, Any]]:
	tls, agent = _dial(bridge)
	agent.write({"type": "authenticate", "password": password})
	return tls, agent, read_reply(agent, awaiting="the answer to authenticate")


def _assert_hung_up(agent: JsonLinesChannel) -> None:
	deadline = time.monotonic() + 5.0
	while time.monotonic() < deadline:
		try:
			message = agent.read_message()
		except ChannelClosed:
			return
		assert isinstance(message, Timeout), f"expected the bridge to hang up, got {message}"
	raise AssertionError("the bridge did not hang up")


def test_a_whole_session_over_tls(bridge: Bridge) -> None:
	_, agent, answer = _authenticate(bridge)
	try:
		assert answer == {"type": "authenticated"}
		agent.write(request(1, "hello", mode="silent", protocolVersion=p.PROTOCOL_VERSION))
		hello = read_reply(agent, awaiting="hello")
		assert hello["result"]["reader"] == {"name": "nvda", "version": "2026.1.0"}
		assert hello["result"]["features"] == [c.value for c in NVDA_FEATURES]
		assert bridge.server.status.peer == "127.0.0.1"

		payload = {"u": "olá café \U0001f600", "nested": [1, 2, {"x": True}], "long": "x" * 20000}
		agent.write(request(2, "echo", payload=payload))
		assert read_reply(agent, awaiting="echo (id 2)")["result"]["payload"] == payload

		agent.write(request(3, "pressGesture", gestures=["NVDA+f7"]))
		pressed = read_reply(agent, awaiting="pressGesture (id 3)")["result"]
		assert any("Elements list dialog" in e["text"] for e in pressed["speech"])

		agent.write(request(4, "bye"))
		assert read_reply(agent, awaiting="bye")["result"] == {"ok": True}
	finally:
		agent.close()

	wait_until(
		lambda: bridge.server.status.state is ServerState.LISTENING, awaiting="the server to accept again"
	)
	assert bridge.factories[0].speech_source.stopped == 1

	_, again, answer = _authenticate(bridge)
	try:
		assert answer == {"type": "authenticated"}
		again.write(request(1, "hello", mode="live", protocolVersion=p.PROTOCOL_VERSION))
		assert read_reply(again, awaiting="hello")["result"]["mode"] == "live"
		again.write(request(2, "bye"))
		assert read_reply(again, awaiting="bye")["result"] == {"ok": True}
	finally:
		again.close()


def test_a_wrong_password_is_refused_and_hung_up_on(bridge: Bridge) -> None:
	_, agent, answer = _authenticate(bridge, "hunter2")
	try:
		assert answer == {"type": "refused", "reason": "wrong-password", "message": "The password is wrong."}
		_assert_hung_up(agent)
	finally:
		agent.close()
	assert bridge.factories == []


def test_a_second_caller_is_hung_up_on_before_tls_and_reported_in_use(bridge: Bridge) -> None:
	_, first, answer = _authenticate(bridge)
	try:
		assert answer["type"] == "authenticated"
		first.write(request(1, "hello", mode="silent", protocolVersion=p.PROTOCOL_VERSION))
		read_reply(first, awaiting="hello")

		raw = socket.create_connection((bridge.host, bridge.port), timeout=5.0)
		try:
			with pytest.raises((ssl.SSLError, OSError)):
				_client_context().wrap_socket(raw)
		finally:
			raw.close()
		wait_until(lambda: bridge.failures != [], awaiting="the second caller to be reported")
		assert bridge.failures == [("127.0.0.1", FailedAttempt.IN_USE)]

		first.write(request(2, "echo", payload="still mine"))
		assert read_reply(first, awaiting="echo (id 2)")["result"]["payload"] == "still mine"
		first.write(request(3, "bye"))
		read_reply(first, awaiting="bye")
	finally:
		first.close()
	assert len(bridge.factories) == 1
	assert bridge.blocked == []


def test_five_wrong_passwords_block_the_address_even_from_the_right_password(bridge: Bridge) -> None:
	for _ in range(5):
		_, agent, answer = _authenticate(bridge, "hunter2")
		agent.close()
		assert answer["reason"] == "wrong-password"
	wait_until(lambda: bridge.blocked != [], awaiting="the address to be blocked")
	assert bridge.blocked == ["127.0.0.1"]

	_, agent, answer = _authenticate(bridge)
	try:
		assert answer["reason"] == "locked-out"
		assert "unblock" in answer["message"]
	finally:
		agent.close()
	# The bridge answers before it reports, so a report or a block can trail the answer the test has
	# already read.
	wait_until(lambda: len(bridge.failures) == 6, awaiting="the locked-out attempt to be reported")
	kinds = [kind for _, kind in bridge.failures]
	assert kinds == [FailedAttempt.WRONG_PASSWORD] * 5 + [FailedAttempt.LOCKED_OUT]


def test_a_caller_that_never_authenticates_is_dropped_and_others_are_still_served(tmp_path: Path) -> None:
	bridge = _start(tmp_path, deadline=1.0)
	try:
		_, silent = _dial(bridge)
		started = time.monotonic()
		_assert_hung_up(silent)
		assert time.monotonic() - started < 3.0
		silent.close()
		wait_until(lambda: bridge.failures != [], awaiting="the silent caller to be reported")
		assert bridge.failures == [("127.0.0.1", FailedAttempt.FAILED)]

		_, agent, answer = _authenticate(bridge)
		try:
			assert answer == {"type": "authenticated"}
		finally:
			agent.close()
	finally:
		bridge.server.stop()


def test_an_abruptly_reset_client_does_not_kill_the_server(bridge: Bridge) -> None:
	tls, agent, _ = _authenticate(bridge)
	agent.write(request(1, "hello", mode="silent", protocolVersion=p.PROTOCOL_VERSION))
	read_reply(agent, awaiting="hello")
	tls.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
	tls.close()

	wait_until(
		lambda: bridge.server.status.state is ServerState.LISTENING,
		awaiting="the server to accept again",
		timeout=5.0,
	)
	assert bridge.factories[0].speech_source.stopped == 1

	_, again, answer = _authenticate(bridge)
	try:
		assert answer == {"type": "authenticated"}
	finally:
		again.close()


def test_stop_ends_an_idle_server_promptly(bridge: Bridge) -> None:
	started = time.monotonic()
	bridge.server.stop()
	assert time.monotonic() - started < 2.0
	assert bridge.server.status.state is ServerState.STOPPED
