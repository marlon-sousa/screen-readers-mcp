# nvdaMcpBridge domain -- the DownloadStore port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, fetching a published file and keeping it on disk.
# IMPLEMENTED BY: adapters/urllib_download_store.py; tests/fakes/download_store.py.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

from abc import ABC, abstractmethod


class DownloadFailed(Exception):
	"""The file could not be fetched or written."""


class DownloadStore(ABC):
	@abstractmethod
	def download(self, url: str) -> bytes:
		"""Raises DownloadFailed."""

	@abstractmethod
	def save(self, name: str, data: bytes) -> str:
		"""Writes data under name in a new temporary directory and returns its path; raises DownloadFailed."""
