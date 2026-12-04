# Unit tests for adapters/bridge_server.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from fakes.clock import FakeClock
from fakes.event_bus import FakeEventBus
from fakes.listener import FakeListener
from fakes.transport import FakeTransport
from nvdaMcpBridge.adapters.bridge_server import BridgeServer, ServerState, ServerStatus
from nvdaMcpBridge.adapters.ports.transport import LOCAL_PEER, Transport
from nvdaMcpBridge.adapters.real_clock import RealClock
from nvdaMcpBridge.domain.controllers.session import Session
from nvdaMcpBridge.domain.controllers.teardown_reason import TeardownReason
from nvdaMcpBridge.domain.entities.bridge_events import BridgeEvent, BridgeEventType
from nvdaMcpBridge.domain.entities.failed_attempt import FailedAttempt
from support.session import FakeSession


class RecordingFactory:
	def __init__(self) -> None:
		self.sessions: list[FakeSession] = []

	def __call__(self, transport: Transport) -> Session:
		session = FakeSession(transport)
		self.sessions.append(session)
		return session


def _wait_until(predicate: Callable[[], bool], timeout: float = 2.0) -> None:
	deadline = time.monotonic() + timeout
	while time.monotonic() < deadline:
		if predicate():
			return
		time.sleep(0.005)
	raise AssertionError("condition not met within timeout")


def _in_state(server: BridgeServer, state: ServerState) -> Callable[[], bool]:
	return lambda: server.status.state is state


def test_start_reports_listening_with_the_endpoint() -> None:
	listener = FakeListener(endpoint="127.0.0.1:8765")
	server = BridgeServer(listener, RecordingFactory(), clock=RealClock())
	assert server.status == ServerStatus(ServerState.STOPPED, None)

	server.start()
	try:
		assert listener.opened is True
		assert server.status == ServerStatus(ServerState.LISTENING, "127.0.0.1:8765")
	finally:
		server.stop()
	assert server.status == ServerStatus(ServerState.STOPPED, None)


def test_start_twice_is_a_no_op() -> None:
	listener = FakeListener()
	server = BridgeServer(listener, RecordingFactory(), clock=RealClock())
	server.start()
	try:
		server.start()  # already running: must not open again or spawn a rival thread
		assert server.status.state is ServerState.LISTENING
	finally:
		server.stop()


def test_accepted_connection_is_active_and_gets_the_transport() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		transport = FakeTransport()
		listener.connect(transport)
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))

		assert len(factory.sessions) == 1
		assert factory.sessions[0].transport is transport

		factory.sessions[0].finish()  # a natural bye/EOF end
		_wait_until(_in_state(server, ServerState.LISTENING))
	finally:
		server.stop()


def test_a_second_connection_starts_a_second_session() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		first = FakeTransport()
		listener.connect(first)
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))

		second = FakeTransport()
		listener.connect(second)
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		factory.sessions[1].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))

		assert [s.transport for s in factory.sessions] == [first, second]
	finally:
		server.stop()


def test_stop_while_listening_joins_promptly() -> None:
	listener = FakeListener()
	server = BridgeServer(listener, RecordingFactory(), clock=RealClock())
	server.start()

	started = time.monotonic()
	server.stop()
	assert time.monotonic() - started < 1.0
	assert server.status == ServerStatus(ServerState.STOPPED, None)
	assert listener.closes >= 1


def test_stop_during_an_active_session_tears_it_down() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()

	listener.connect(FakeTransport())
	_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
	session = factory.sessions[0]
	session.started.wait(timeout=2.0)

	server.stop()

	assert session.teardown_reason is TeardownReason.EXTERNAL
	assert session.torn_down == 1  # the session's teardown promise ran
	assert server.status == ServerStatus(ServerState.STOPPED, None)


def test_stop_is_idempotent() -> None:
	listener = FakeListener()
	server = BridgeServer(listener, RecordingFactory(), clock=RealClock())
	server.start()
	server.stop()
	server.stop()  # must not raise or hang
	assert server.status == ServerStatus(ServerState.STOPPED, None)


def test_stop_before_start_is_safe() -> None:
	server = BridgeServer(FakeListener(), RecordingFactory(), clock=RealClock())
	server.stop()  # nothing to stop
	assert server.status == ServerStatus(ServerState.STOPPED, None)


