# nvdaMcpBridge adapters -- UrllibFetcher: the Fetcher leaf.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: leaf adapter implementing Fetcher with one HTTPS GET.
# BUILT BY: plugin.py.
# USED BY: adapters/json_release_feed.py, through the Fetcher seam.

from __future__ import annotations

import urllib.request
from typing import Final

from .ports.fetcher import Fetcher, FetchFailed

_TIMEOUT_SECONDS: Final = 10
_MAX_BYTES: Final = 1 << 20


class UrllibFetcher(Fetcher):
	def __init__(self, user_agent: str) -> None:
		self._user_agent = user_agent

	def fetch(self, url: str) -> bytes:
		request = urllib.request.Request(url, headers={"User-Agent": self._user_agent})
		try:
			with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
				return response.read(_MAX_BYTES)
		except (OSError, ValueError) as error:
			raise FetchFailed(f"{url}: {error}") from error
