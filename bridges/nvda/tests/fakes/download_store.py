# nvdaMcpBridge tests -- FakeDownloadStore, standing in for the DownloadStore port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.ports.download_store import DownloadFailed, DownloadStore


class FakeDownloadStore(DownloadStore):
	def __init__(self, files: dict[str, bytes] | None = None) -> None:
		self.files = dict(files or {})
		self.saved: dict[str, bytes] = {}

	def download(self, url: str) -> bytes:
		if url not in self.files:
			raise DownloadFailed(f"{url} answered 404")
		return self.files[url]

	def save(self, name: str, data: bytes) -> str:
		path = f"temp/{name}"
		self.saved[path] = data
		return path
