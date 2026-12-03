# Live-NVDA end-to-end scenario: drive the real bridge over its named pipe, or over TLS.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# Dials DEFAULT_PIPE_NAME, or TLS when the NVDA_MCP_LIVE_ variables below say so; skips when nothing listens.

from __future__ import annotations

import os
import socket
import ssl
import sys
import time
from dataclasses import dataclass
from typing import Any

import pytest

#: Drives a real NVDA on this machine; excluded from the default run.
pytestmark = pytest.mark.live_nvda

from nvdaMcpBridge import protocol as p
from nvdaMcpBridge.adapters.json_lines_channel import JsonLinesChannel
from nvdaMcpBridge.adapters.socket_transport import SocketTransport
from nvdaMcpBridge.domain.controllers.commands.registry import NVDA_CAPABILITIES
from nvdaMcpBridge.domain.entities.key_pin import KeyPin
from nvdaMcpBridge.domain.ports.message_channel import ChannelClosed, Timeout

#: host:port of a bridge in TLS mode; dialled instead of the pipe only when the password is set too.
TLS_ENV = "NVDA_MCP_LIVE_TLS"
PASSWORD_ENV = "NVDA_MCP_LIVE_PASSWORD"
#: Optional; when set, the key the bridge presents must match it.
PIN_ENV = "NVDA_MCP_LIVE_PIN"

#: Seconds a TLS dial keeps retrying a bridge that hangs up before the handshake.
IN_USE_PATIENCE = 3.0

#: Speaks in essentially any focus context, so capture does not depend on the open window.
SPEAKING_GESTURE = "NVDA+t"


@dataclass(frozen=True)
class _TlsTarget:
	address: str
	host: str
	port: int
	password: str
	pin: KeyPin | None


def _tls_target() -> _TlsTarget | None:
	"""None means the named pipe."""
	address = os.environ.get(TLS_ENV, "")
	password = os.environ.get(PASSWORD_ENV, "")
	if not address and not password:
		return None
	if not address or not password:
		pytest.fail(f"set both {TLS_ENV} and {PASSWORD_ENV} to dial TLS, or neither to dial the named pipe")
	host, separator, port = address.rpartition(":")
	if not separator or not host or not port.isdigit():
		pytest.fail(f"{TLS_ENV} must be host:port, got {address!r}")
	pin_text = os.environ.get(PIN_ENV, "")
	try:
		pin = KeyPin(pin_text) if pin_text else None
	except ValueError as bad:
		pytest.fail(f"{PIN_ENV}: {bad}")
	return _TlsTarget(address, host.strip("[]"), int(port), password, pin)


def _read(channel: JsonLinesChannel, *, awaiting: str, timeout: float) -> dict[str, Any]:
	deadline = time.monotonic() + timeout
	while time.monotonic() < deadline:
		try:
			message = channel.read_message()
		except ChannelClosed:
			raise AssertionError(f"the bridge hung up while awaiting {awaiting}") from None
		if not isinstance(message, Timeout):
			return message
	raise AssertionError(f"no {awaiting} within {timeout}s")


def _open_pipe() -> JsonLinesChannel:
	if sys.platform != "win32":
		pytest.skip(
			f"the named pipe is Win32 only; set {TLS_ENV} and {PASSWORD_ENV} to dial a bridge over TLS"
		)
	# Imported here: the module body calls ctypes.WinDLL, and the TLS half must import anywhere.
	from nvdaMcpBridge.adapters import named_pipe_transport

	try:
		transport = named_pipe_transport.dial(p.DEFAULT_PIPE_NAME, timeout=1.0)
	except (OSError, TimeoutError):
		pytest.skip(
			f"no instance of pipe {p.DEFAULT_PIPE_NAME!r} -- start NVDA with the nvdaMcpBridge addon "
			"installed and its bridge started in named pipe mode"
		)
	return JsonLinesChannel(transport)


def _client_context() -> ssl.SSLContext:
	context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
	context.minimum_version = ssl.TLSVersion.TLSv1_3
	# The pin is the only check, made after the handshake, as the server makes it.
	context.check_hostname = False
	context.verify_mode = ssl.CERT_NONE
	return context


def _spki(tls: ssl.SSLSocket) -> bytes:
	from cryptography import x509
	from cryptography.hazmat.primitives import serialization

	der = tls.getpeercert(binary_form=True)
	assert der is not None
	return (
		x509.load_der_x509_certificate(der)
		.public_key()
		.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
	)


def _handshake(target: _TlsTarget) -> ssl.SSLSocket:
	"""Retries a hang-up before TLS: the bridge hangs up while a session, the last test's included, ends."""
	deadline = time.monotonic() + IN_USE_PATIENCE
	while True:
		try:
			raw = socket.create_connection((target.host, target.port), timeout=5.0)
		except OSError:
			pytest.skip(
				f"nothing listens on {target.address} -- start the bridge in TLS mode on that address"
			)
		try:
			return _client_context().wrap_socket(raw)
		except OSError as closed:
			raw.close()
			if time.monotonic() >= deadline:
				raise AssertionError(
					f"the bridge at {target.address} kept hanging up before TLS for {IN_USE_PATIENCE}s, "
					f"most likely because another session is using it: {closed}"
				) from closed
		time.sleep(0.2)


