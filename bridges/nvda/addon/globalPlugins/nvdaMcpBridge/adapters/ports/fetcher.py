# nvdaMcpBridge adapters -- the Fetcher seam.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: adapter seam that reads one URL.
# USED BY: adapters/json_release_feed.py.
# IMPLEMENTED BY: adapters/urllib_fetcher.py and tests/fakes/fetcher.py.

from __future__ import annotations

from abc import ABC, abstractmethod


class FetchFailed(Exception):
	"""The URL could not be read; the message says why."""


class Fetcher(ABC):
	@abstractmethod
	def fetch(self, url: str) -> bytes:
		"""Raises FetchFailed."""
