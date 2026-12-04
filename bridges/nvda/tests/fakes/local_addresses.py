# nvdaMcpBridge tests -- FakeLocalAddresses, standing in for the LocalAddresses seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.adapters.ports.local_addresses import LocalAddresses


class FakeLocalAddresses(LocalAddresses):
	def __init__(self, addresses: list[str] | None = None) -> None:
		self._addresses = list(addresses if addresses is not None else ["127.0.0.1", "::1", "192.168.1.20"])

	def addresses(self) -> list[str]:
		return list(self._addresses)
