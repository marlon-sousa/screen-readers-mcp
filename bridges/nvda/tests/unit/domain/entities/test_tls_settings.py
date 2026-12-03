# nvdaMcpBridge tests -- unit tests for the TlsSettings entity.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import pytest
from nvdaMcpBridge.domain.entities.tls_settings import TlsProblem, TlsSettings

#: Digits int() accepts and a port field must not.
FULLWIDTH_8765 = "".join(chr(0xFF10 + digit) for digit in (8, 7, 6, 5))

MACHINE = ("127.0.0.1", "::1", "192.168.1.20", "fe80::1%12")


def _settings(
	address: str | None = "192.168.1.20",
	port: str | None = "8765",
	password_hash: str | None = "$argon2id$stored",
	*,
	can_verify: bool = True,
) -> TlsSettings:
	return TlsSettings(
		address=address,
		port=port,
		password_hash=password_hash,
		can_verify=can_verify,
		local_addresses=MACHINE,
	)


def test_all_three_valid_is_ready() -> None:
	settings = _settings()
	assert settings.problems() == []
	assert settings.ready
	assert settings.describe() == "Ready to start"
	assert settings.bind_address == "192.168.1.20"
	assert settings.bind_port == 8765


def test_nothing_filled_names_all_three() -> None:
	settings = _settings(address=None, port=None, password_hash=None)
	assert settings.problems() == [TlsProblem.NO_ADDRESS, TlsProblem.NO_PORT, TlsProblem.NO_PASSWORD]
	assert settings.describe() == "Before starting: enter a bind address; enter a port; set a password"
	assert not settings.ready


@pytest.mark.parametrize(
	"address", ["0.0.0.0", "127.0.0.1", "::1", "192.168.1.20", " 192.168.1.20 ", "fe80::1%12"]
)
def test_an_address_of_this_machine_or_every_interface_is_valid(address: str) -> None:
	assert _settings(address=address).address_problem() is None


@pytest.mark.parametrize("address", ["lab-pc", "localhost", "192.168.1", "300.1.1.1", "192.168.001.020"])
def test_anything_but_an_ip_literal_is_not_an_address(address: str) -> None:
	assert _settings(address=address).address_problem() is TlsProblem.NOT_AN_IP


@pytest.mark.parametrize("address", ["10.0.0.5", "::", "fd00::20"])
def test_an_address_this_machine_does_not_have_is_refused_by_name(address: str) -> None:
	settings = _settings(address=address)
	assert settings.address_problem() is TlsProblem.NOT_THIS_MACHINE
	assert settings.bind_address is None
	assert f"this machine has no address {address}" in settings.describe()


def test_an_ipv6_address_is_normalised_for_binding() -> None:
	assert _settings(address="0:0:0:0:0:0:0:1").bind_address == "::1"


@pytest.mark.parametrize("port", ["1024", "8765", "65535", " 8765 "])
def test_a_port_from_1024_to_65535_is_valid(port: str) -> None:
	assert _settings(port=port).port_problem() is None


@pytest.mark.parametrize(
	"port", ["80", "1023", "65536", "0", "-1", "+8765", "8_765", "87a5", FULLWIDTH_8765, "8765.0"]
)
def test_any_other_port_is_refused(port: str) -> None:
	settings = _settings(port=port)
	assert settings.port_problem() is TlsProblem.BAD_PORT
	assert settings.bind_port is None
	assert "the port must be a number from 1024 to 65535" in settings.describe()


@pytest.mark.parametrize("empty", [None, "", "   "])
def test_an_empty_field_asks_for_it(empty: str | None) -> None:
	assert _settings(address=empty).address_problem() is TlsProblem.NO_ADDRESS
	assert _settings(port=empty).port_problem() is TlsProblem.NO_PORT


def test_no_stored_hash_asks_for_a_password() -> None:
	assert _settings(password_hash=None).problems() == [TlsProblem.NO_PASSWORD]
	assert _settings(password_hash="").problems() == [TlsProblem.NO_PASSWORD]


def test_a_hasher_that_cannot_verify_is_the_only_thing_said_and_nothing_makes_it_ready() -> None:
	settings = _settings(can_verify=False)
	assert settings.problems() == [TlsProblem.CANNOT_VERIFY]
	assert settings.describe() == "This NVDA cannot verify passwords"
	assert not settings.ready
	assert _settings(address=None, can_verify=False).problems() == [TlsProblem.CANNOT_VERIFY]
