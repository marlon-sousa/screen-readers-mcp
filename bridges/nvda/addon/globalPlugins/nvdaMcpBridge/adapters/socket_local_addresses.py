# nvdaMcpBridge adapters -- SocketLocalAddresses: the LocalAddresses leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing LocalAddresses by resolving this machine's own host name.
# BUILT BY: plugin.py.
# USED BY: adapters/build_listener.py and the bridge dialog, through the LocalAddresses seam.

from __future__ import annotations

import socket

from .ports.local_addresses import LocalAddresses


class SocketLocalAddresses(LocalAddresses):
	def addresses(self) -> list[str]:
		found = ["127.0.0.1", "::1"]
		try:
			infos = socket.getaddrinfo(socket.gethostname(), None, type=socket.SOCK_STREAM)
		except OSError:
			return found
		for info in infos:
			address = str(info[4][0])
			if address not in found:
				found.append(address)
		return found
