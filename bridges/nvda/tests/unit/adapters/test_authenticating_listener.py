# Unit tests for adapters/authenticating_listener.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import pytest
from fakes.arrivals import FakeArrival, FakeArrivals
from fakes.bridge_config import FakeBridgeConfig
from fakes.clock import FakeClock
from fakes.password_hasher import FakePasswordHasher
from fakes.script import TIMEOUT_EVENT
from fakes.transport import FakeTransport
from nvdaMcpBridge.adapters.authenticating_listener import AuthenticatingListener
from nvdaMcpBridge.adapters.ports.listener import ListenerClosed
from nvdaMcpBridge.adapters.ports.transport import Transport
from nvdaMcpBridge.domain.entities.auth_lockout import AuthLockout
from nvdaMcpBridge.domain.entities.failed_attempt import FailedAttempt

PASSWORD = "correct horse battery staple"
ADDRESS = "192.168.1.20"


def _authenticate(password: str = PASSWORD) -> bytes:
	return (json.dumps({"type": "authenticate", "password": password}) + "\n").encode("utf-8")


@dataclass
class Door:
	"""An AuthenticatingListener over fakes, with everything a test wants to look at afterwards."""

	clock: FakeClock
	inner: FakeArrivals = field(default_factory=FakeArrivals)
	hasher: FakePasswordHasher = field(default_factory=FakePasswordHasher)
	config: FakeBridgeConfig = field(default_factory=FakeBridgeConfig)
	in_use: bool = False
	failures: list[tuple[str, FailedAttempt]] = field(default_factory=list[tuple[str, FailedAttempt]])
	lockouts: list[tuple[str, float]] = field(default_factory=list[tuple[str, float]])
	listener: AuthenticatingListener = field(init=False)

	def __post_init__(self) -> None:
		self.config.set_password_hash(self.hasher.hash(PASSWORD))
		self.listener = self.build(self.config)

	def build(self, config: FakeBridgeConfig) -> AuthenticatingListener:
		return AuthenticatingListener(
			self.inner,
			self.clock,
			config,
			self.hasher,
			AuthLockout(self.clock),
			lambda: self.in_use,
			lambda address, kind: self.failures.append((address, kind)),
			lambda address, seconds: self.lockouts.append((address, seconds)),
		)

	def connect(self, *events: Any, peer: str = ADDRESS) -> FakeTransport:
		transport = FakeTransport(list(events), clock=self.clock, timeout_advance=1.0, peer=peer)
		self.inner.arrive(FakeArrival(transport, peer))
		return transport

	def arrive(self, *, handshakes: bool = True, peer: str = ADDRESS) -> FakeArrival:
		arrival = FakeArrival(FakeTransport(peer=peer) if handshakes else None, peer)
		self.inner.arrive(arrival)
		return arrival

	def kinds(self) -> list[FailedAttempt]:
		return [kind for _, kind in self.failures]

	def accept(self) -> Transport:
		return self.listener.accept()

	def refused(self) -> None:
		with pytest.raises(TimeoutError):
			self.listener.accept()


@pytest.fixture
def door(clock: FakeClock) -> Door:
	return Door(clock)


def test_the_right_password_is_answered_authenticated_and_handed_over(door: Door) -> None:
	transport = door.connect(_authenticate())
	assert door.accept() is transport
	assert transport.responses() == [{"type": "authenticated"}]
	assert transport.closed is False


def test_a_wrong_password_is_refused_and_closed(door: Door) -> None:
	transport = door.connect(_authenticate("hunter2"))
	door.refused()
	assert transport.responses() == [
		{"type": "refused", "reason": "wrong-password", "message": "The password is wrong."}
	]
	assert transport.closed is True
	assert door.failures == [(ADDRESS, FailedAttempt.WRONG_PASSWORD)]


def test_an_accepted_password_reports_nothing(door: Door) -> None:
	door.connect(_authenticate())
	door.accept()
	assert door.failures == []


def test_with_no_stored_hash_every_password_is_wrong(door: Door) -> None:
	door.config = FakeBridgeConfig()
	door.listener = door.build(door.config)
	transport = door.connect(_authenticate())
	door.refused()
	assert transport.responses()[0]["reason"] == "wrong-password"


def test_the_hash_is_read_per_connection_so_a_new_password_applies_to_the_next(door: Door) -> None:
	door.config.set_password_hash(door.hasher.hash("a new password"))
	old = door.connect(_authenticate())
	door.refused()
	assert old.responses()[0]["reason"] == "wrong-password"
	new = door.connect(_authenticate("a new password"))
	assert door.accept() is new


def test_an_arrival_while_the_bridge_is_in_use_is_closed_before_its_handshake(door: Door) -> None:
	door.in_use = True
	arrival = door.arrive()
	door.refused()
	assert arrival.closed is True
	assert arrival.handshakes == 0
	assert door.failures == [(ADDRESS, FailedAttempt.IN_USE)]


def test_an_arrival_while_in_use_never_counts_towards_a_lockout(door: Door) -> None:
	door.in_use = True
	for _ in range(6):
		door.arrive()
		door.refused()
	door.in_use = False
	transport = door.connect(_authenticate())
	assert door.accept() is transport
	assert door.lockouts == []


