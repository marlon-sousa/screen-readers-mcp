# Unit tests for adapters/tls_listener.py: binding, the arrival, the handshake and its deadline, on loopback.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import socket
import ssl
import threading
import time
from collections.abc import Iterator

import pytest
from nvdaMcpBridge.adapters.file_tls_identity import FileTlsIdentity
from nvdaMcpBridge.adapters.ports.arrivals import Arrival
from nvdaMcpBridge.adapters.ports.listener import ListenerClosed
from nvdaMcpBridge.adapters.ports.tls_identity import TlsIdentityFiles
from nvdaMcpBridge.adapters.tls_listener import TlsListener


@pytest.fixture(scope="module")
def identity(tmp_path_factory: pytest.TempPathFactory) -> TlsIdentityFiles:
	return FileTlsIdentity(str(tmp_path_factory.mktemp("tls"))).load_or_create()


@pytest.fixture
def listener(identity: TlsIdentityFiles) -> Iterator[TlsListener]:
	listener = TlsListener("127.0.0.1", 0, identity, handshake_timeout=0.5, accept_timeout=0.1)
	listener.open()
	yield listener
	listener.close()


def _address(listener: TlsListener) -> tuple[str, int]:
	host, port = listener.endpoint.rsplit(":", 1)
	return host, int(port)


def _client(maximum: ssl.TLSVersion = ssl.TLSVersion.TLSv1_3) -> ssl.SSLContext:
	context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
	context.check_hostname = False
	context.verify_mode = ssl.CERT_NONE
	context.maximum_version = maximum
	return context


def _accept(listener: TlsListener) -> Arrival:
	deadline = time.monotonic() + 5.0
	while True:
		try:
			return listener.accept()
		except TimeoutError:
			if time.monotonic() >= deadline:
				raise


def _accept_in_background(listener: TlsListener) -> tuple[threading.Thread, list[object]]:
	"""Accepts one arrival and completes its handshake, recording the transport or the error."""
	outcome: list[object] = []

	def run() -> None:
		try:
			outcome.append(_accept(listener).handshake())
		except BaseException as error:
			outcome.append(error)

	thread = threading.Thread(target=run, daemon=True)
	thread.start()
	return thread, outcome


def test_binding_port_zero_reports_the_port_chosen(listener: TlsListener) -> None:
	host, port = _address(listener)
	assert host == "127.0.0.1"
	assert port > 0


def test_an_idle_accept_times_out(listener: TlsListener) -> None:
	with pytest.raises(TimeoutError):
		listener.accept()


def test_a_tls_13_client_is_handed_over_with_its_address(listener: TlsListener) -> None:
	thread, outcome = _accept_in_background(listener)
	raw = socket.create_connection(_address(listener), timeout=5.0)
	with _client().wrap_socket(raw) as client:
		thread.join(timeout=5.0)
		[transport] = outcome
		assert not isinstance(transport, BaseException)
		assert client.version() == "TLSv1.3"
		client.sendall(b"ping\n")
		received = b""
		deadline = time.monotonic() + 5.0
		while not received and time.monotonic() < deadline:
			try:
				received = transport.recv()  # type: ignore[attr-defined]
			except TimeoutError:
				continue
		assert received == b"ping\n"
		assert transport.peer == "127.0.0.1"  # type: ignore[attr-defined]
		transport.close()  # type: ignore[attr-defined]


def test_a_tls_12_client_is_refused(listener: TlsListener) -> None:
	thread, outcome = _accept_in_background(listener)
	raw = socket.create_connection(_address(listener), timeout=5.0)
	with pytest.raises((ssl.SSLError, OSError)):
		_client(ssl.TLSVersion.TLSv1_2).wrap_socket(raw)
	thread.join(timeout=5.0)
	assert isinstance(outcome[0], TimeoutError)


def test_a_caller_that_never_handshakes_is_dropped_by_the_deadline(listener: TlsListener) -> None:
	thread, outcome = _accept_in_background(listener)
	silent = socket.create_connection(_address(listener), timeout=5.0)
	try:
		started = time.monotonic()
		thread.join(timeout=5.0)
		assert isinstance(outcome[0], TimeoutError)
		assert time.monotonic() - started < 2.0
		silent.settimeout(2.0)
		assert silent.recv(1) == b""
	finally:
		silent.close()


def test_a_caller_that_trickles_bytes_is_still_dropped_by_the_deadline(listener: TlsListener) -> None:
	thread, outcome = _accept_in_background(listener)
	slow = socket.create_connection(_address(listener), timeout=5.0)
	try:
		started = time.monotonic()
		for byte in b"\x16\x03\x01\x00":
			if not thread.is_alive():
				break
			try:
				slow.sendall(bytes([byte]))
			except OSError:
				break
			time.sleep(0.2)
		thread.join(timeout=5.0)
		assert isinstance(outcome[0], TimeoutError)
		assert time.monotonic() - started < 2.0
	finally:
		slow.close()


def test_an_arrival_knows_its_peer_before_any_handshake(listener: TlsListener) -> None:
	client = socket.create_connection(_address(listener), timeout=5.0)
	try:
		arrival = _accept(listener)
		assert arrival.peer == "127.0.0.1"
		arrival.close()
	finally:
		client.close()


def test_an_arrival_closed_untouched_hangs_up_before_tls(listener: TlsListener) -> None:
	raw = socket.create_connection(_address(listener), timeout=5.0)
	try:
		_accept(listener).close()
		with pytest.raises((ssl.SSLError, OSError)):
			_client().wrap_socket(raw)
	finally:
		raw.close()


def test_accept_after_close_reports_closed(identity: TlsIdentityFiles) -> None:
	listener = TlsListener("127.0.0.1", 0, identity)
	listener.open()
	listener.close()
	with pytest.raises(ListenerClosed):
		listener.accept()


def test_a_port_in_use_fails_to_open(listener: TlsListener, identity: TlsIdentityFiles) -> None:
	_, port = _address(listener)
	rival = TlsListener("127.0.0.1", port, identity)
	with pytest.raises(OSError):
		rival.open()
