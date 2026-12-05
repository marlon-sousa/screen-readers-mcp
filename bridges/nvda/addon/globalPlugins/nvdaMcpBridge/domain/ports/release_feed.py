# nvdaMcpBridge domain -- the ReleaseFeed port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
# ROLE: domain port, the published releases of every component.
# IMPLEMENTED BY: adapters/json_release_feed.py; tests/fakes/release_feed.py.
# USED BY: domain/controllers/update_check.py.

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
	from ..entities.release import ReleaseFeed as Releases


class FeedUnavailable(Exception):
	"""The list could not be read or understood; its message says why, in English, for the log."""


class ReleaseFeed(ABC):
	@abstractmethod
	def fetch(self) -> Releases:
		"""Raises FeedUnavailable."""
