# nvdaMcpBridge tests -- FakeReleaseFeed, standing in for the ReleaseFeed port.
# Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.

from __future__ import annotations

from nvdaMcpBridge.domain.entities.release import Release
from nvdaMcpBridge.domain.entities.release import ReleaseFeed as Releases
from nvdaMcpBridge.domain.ports.release_feed import FeedUnavailable, ReleaseFeed


class FakeReleaseFeed(ReleaseFeed):
	def __init__(self, components: dict[str, tuple[Release, ...]] | None = None) -> None:
		self.releases = Releases(components or {})
		self.unavailable: str | None = None
		self.fetches = 0

	def fetch(self) -> Releases:
		self.fetches += 1
		if self.unavailable is not None:
			raise FeedUnavailable(self.unavailable)
		return self.releases