def _open_tls(target: _TlsTarget) -> JsonLinesChannel:
	tls = _handshake(target)
	if target.pin is not None and not target.pin.matches(_spki(tls)):
		tls.close()
		raise AssertionError(f"the bridge at {target.address} does not hold the key {target.pin}")
	channel = JsonLinesChannel(SocketTransport(tls, peer=target.address))
	channel.write(p.AuthenticateRequest(type=p.PreambleType.AUTHENTICATE, password=target.password))
	answer = _read(channel, awaiting="the answer to authenticate", timeout=10.0)
	if answer.get("type") != p.PreambleType.AUTHENTICATED:
		channel.close()
		raise AssertionError(f"the bridge at {target.address} did not accept the password: {answer}")
	return channel


def _open() -> JsonLinesChannel:
	target = _tls_target()
	return _open_pipe() if target is None else _open_tls(target)


@pytest.fixture(scope="module", autouse=True)
def require_live_bridge() -> None:
	"""Module scope, so a wrong password costs one attempt for the module; five block the address."""
	_open().close()


class Agent:
	def __init__(self, channel: JsonLinesChannel) -> None:
		self._channel = channel
		self._id = 0

	def call(self, cmd: str, *, reply_timeout: float = 10.0, **params: Any) -> dict[str, Any]:
		self._id += 1
		self._channel.write(p.Request(id=self._id, cmd=cmd, params=dict(params)))
		message = _read(self._channel, awaiting=f"reply to {cmd}", timeout=reply_timeout)
		if message.get("error") is not None:
			raise AssertionError(f"{cmd} failed: {message['error']}")
		return message

	def result(self, cmd: str, **params: Any) -> dict[str, Any]:
		return self.call(cmd, **params)["result"]

	def close(self) -> None:
		self._channel.close()


def _dial() -> Agent:
	return Agent(_open())


def _hello(agent: Agent, mode: str) -> dict[str, Any]:
	return agent.result("hello", mode=mode, protocolVersion=p.PROTOCOL_VERSION)


def _spoken(speech: dict[str, Any]) -> str:
	return "\n".join(entry["text"] for entry in speech["entries"])


def test_hello_reports_real_nvda_and_served_capabilities() -> None:
	agent = _dial()
	try:
		hello = _hello(agent, "silent")
		assert hello["reader"]["name"] == "nvda"
		assert hello["reader"]["version"], "reader.version should match About NVDA"
		assert hello["capabilities"] == [c.value for c in NVDA_CAPABILITIES]
		assert hello["mode"] == "silent"
		assert hello["synth"], "hello should report NVDA's real synth"
		agent.result("bye")
	finally:
		agent.close()


def test_silent_session_captures_a_gesture_and_finishes() -> None:
	agent = _dial()
	try:
		_hello(agent, "silent")
		start = agent.result("getNextSpeechIndex")["index"]
		pressed = agent.result("pressGesture", gestures=[SPEAKING_GESTURE])
		assert [press["gesture"] for press in pressed["pressed"]] == [SPEAKING_GESTURE]
		assert pressed["speechTo"] >= pressed["speechFrom"] >= start
		# Silent-mode finish is the buffer's one-second elapsed heuristic; give it the window.
		assert agent.result("waitForSpeechToFinish", timeout=3.0)["finished"] is True
		speech = agent.result("getSpeech", sinceIndex=start)
		assert _spoken(speech).strip(), "the gesture should have been captured as speech"
		assert speech["toIndex"] > speech["fromIndex"]
		assert all(entry["logPosition"] >= 0 for entry in speech["entries"])
		agent.result("bye")
	finally:
		agent.close()


def test_the_synth_stays_the_real_one_across_sessions() -> None:
	first = _dial()
	try:
		real_synth = _hello(first, "silent")["synth"]
		first.result("bye")
	finally:
		first.close()

	second = _dial()
	try:
		assert _hello(second, "silent")["synth"] == real_synth
		assert real_synth  # a real synth name, never empty
		second.result("bye")
	finally:
		second.close()


def test_announce_is_acked_in_silent_mode() -> None:
	agent = _dial()
	try:
		_hello(agent, "silent")
		assert agent.result("announce", text="nvda mcp bridge announce test") == {"ok": True}
		agent.result("bye")
	finally:
		agent.close()


def test_live_session_captures_without_swapping() -> None:
	agent = _dial()
	try:
		hello = _hello(agent, "live")
		assert hello["mode"] == "live"
		start = agent.result("getNextSpeechIndex")["index"]
		agent.result("pressGesture", gestures=[SPEAKING_GESTURE])
		agent.result("waitForSpeechToFinish", timeout=3.0)
		assert _spoken(agent.result("getSpeech", sinceIndex=start)).strip()
		agent.result("bye")
	finally:
		agent.close()


def test_two_sequential_sessions_on_one_server() -> None:
	synths: list[str] = []
	for _ in range(2):
		agent = _dial()
		try:
			synths.append(_hello(agent, "silent")["synth"])
			agent.result("bye")
		finally:
			agent.close()
	assert synths[0] == synths[1]
	assert synths[0]  # a real synth name, stable across sessions
