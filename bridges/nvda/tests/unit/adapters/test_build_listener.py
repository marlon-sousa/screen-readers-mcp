# Unit tests for adapters/build_listener.py.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import sys

import pytest
from fakes.blocked_address_store import FakeBlockedAddressStore
from fakes.bridge_config import FakeBridgeConfig
from fakes.clock import FakeClock
from fakes.local_addresses import FakeLocalAddresses
from fakes.log import FakeLog
from fakes.password_hasher import FakePasswordHasher
from fakes.tls_identity import FakeTlsIdentity
from nvdaMcpBridge.adapters.authenticating_listener import AuthenticatingListener
from nvdaMcpBridge.adapters.build_listener import ListenerRefused, TlsCollaborators, build_listener
from nvdaMcpBridge.domain.controllers.address_blocks import AddressBlocks
from nvdaMcpBridge.domain.entities.connection_mode import ConnectionMode


def _tls(clock: FakeClock, *, hasher: FakePasswordHasher | None = None) -> TlsCollaborators:
	return TlsCollaborators(
		hasher=hasher or FakePasswordHasher(),
		identity=FakeTlsIdentity(),
		local_addresses=FakeLocalAddresses(),
		clock=clock,
		blocks=AddressBlocks(clock, FakeBlockedAddressStore(), FakeLog()),
		in_use=lambda: False,
		on_failed_attempt=lambda address, kind: None,
		on_block=lambda address: None,
	)


def _ready_config() -> FakeBridgeConfig:
	return FakeBridgeConfig(tls_address="192.168.1.20", tls_port=8765, password_hash="$fake$x")


def test_tls_builds_the_authenticating_listener_on_the_configured_address(clock: FakeClock) -> None:
	tls = _tls(clock)
	listener = build_listener(ConnectionMode.TLS, _ready_config(), tls)
	assert isinstance(listener, AuthenticatingListener)
	assert listener.endpoint == "192.168.1.20:8765"


def test_tls_creates_the_identity_when_it_first_starts(clock: FakeClock) -> None:
	tls = _tls(clock)
	identity = tls.identity
	assert isinstance(identity, FakeTlsIdentity)
	build_listener(ConnectionMode.TLS, _ready_config(), tls)
	assert identity.loads == 1


def test_tls_with_nothing_configured_is_refused_naming_all_three(clock: FakeClock) -> None:
	with pytest.raises(ListenerRefused) as refused:
		build_listener(ConnectionMode.TLS, FakeBridgeConfig(), _tls(clock))
	message = str(refused.value)
	assert "enter a bind address" in message
	assert "enter a port" in message
	assert "set a password" in message


def test_tls_never_falls_back_to_a_default_port(clock: FakeClock) -> None:
	config = FakeBridgeConfig(tls_address="127.0.0.1", password_hash="$fake$x")
	with pytest.raises(ListenerRefused, match="enter a port"):
		build_listener(ConnectionMode.TLS, config, _tls(clock))


def test_tls_on_an_address_this_machine_lacks_is_refused(clock: FakeClock) -> None:
	config = FakeBridgeConfig(tls_address="10.9.9.9", tls_port=8765, password_hash="$fake$x")
	with pytest.raises(ListenerRefused, match=r"this machine has no address 10\.9\.9\.9"):
		build_listener(ConnectionMode.TLS, config, _tls(clock))


def test_tls_is_refused_when_passwords_cannot_be_verified(clock: FakeClock) -> None:
	tls = _tls(clock, hasher=FakePasswordHasher(available=False))
	with pytest.raises(ListenerRefused, match="cannot verify passwords"):
		build_listener(ConnectionMode.TLS, _ready_config(), tls)


def test_a_refused_tls_listener_creates_no_identity(clock: FakeClock) -> None:
	tls = _tls(clock)
	identity = tls.identity
	assert isinstance(identity, FakeTlsIdentity)
	with pytest.raises(ListenerRefused):
		build_listener(ConnectionMode.TLS, FakeBridgeConfig(), tls)
	assert identity.loads == 0


@pytest.mark.skipif(sys.platform != "win32", reason="the named pipe is a Win32 facility")
def test_named_pipe_needs_none_of_the_tls_settings(clock: FakeClock) -> None:
	listener = build_listener(ConnectionMode.NAMED_PIPE, FakeBridgeConfig(), _tls(clock))
	assert listener.endpoint == r"\\.\pipe\nvdaMcpBridge"