def test_a_listener_fault_stops_the_server() -> None:
	listener = FakeListener()
	server = BridgeServer(listener, RecordingFactory(), clock=RealClock())
	server.start()
	try:
		listener.fail_next_accept(OSError("accept blew up"))
		_wait_until(_in_state(server, ServerState.STOPPED))
		assert server.status == ServerStatus(ServerState.STOPPED, None)
		assert listener.closes >= 1  # the socket was released on the way out
	finally:
		server.stop()


class _BoomSession(Session):
	def __init__(self, transport: Transport) -> None:
		self.transport = transport

	def run(self) -> None:
		raise RuntimeError("session blew up")

	def request_teardown(self, reason: TeardownReason) -> None:
		pass


def test_a_session_fault_does_not_take_the_server_down() -> None:
	listener = FakeListener()
	made: list[_BoomSession] = []

	def factory(transport: Transport) -> Session:
		session = _BoomSession(transport)
		made.append(session)
		return session

	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(lambda: len(made) == 1)
		_wait_until(_in_state(server, ServerState.LISTENING))
		listener.connect(FakeTransport())
		_wait_until(lambda: len(made) == 2)
		_wait_until(_in_state(server, ServerState.LISTENING))
	finally:
		server.stop()


def _last_event(bus: FakeEventBus) -> BridgeEvent | None:
	return bus.events[-1] if bus.events else None


def test_emits_server_status_on_start() -> None:
	bus = FakeEventBus()
	listener = FakeListener(endpoint="127.0.0.1:8765")
	server = BridgeServer(listener, RecordingFactory(), event_bus=bus, clock=RealClock())
	server.start()
	try:
		evt = _last_event(bus)
		assert evt is not None
		assert evt.type is BridgeEventType.SERVER_STATUS
		assert evt.payload.state is ServerState.LISTENING
		assert evt.payload.endpoint == "127.0.0.1:8765"
	finally:
		server.stop()


def test_emits_server_status_on_stop() -> None:
	bus = FakeEventBus()
	server = BridgeServer(FakeListener(), RecordingFactory(), event_bus=bus, clock=RealClock())
	server.start()
	server.stop()
	evt = _last_event(bus)
	assert evt is not None
	assert evt.type is BridgeEventType.SERVER_STATUS
	assert evt.payload.state is ServerState.STOPPED


def test_emits_server_status_when_client_connects() -> None:
	bus = FakeEventBus()
	listener = FakeListener()
	server = BridgeServer(listener, RecordingFactory(), event_bus=bus, clock=RealClock())
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(lambda: any(e.payload.state is ServerState.SESSION_ACTIVE for e in bus.events))
	finally:
		server.stop()


def test_emits_server_status_when_client_disconnects() -> None:
	bus = FakeEventBus()
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, event_bus=bus, clock=RealClock())
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))
		assert any(e.payload.state is ServerState.LISTENING for e in bus.events)
	finally:
		server.stop()


def test_start_with_new_listener_switches_transport() -> None:
	bus = FakeEventBus()
	pipe_listener = FakeListener(endpoint="pipe")
	server = BridgeServer(pipe_listener, RecordingFactory(), event_bus=bus, clock=RealClock())
	server.start()
	try:
		assert server.status.endpoint == "pipe"
		assert pipe_listener.opened is True
		server.stop()

		tcp_listener = FakeListener(endpoint="127.0.0.1:8765")
		server.start(tcp_listener)
		assert server.status.endpoint == "127.0.0.1:8765"
		assert tcp_listener.opened is True
		assert pipe_listener.closes >= 1  # old listener was closed
	finally:
		server.stop()


def test_the_session_s_peer_and_start_are_in_the_status() -> None:
	clock = FakeClock(start=1_796_292_000.0)
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=clock)
	server.start()
	try:
		listener.connect(FakeTransport(peer="192.168.1.20"))
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		assert server.status.peer == "192.168.1.20"
		assert server.status.since == 1_796_292_000.0
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))
		assert server.status.peer is None
		assert server.status.since is None
	finally:
		server.stop()


