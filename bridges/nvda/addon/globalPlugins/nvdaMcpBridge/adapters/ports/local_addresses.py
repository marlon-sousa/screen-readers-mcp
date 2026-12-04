# nvdaMcpBridge adapters -- the LocalAddresses seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam for this machine's own IP addresses.
# USED BY: adapters/build_listener.py and the bridge dialog, to feed TlsSettings.
# IMPLEMENTED BY: adapters/socket_local_addresses.py and tests/fakes/local_addresses.py.

from __future__ import annotations

from abc import ABC, abstractmethod


class LocalAddresses(ABC):
	@abstractmethod
	def addresses(self) -> list[str]:
		"""IP literals, loopback included."""
