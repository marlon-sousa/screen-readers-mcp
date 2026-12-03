# Unit tests for adapters/socket_local_addresses.py, against this machine.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

import ipaddress

from nvdaMcpBridge.adapters.socket_local_addresses import SocketLocalAddresses


def test_loopback_is_always_one_of_this_machine_s_addresses() -> None:
	addresses = SocketLocalAddresses().addresses()
	assert "127.0.0.1" in addresses
	assert "::1" in addresses


def test_every_address_is_an_ip_literal_listed_once() -> None:
	addresses = SocketLocalAddresses().addresses()
	for address in addresses:
		ipaddress.ip_address(address)
	assert len(addresses) == len(set(addresses))