def test_in_use_is_true_only_while_a_session_holds_the_bridge() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		assert server.in_use() is False
		listener.connect(FakeTransport(peer=LOCAL_PEER))
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		assert server.in_use() is True
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))
		assert server.in_use() is False
	finally:
		server.stop()


def test_a_second_caller_is_closed_unread_and_reported_in_use() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	reports: list[tuple[str, FailedAttempt]] = []
	server = BridgeServer(
		listener, factory, clock=RealClock(), on_failed_attempt=lambda a, k: reports.append((a, k))
	)
	server.start()
	try:
		first = FakeTransport(peer=LOCAL_PEER)
		listener.connect(first)
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))

		hello = b'{"id":1,"cmd":"hello","params":{"mode":"silent","protocolVersion":1}}\n'
		second = FakeTransport([hello])
		listener.connect(second)
		_wait_until(lambda: second.closed)

		assert second.responses() == []
		assert reports == [(LOCAL_PEER, FailedAttempt.IN_USE)]
		assert len(factory.sessions) == 1
		assert factory.sessions[0].teardown_reason is None
		assert server.status.state is ServerState.SESSION_ACTIVE
	finally:
		server.stop()


def test_a_report_that_raises_does_not_stop_the_accept_loop() -> None:
	def explode(address: str, kind: FailedAttempt) -> None:
		raise RuntimeError("a broken announcement")

	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock(), on_failed_attempt=explode)
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		second = FakeTransport()
		listener.connect(second)
		_wait_until(lambda: second.closed)
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))
		listener.connect(FakeTransport())
		_wait_until(lambda: len(factory.sessions) == 2)
	finally:
		server.stop()


def test_the_accept_loop_keeps_accepting_while_a_session_runs() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		refused = [FakeTransport([b"{}\n"]) for _ in range(3)]
		for transport in refused:
			listener.connect(transport)
		_wait_until(lambda: all(t.closed for t in refused))
		factory.sessions[0].finish()
		_wait_until(_in_state(server, ServerState.LISTENING))

		listener.connect(FakeTransport())
		_wait_until(lambda: len(factory.sessions) == 2)
	finally:
		server.stop()


def test_a_listener_fault_during_a_session_tears_the_session_down() -> None:
	listener = FakeListener()
	factory = RecordingFactory()
	server = BridgeServer(listener, factory, clock=RealClock())
	server.start()
	try:
		listener.connect(FakeTransport())
		_wait_until(_in_state(server, ServerState.SESSION_ACTIVE))
		listener.fail_next_accept(OSError("accept blew up"))
		_wait_until(_in_state(server, ServerState.STOPPED))
		assert factory.sessions[0].teardown_reason is TeardownReason.EXTERNAL
	finally:
		server.stop()


def test_a_server_built_without_a_listener_needs_one_to_start() -> None:
	server = BridgeServer(None, RecordingFactory(), clock=RealClock())
	try:
		server.start()
		raise AssertionError("expected RuntimeError")
	except RuntimeError:
		pass
	listener = FakeListener()
	server.start(listener)
	try:
		assert listener.opened is True
		assert server.status.state is ServerState.LISTENING
	finally:
		server.stop()


class _SlowCallerBus(FakeEventBus):
	"""Holds the caller's emit, while the accept thread runs, until that thread has announced a session."""

	def emit(self, event: BridgeEvent) -> None:
		server_running = any(t.name == "nvdaMcpBridge-accept" for t in threading.enumerate())
		if threading.current_thread() is threading.main_thread() and server_running:
			_wait_until(lambda: any(e.payload.state is ServerState.SESSION_ACTIVE for e in self.events))
		super().emit(event)


def test_listening_is_announced_before_a_waiting_connection_becomes_a_session() -> None:
	bus = _SlowCallerBus()
	listener = FakeListener()
	factory = RecordingFactory()
	listener.connect(FakeTransport())
	server = BridgeServer(listener, factory, event_bus=bus, clock=RealClock())
	server.start()
	try:
		_wait_until(lambda: len(bus.events) >= 2)
		states = [e.payload.state for e in bus.events]
		assert states[:2] == [ServerState.LISTENING, ServerState.SESSION_ACTIVE]
		assert bus.events[0].payload.endpoint == listener.endpoint
	finally:
		server.stop()
