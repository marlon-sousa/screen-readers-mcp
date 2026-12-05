# nvdaMcpBridge tests -- FakeFetcher, standing in for the Fetcher seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.adapters.ports.fetcher import Fetcher, FetchFailed


class FakeFetcher(Fetcher):
	def __init__(self, pages: dict[str, bytes] | None = None) -> None:
		self.pages = dict(pages or {})
		self.fetched: list[str] = []

	def fetch(self, url: str) -> bytes:
		self.fetched.append(url)
		if url not in self.pages:
			raise FetchFailed(f"{url} answered 404")
		return self.pages[url]
