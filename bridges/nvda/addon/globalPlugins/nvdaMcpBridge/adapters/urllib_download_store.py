# nvdaMcpBridge adapters -- UrllibDownloadStore: the DownloadStore leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing DownloadStore with one HTTPS GET and a file in a temporary directory.
# BUILT BY: plugin.py.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

import os
import tempfile
import urllib.request
from typing import Final

from ..domain.ports.download_store import DownloadFailed, DownloadStore

_TIMEOUT_SECONDS: Final = 60


class UrllibDownloadStore(DownloadStore):
	def __init__(self, user_agent: str) -> None:
		self._user_agent = user_agent

	def download(self, url: str) -> bytes:
		request = urllib.request.Request(url, headers={"User-Agent": self._user_agent})
		try:
			with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
				return response.read()
		except (OSError, ValueError) as error:
			raise DownloadFailed(f"{url}: {error}") from error

	def save(self, name: str, data: bytes) -> str:
		try:
			directory = tempfile.mkdtemp(prefix="nvdaMcpBridge-update-")
			path = os.path.join(directory, os.path.basename(name))
			with open(path, "wb") as file:
				file.write(data)
		except OSError as error:
			raise DownloadFailed(f"{name}: {error}") from error
		return path