def test_a_failed_handshake_is_reported_as_failed(door: Door) -> None:
	arrival = door.arrive(handshakes=False)
	door.refused()
	assert arrival.closed is True
	assert door.failures == [(ADDRESS, FailedAttempt.FAILED)]


def test_five_wrong_passwords_lock_the_address_out_and_say_so_once_with_its_length(door: Door) -> None:
	for _ in range(5):
		door.connect(_authenticate("hunter2"))
		door.refused()
	assert door.lockouts == [(ADDRESS, 60.0)]

	transport = door.connect(_authenticate())
	door.refused()
	[refusal] = transport.responses()
	assert refusal["reason"] == "locked-out"
	assert "60 seconds" in refusal["message"]
	assert door.lockouts == [(ADDRESS, 60.0)]
	assert door.kinds() == [FailedAttempt.WRONG_PASSWORD] * 5 + [FailedAttempt.LOCKED_OUT]


def test_a_report_that_raises_does_not_escape_accept(door: Door) -> None:
	def explode(address: str, kind: FailedAttempt) -> None:
		raise RuntimeError("a broken announcement")

	door.listener = AuthenticatingListener(
		door.inner,
		door.clock,
		door.config,
		door.hasher,
		AuthLockout(door.clock),
		lambda: False,
		explode,
		lambda address, seconds: None,
	)
	door.connect(_authenticate("hunter2"))
	door.refused()


def test_a_locked_out_address_is_not_even_checked(door: Door) -> None:
	for _ in range(5):
		door.connect(_authenticate("hunter2"))
		door.refused()
	checked = len(door.hasher.verified)
	door.connect(_authenticate())
	door.refused()
	assert len(door.hasher.verified) == checked


def test_the_lockout_message_says_when_to_try_again(door: Door) -> None:
	for _ in range(5):
		door.connect(_authenticate("hunter2"))
		door.refused()
	door.clock.advance(50.5)
	transport = door.connect(_authenticate())
	door.refused()
	assert "try again in 10 seconds" in transport.responses()[0]["message"]


def test_the_lockout_ends_and_the_right_password_then_succeeds(door: Door) -> None:
	for _ in range(5):
		door.connect(_authenticate("hunter2"))
		door.refused()
	door.clock.advance(60.0)
	transport = door.connect(_authenticate())
	assert door.accept() is transport


def test_another_address_is_unaffected_by_a_lockout(door: Door) -> None:
	for _ in range(5):
		door.connect(_authenticate("hunter2"))
		door.refused()
	transport = door.connect(_authenticate(), peer="192.168.1.21")
	assert door.accept() is transport


def test_a_caller_silent_past_the_deadline_is_closed_without_an_answer(door: Door) -> None:
	transport = door.connect(*([TIMEOUT_EVENT] * 11), _authenticate())
	door.refused()
	assert transport.responses() == []
	assert transport.closed is True
	assert door.failures == [(ADDRESS, FailedAttempt.FAILED)]


def test_a_line_arriving_in_pieces_within_the_deadline_is_read(door: Door) -> None:
	line = _authenticate()
	transport = door.connect(line[:5], TIMEOUT_EVENT, line[5:12], TIMEOUT_EVENT, line[12:])
	assert door.accept() is transport


def test_a_caller_that_hangs_up_is_dropped_without_an_answer(door: Door) -> None:
	transport = door.connect(b'{"type": "authen')
	door.refused()
	assert transport.responses() == []
	assert transport.closed is True


@pytest.mark.parametrize(
	"line",
	[
		b"not json\n",
		b'{"type": "hello", "password": "x"}\n',
		b'{"type": "authenticate"}\n',
		b'{"type": "authenticate", "password": 7}\n',
		b"\xff\xfe\n",
	],
)
def test_a_malformed_first_line_is_dropped_and_counts_as_a_failure(door: Door, line: bytes) -> None:
	for _ in range(5):
		transport = door.connect(line)
		door.refused()
		assert transport.responses() == []
	assert door.lockouts == [(ADDRESS, 60.0)]
	assert door.kinds() == [FailedAttempt.FAILED] * 5


def test_an_endless_first_line_is_dropped(door: Door) -> None:
	transport = door.connect(*([b"x" * 4096] * 20))
	door.refused()
	assert transport.responses() == []
	assert transport.closed is True


def test_bytes_behind_the_authenticate_line_reach_the_session(door: Door) -> None:
	transport = door.connect(_authenticate() + b'{"id":1,"cmd":"hello"}\n')
	handed = door.accept()
	assert handed is not transport
	assert handed.peer == ADDRESS
	assert handed.recv() == b'{"id":1,"cmd":"hello"}\n'
	assert handed.recv() == b""


def test_an_idle_inner_listener_polls_through_and_reports_nothing(door: Door) -> None:
	with pytest.raises(TimeoutError):
		door.accept()
	assert door.failures == []


def test_close_closes_the_inner_listener(door: Door) -> None:
	door.listener.close()
	assert door.inner.closes == 1
	with pytest.raises(ListenerClosed):
		door.accept()


def test_open_and_endpoint_are_the_inner_listener_s(door: Door) -> None:
	door.listener.open()
	assert door.inner.opened is True
	assert door.listener.endpoint == door.inner.endpoint
